"""
Generate a self-signed TLS certificate for LOCAL HTTPS testing.

Creates certs/cert.pem and certs/key.pem. Browsers will warn that it's
self-signed (that's expected for local certs). For production you use real
certificates — see the Caddy setup in DEPLOY/HTTPS docs, which gets them
automatically from Let's Encrypt.

Run:  python scripts/make_cert.py
Then: uvicorn api:app --port 8443 --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
"""
from __future__ import annotations

import datetime
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CERTS = Path(__file__).resolve().parent.parent / "certs"
CERTS.mkdir(exist_ok=True)

key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
cert = (
    x509.CertificateBuilder()
    .subject_name(name)
    .issuer_name(name)
    .public_key(key.public_key())
    .serial_number(x509.random_serial_number())
    .not_valid_before(datetime.datetime.utcnow())
    .not_valid_after(datetime.datetime.utcnow() + datetime.timedelta(days=365))
    .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
    .sign(key, hashes.SHA256())
)

(CERTS / "key.pem").write_bytes(
    key.private_bytes(serialization.Encoding.PEM,
                      serialization.PrivateFormat.TraditionalOpenSSL,
                      serialization.NoEncryption()))
(CERTS / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
print(f"Wrote {CERTS/'cert.pem'} and {CERTS/'key.pem'} (self-signed, valid 365 days).")
