"""
Plant Security & PKI Automation Script.
Generates an industrial root CA, server certificates for MQTTS (Eclipse Mosquitto),
and mutual TLS client certificates for Edge API and field telemetry ingestion.
"""

import datetime
import ipaddress
import os
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def generate_plant_pki(output_dir: str = "deployment/docker/certs") -> None:
    cert_path = Path(output_dir)
    cert_path.mkdir(parents=True, exist_ok=True)
    print(f"[+] Generating Industrial PKI assets in {cert_path.resolve()}...")

    # 1. Root CA Key & Self-Signed Certificate
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=4096, backend=default_backend())
    ca_subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AssetOps Industrial Systems"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Plant OT Security"),
        x509.NameAttribute(NameOID.COMMON_NAME, "AssetOps Plant Root CA"),
    ])
    now = datetime.datetime.now(datetime.timezone.utc)
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_subject)
        .issuer_name(ca_subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=3650))  # 10 years
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256(), default_backend())
    )

    # 2. Broker (MQTTS) Key & Certificate
    broker_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
    broker_subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AssetOps Industrial Systems"),
        x509.NameAttribute(NameOID.COMMON_NAME, "mqtt_broker"),
    ])
    broker_cert = (
        x509.CertificateBuilder()
        .subject_name(broker_subject)
        .issuer_name(ca_subject)
        .public_key(broker_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=1825))  # 5 years
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("mqtt_broker"),
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
            ]),
            critical=False,
        )
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256(), default_backend())
    )

    # 3. Client (Edge API / Ingestion Service) Key & Certificate (Mutual TLS)
    client_key = rsa.generate_private_key(public_exponent=65537, key_size=2048, backend=default_backend())
    client_subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AssetOps Industrial Systems"),
        x509.NameAttribute(NameOID.COMMON_NAME, "edge_api_client"),
    ])
    client_cert = (
        x509.CertificateBuilder()
        .subject_name(client_subject)
        .issuer_name(ca_subject)
        .public_key(client_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=1825))
        .add_extension(
            x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256(), default_backend())
    )

    # Write files
    def save_key(key, filename):
        with open(cert_path / filename, "wb") as f:
            f.write(key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            ))

    def save_cert(cert, filename):
        with open(cert_path / filename, "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))

    save_key(ca_key, "ca.key")
    save_cert(ca_cert, "ca.crt")
    save_key(broker_key, "broker.key")
    save_cert(broker_cert, "broker.crt")
    save_key(client_key, "client.key")
    save_cert(client_cert, "client.crt")

    print("[✔] Generated ca.crt, broker.crt, broker.key, client.crt, client.key successfully.")


if __name__ == "__main__":
    generate_plant_pki()
