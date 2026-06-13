"""
Square POS Prototype — Flask Backend (New SDK v42+)
====================================================
pip install flask flask-cors squareup python-dotenv
"""

import os
import uuid
import hmac
import hashlib
import base64
import json
from datetime import datetime, timezone

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv

from square import Square
from square.environment import SquareEnvironment
from square.core.api_error import ApiError

load_dotenv()

app = Flask(__name__, static_folder=".")
CORS(app)

# ─── Config ───────────────────────────────────────────────────────────────────

SQUARE_TOKEN       = os.getenv("SQUARE_ACCESS_TOKEN", "YOUR_SANDBOX_ACCESS_TOKEN")
SQUARE_LOCATION_ID = os.getenv("SQUARE_LOCATION_ID",  "YOUR_LOCATION_ID")
SQUARE_ENVIRONMENT = os.getenv("SQUARE_ENVIRONMENT",  "sandbox")
SQUARE_APP_ID      = os.getenv("SQUARE_APP_ID", "sandbox-sq0idb-YOUR_APP_ID")
WEBHOOK_SIG_KEY    = os.getenv("SQUARE_WEBHOOK_SIGNATURE_KEY", "")

# ─── Square Client ────────────────────────────────────────────────────────────

client = Square(
    token=SQUARE_TOKEN,
    environment=SquareEnvironment.SANDBOX if SQUARE_ENVIRONMENT == "sandbox" else SquareEnvironment.PRODUCTION,
)

# ─── Frontend ─────────────────────────────────────────────────────────────────

@app.route("/")
def serve_frontend():
    return send_from_directory(".", "index.html")

# ─── 1. Online Payment ────────────────────────────────────────────────────────

