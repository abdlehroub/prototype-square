#!/usr/bin/env python3
"""Generate self-signed SSL certificates for development"""
from OpenSSL import crypto
import os

# Generate key
key = crypto.PKey()
key.generate_key(crypto.TYPE_RSA, 2048)

# Generate certificate
cert = crypto.X509()
cert.get_subject().C = "US"
cert.get_subject().O = "Test"
cert.get_subject().CN = "localhost"
cert.set_serial_number(1000)
cert.gmtime_adj_notBefore(0)
cert.gmtime_adj_notAfter(31536000)  # 1 year
cert.set_pubkey(key)
cert.sign(key, 'sha256')

# Write files
with open('cert.pem', 'wb') as f:
    f.write(crypto.dump_certificate(crypto.FILETYPE_PEM, cert))

with open('key.pem', 'wb') as f:
    f.write(crypto.dump_privatekey(crypto.FILETYPE_PEM, key))

print("✓ cert.pem and key.pem generated successfully")
