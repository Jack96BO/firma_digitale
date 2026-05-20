import base64
import hashlib
import os
import uuid
from datetime import datetime, timedelta, UTC

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


class FeaService:
    _transactions: dict[str, dict] = {}

    @staticmethod
    def sha256_digest(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    @staticmethod
    def start_fea(*, spid_session_id: str, user_id: str, pdf_bytes: bytes) -> dict:
        transaction_id = f"fea-{uuid.uuid4().hex[:16]}"
        challenge = base64.urlsafe_b64encode(os.urandom(32)).decode("ascii")
        document_hash = FeaService.sha256_digest(pdf_bytes)
        cert_pem, private_key_pem = FeaService._generate_ephemeral_certificate(
            user_id=user_id,
            challenge=challenge,
            document_hash=document_hash,
        )

        FeaService._transactions[transaction_id] = {
            "spid_session_id": spid_session_id,
            "user_id": user_id,
            "document_hash": document_hash,
            "challenge": challenge,
            "ephemeral_cert_pem": cert_pem,
            "ephemeral_private_key_pem": private_key_pem,
            "pdf_b64": base64.b64encode(pdf_bytes).decode("ascii"),
            "status": "WEBAUTHN_PENDING",
            "created_at": datetime.now(UTC),
        }

        return {
            "transaction_id": transaction_id,
            "status": "WEBAUTHN_PENDING",
            "challenge": challenge,
            "document_hash": document_hash,
            "cert_ephemeral": cert_pem,
            "notes": "Completare assertion WebAuthn lato client e chiamare /signature/fea/complete",
        }

    @staticmethod
    def complete_fea(transaction_id: str, webauthn_assertion: dict) -> dict:
        tx = FeaService._transactions.get(transaction_id)
        if not tx:
            raise ValueError("Transaction FEA non trovata")

        if datetime.now(UTC) - tx["created_at"] > timedelta(minutes=5):
            tx["status"] = "EXPIRED"
            raise ValueError("Challenge FEA scaduta")

        if not webauthn_assertion:
            raise ValueError("Assertion WebAuthn mancante")

        # Placeholder: integrare validazione WebAuthn reale (challenge/clientDataJSON/authenticatorData/signature).
        tx["status"] = "SIGNED"

        return {
            "transaction_id": transaction_id,
            "status": tx["status"],
            "signed_artifact_ref": f"audit://{transaction_id}",
            "document_hash": tx["document_hash"],
        }

    @staticmethod
    def get_transaction(transaction_id: str) -> dict | None:
        return FeaService._transactions.get(transaction_id)

    @staticmethod
    def _generate_ephemeral_certificate(*, user_id: str, challenge: str, document_hash: str) -> tuple[str, str]:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name(
            [
                x509.NameAttribute(NameOID.COUNTRY_NAME, "IT"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "FirmaKit FEA"),
                x509.NameAttribute(NameOID.COMMON_NAME, f"FEA-{user_id}"),
            ]
        )
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(private_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.now(UTC))
            .not_valid_after(datetime.now(UTC) + timedelta(minutes=5))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.SubjectAlternativeName(
                    [
                        x509.DNSName("localhost"),
                        x509.UniformResourceIdentifier(f"urn:challenge:{challenge}"),
                        x509.UniformResourceIdentifier(f"urn:document-hash:{document_hash}"),
                    ]
                ),
                critical=False,
            )
            .sign(private_key, hashes.SHA256())
        )

        cert_pem = cert.public_bytes(serialization.Encoding.PEM).decode("ascii")
        private_key_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode("ascii")
        return cert_pem, private_key_pem