@app.route("/api/pay/online", methods=["POST"])
def pay_online():
    data         = request.get_json()
    source_id    = data.get("sourceId")
    amount_cents = int(data.get("amount_cents", 0))
    currency     = data.get("currency", "USD")
    note         = data.get("note", "POS Sale")
    idem_key     = data.get("idempotency_key") or str(uuid.uuid4())

    if not source_id or amount_cents <= 0:
        return jsonify({"error": "sourceId و amount_cents مطلوبين"}), 400

    try:
        response = client.payments.create(
            source_id=source_id,
            idempotency_key=idem_key,
            amount_money={"amount": amount_cents, "currency": currency},
            location_id=SQUARE_LOCATION_ID,
            note=note,
        )
        p = response.payment
        return jsonify({
            "success":     True,
            "payment_id":  p.id,
            "status":      p.status,
            "receipt_url": p.receipt_url or "",
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


# ─── 2. Terminal Checkout ─────────────────────────────────────────────────────

@app.route("/api/terminal/checkout", methods=["POST"])
def terminal_checkout():
    data         = request.get_json()
    device_id    = data.get("device_id")
    amount_cents = int(data.get("amount_cents", 0))
    currency     = data.get("currency", "USD")
    note         = data.get("note", "Terminal POS Sale")
    ref_id       = data.get("reference_id") or f"ref-{uuid.uuid4().hex[:8]}"

    if not device_id or amount_cents <= 0:
        return jsonify({"error": "device_id و amount_cents مطلوبين"}), 400

    try:
        response = client.terminal.checkouts.create(
            idempotency_key=str(uuid.uuid4()),
            checkout={
                "amount_money":   {"amount": amount_cents, "currency": currency},
                "device_options": {"device_id": device_id},
                "reference_id":   ref_id,
                "note":           note,
                "payment_type":   "CARD_PRESENT",
            },
        )
        c = response.checkout
        return jsonify({
            "success":     True,
            "checkout_id": c.id,
            "status":      c.status,
            "device_id":   device_id,
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


@app.route("/api/terminal/checkout/<checkout_id>", methods=["GET"])
def get_terminal_checkout(checkout_id):
    try:
        response = client.terminal.checkouts.get(checkout_id=checkout_id)
        c = response.checkout
        return jsonify({
            "success":     True,
            "checkout_id": c.id,
            "status":      c.status,
            "payment_ids": c.payment_ids or [],
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 404


@app.route("/api/terminal/checkout/<checkout_id>/cancel", methods=["POST"])
def cancel_terminal_checkout(checkout_id):
    try:
        client.terminal.checkouts.cancel(checkout_id=checkout_id)
        return jsonify({"success": True, "checkout_id": checkout_id})
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


# ─── 3. Devices ───────────────────────────────────────────────────────────────

@app.route("/api/devices", methods=["GET"])
def list_devices():
    try:
        response = client.devices.list(location_id=SQUARE_LOCATION_ID)
        devices  = list(response) if response else []
        return jsonify({
            "success": True,
            "devices": [
                {
                    "id":     d.id,
                    "name":   getattr(d, "name", "—") or "—",
                    "status": getattr(getattr(d, "status", None), "category", "UNKNOWN"),
                    "model":  getattr(getattr(d, "attributes", None), "type", "UNKNOWN"),
                }
                for d in devices
            ],
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


@app.route("/api/devices/pair", methods=["POST"])
def pair_device():
    data = request.get_json()
    name = data.get("name", "POS Terminal")

    try:
        response = client.devices.codes.create(
            idempotency_key=str(uuid.uuid4()),
            device_code={
                "name":         name,
                "product_type": "TERMINAL_API",
                "location_id":  SQUARE_LOCATION_ID,
            },
        )
        code = response.device_code
        return jsonify({
            "success":        True,
            "device_code_id": code.id,
            "code":           code.code,
            "status":         code.status,
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


@app.route("/api/devices/pair/<code_id>", methods=["GET"])
def poll_device_pairing(code_id):
    try:
        response = client.devices.codes.get(id=code_id)
        code     = response.device_code
        return jsonify({
            "success":   True,
            "status":    code.status,
            "device_id": getattr(code, "device_id", None),
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 404


# ─── 4. Webhook ───────────────────────────────────────────────────────────────

@app.route("/api/webhooks/square", methods=["POST"])
def square_webhook():
    raw_body     = request.get_data(as_text=True)
    sig_header   = request.headers.get("x-square-hmacsha256-signature", "")
    callback_url = request.url

    if WEBHOOK_SIG_KEY:
        payload  = WEBHOOK_SIG_KEY + callback_url + raw_body
        digest   = hmac.new(WEBHOOK_SIG_KEY.encode(), payload.encode(), hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode()
        if not hmac.compare_digest(sig_header, expected):
            return jsonify({"error": "Invalid signature"}), 403

    try:
        event      = json.loads(raw_body)
        event_type = event.get("type", "")
        print(f"[Webhook] {datetime.now(timezone.utc).isoformat()} — {event_type}")

        if event_type == "payment.completed":
            p = event["data"]["object"]["payment"]
            print(f"  ✅ Payment {p['id']} — {p['amount_money']['amount']} {p['amount_money']['currency']}")

        elif event_type == "terminal.checkout.updated":
            c = event["data"]["object"]["checkout"]
            print(f"  🖥  Terminal {c['id']} → {c['status']}")

    except Exception as ex:
        print(f"[Webhook] Parse error: {ex}")

    return jsonify({"ok": True}), 200


# ─── 5. Sandbox Info ──────────────────────────────────────────────────────────

@app.route("/api/sandbox/info", methods=["GET"])
def sandbox_info():
    try:
        response = client.locations.get(location_id=SQUARE_LOCATION_ID)
        loc      = response.location
        return jsonify({
            "success":       True,
            "location_id":   loc.id,
            "location_name": loc.name or "",
            "currency":      loc.currency or "USD",
            "country":       loc.country or "US",
            "environment":   SQUARE_ENVIRONMENT,
            "app_id":        SQUARE_APP_ID,
            "sandbox_cards": [
                {"label": "Visa (success)",       "number": "4111 1111 1111 1111"},
                {"label": "Mastercard (success)", "number": "5105 1051 0510 5100"},
                {"label": "Card declined",        "number": "4000 0000 0000 0002"},
                {"label": "Insufficient funds",   "number": "4000 0000 0000 9995"},
            ],
        })
    except ApiError as e:
        return jsonify({"success": False, "errors": e.body}), 400


# ─── Run ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("  Square POS — Flask Backend (SDK v42+)")
    print(f"  Environment : {SQUARE_ENVIRONMENT.upper()}")
    print(f"  Location ID : {SQUARE_LOCATION_ID}")
    print("  https://localhost:8443")
    print("=" * 60)
    app.run(debug=True, port=8443, ssl_context=("cert.pem", "key.pem"))