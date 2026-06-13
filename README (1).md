# Square POS Prototype — Setup Guide
=====================================

## 1. Prerequisites

```bash
pip install flask flask-cors square python-dotenv
```

## 2. Create your `.env` file

Copy this into a file called `.env` next to `app.py`:

```env
SQUARE_ACCESS_TOKEN=sandbox-sq0atb-XXXXXXXXXXXXXXXXXXXXXXXXXX
SQUARE_LOCATION_ID=L4VX3BXGCQ896
SQUARE_ENVIRONMENT=sandbox
SQUARE_WEBHOOK_SIGNATURE_KEY=your_webhook_key_from_dashboard
```

Get these values from: https://developer.squareup.com/apps

## 3. Update index.html

In `index.html`, find these lines near the top of the `<script>` block and fill them in:

```js
const APP_ID      = "sandbox-sq0idb-XXXXXXXXXXXXXXXXXXXXXX";  // your Sandbox App ID
const LOCATION_ID = "YOUR_LOCATION_ID";                       // your Location ID
```

## 4. Run the backend

```bash
python app.py
```

Server starts at http://localhost:5000
Open http://localhost:5000 in your browser.

## 5. Architecture Overview

```
Browser (index.html)
│
├── Square Web Payments SDK (CDN)
│     └── Card widget → tokenize → nonce (never your server sees card#)
│
└── Fetch calls → Flask (app.py)  →  Square API (sandbox)
      │
      ├── POST /api/pay/online          → Payments API
      ├── POST /api/terminal/checkout   → Terminal API
      ├── GET  /api/terminal/checkout/  → Terminal API (poll)
      ├── POST /api/terminal/checkout/../cancel
      ├── GET  /api/devices             → Devices API
      ├── POST /api/devices/pair        → Devices API (create code)
      ├── GET  /api/devices/pair/<id>   → Devices API (poll pairing)
      └── GET  /api/sandbox/info        → Locations API
```

## 6. Square API Flow

### Online Payment (Web SDK)
1. Customer enters card in browser widget
2. Square SDK tokenizes card → returns a nonce (sourceId)
3. Frontend sends nonce + amount to your backend
4. Backend calls `POST /v2/payments` with nonce
5. Square charges the card

### Terminal Payment
1. Backend calls `POST /v2/terminals/checkouts` with device_id + amount
2. Physical (or sandbox virtual) Square Terminal displays payment prompt
3. Customer taps/inserts card
4. Backend polls `GET /v2/terminals/checkouts/{id}` for status
5. On completion, `payment.completed` webhook fires

### Pairing a Terminal
1. Backend calls `POST /v2/devices/codes`
2. A 6-character code is returned
3. Staff enters code on Square Terminal → Settings → Account → Pairing Code
4. Poll `GET /v2/devices/codes/{id}` until status = PAIRED
5. Device ID can now be used in Terminal checkout requests

## 7. Sandbox Test Cards

| Card                  | Number                |
|-----------------------|-----------------------|
| Visa (success)        | 4111 1111 1111 1111   |
| Mastercard (success)  | 5105 1051 0510 5100   |
| Card declined         | 4000 0000 0000 0002   |
| Insufficient funds    | 4000 0000 0000 9995   |
| CVV mismatch          | 4000 0000 0000 0010   |

Use any future expiry date and any CVV/ZIP.

## 8. Sandbox Terminal Device ID

In sandbox mode, you don't need a physical terminal.
Use the virtual device ID from the Square Developer Dashboard:
  Dashboard → Sandbox → Terminal → Virtual Terminal device ID

## 9. Webhooks (optional)

To test webhooks locally, use ngrok:

```bash
ngrok http 5000
```

Then register `https://your-ngrok-url/api/webhooks/square`
in Dashboard → Webhooks.

Events to subscribe:
- payment.completed
- payment.updated
- terminal.checkout.updated

## 10. Going to Production

1. Change `.env`: `SQUARE_ENVIRONMENT=production`
2. Update `index.html` SDK URL:
   - Sandbox: `https://sandbox.web.squarecdn.com/v1/square.js`
   - Production: `https://web.squarecdn.com/v1/square.js`
3. Change APP_ID to your production App ID
4. Use a real Square Terminal device
