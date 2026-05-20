import os
import tempfile
from io import BytesIO

from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign import signers
from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata, PdfSigner
from pyhanko.sign.timestamps import HTTPTimeStamper

from app.core.config import settings


class PadesService:
    @staticmethod
    def sign_pdf_with_ephemeral_cert(
        *,
        pdf_bytes: bytes,
        cert_pem: str,
        private_key_pem: str,
        reason: str = "FEA SPID + WebAuthn",
    ) -> bytes:
        os.makedirs(settings.artifacts_dir, exist_ok=True)

        with tempfile.NamedTemporaryFile(mode="w", suffix="_cert.pem", delete=False) as cert_file:
            cert_file.write(cert_pem)
            cert_path = cert_file.name

        with tempfile.NamedTemporaryFile(mode="w", suffix="_key.pem", delete=False) as key_file:
            key_file.write(private_key_pem)
            key_path = key_file.name

        try:
            signer = signers.SimpleSigner.load(
                key_file=key_path,
                cert_file=cert_path,
                ca_chain_files=(),
                key_passphrase=None,
            )

            writer = IncrementalPdfFileWriter(BytesIO(pdf_bytes))

            metadata = PdfSignatureMetadata(
                field_name="Signature1",
                reason=reason,
                location="Italia",
                md_algorithm="sha256",
                embed_validation_info=bool(settings.pades_tsa_url),
                use_pades_lta=bool(settings.pades_tsa_url),
            )

            timestamper = HTTPTimeStamper(settings.pades_tsa_url) if settings.pades_tsa_url else None
            pdf_signer = PdfSigner(signature_meta=metadata, signer=signer, timestamper=timestamper)
            out = BytesIO()
            pdf_signer.sign_pdf(writer, output=out)
            return out.getvalue()
        finally:
            for path in (cert_path, key_path):
                try:
                    os.remove(path)
                except OSError:
                    pass
