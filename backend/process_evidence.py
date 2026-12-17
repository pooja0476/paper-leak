import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from backend.app import app
from backend.extensions import db
from backend.models import Evidence, DocumentProcessing
from integrated_workflow import extract_text


ROOT = Path(__file__).resolve().parent.parent


def process_evidence_record(evidence):

    processing = DocumentProcessing.query.filter_by(
        evidence_id=evidence.id
    ).first()

    if processing and processing.processing_status == "completed":
        print("Already processed:", evidence.evidence_id)
        return "skipped"

    if not evidence.media_path:
        return "no_media"

    file_path = (ROOT / evidence.media_path).resolve()

    if not file_path.is_relative_to(ROOT):
        raise ValueError("Evidence path is outside the project directory.")

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Evidence file not found: {evidence.media_path}"
        )

    extension = file_path.suffix.lower()

    if extension not in [".pdf", ".png", ".jpg", ".jpeg"]:
        return "unsupported"

    if not evidence.sha256_hash:
        raise ValueError("Evidence has no stored SHA-256 hash.")

    actual_hash = hashlib.sha256(file_path.read_bytes()).hexdigest()

    if actual_hash.lower() != evidence.sha256_hash.lower():
        raise ValueError("Evidence SHA-256 verification failed.")

    print("\nProcessing:", evidence.evidence_id)
    print("Integrity verification: PASSED")

    try:
        extracted_text = extract_text(str(file_path))

        if extension == ".pdf":
            with pymupdf.open(file_path) as pdf:
                page_count = len(pdf)
            extraction_method = "PyMuPDF with Tesseract OCR fallback"
        else:
            page_count = 1
            extraction_method = "Tesseract image OCR"

        if not extracted_text.strip():
            raise ValueError("No readable text extracted from evidence.")

        if processing is None:
            processing = DocumentProcessing(
                evidence_id=evidence.id
            )
            db.session.add(processing)

        processing.extracted_text = extracted_text
        processing.extraction_method = extraction_method
        processing.page_count = page_count
        processing.processing_status = "completed"
        processing.error_message = None
        processing.processed_at = datetime.now(timezone.utc)

        db.session.commit()

        print("OCR completed successfully.")
        print("Pages:", page_count)
        print("Extracted characters:", len(extracted_text))

        return "completed"

    except Exception as error:
        db.session.rollback()

        if processing is None:
            processing = DocumentProcessing(
                evidence_id=evidence.id
            )
            db.session.add(processing)

        processing.processing_status = "failed"
        processing.error_message = str(error)
        processing.processed_at = datetime.now(timezone.utc)

        db.session.commit()

        print("Processing failed:", error)
        return "failed"


def run():

    print("\n===================================")
    print("PAPER-LEAK SENTINEL")
    print("CENTRAL DOCUMENT PROCESSING")
    print("===================================")

    with app.app_context():

        records = Evidence.query.filter(
            Evidence.media_path.isnot(None)
        ).order_by(Evidence.id.asc()).all()

        summary = {
            "completed": 0,
            "skipped": 0,
            "failed": 0,
            "no_media": 0,
            "unsupported": 0
        }

        print("Evidence attachments found:", len(records))

        for evidence in records:
            try:
                result = process_evidence_record(evidence)
                summary[result] += 1

            except Exception as error:
                db.session.rollback()
                print(
                    "\nEvidence error:",
                    evidence.evidence_id,
                    error
                )
                summary["failed"] += 1

        from backend.services.pipeline_service import run_pipeline_classification_and_detection
        run_pipeline_classification_and_detection()

        print("\n===================================")
        print("DOCUMENT PROCESSING SUMMARY")
        print("===================================")

        for status, count in summary.items():
            print(f"{status}: {count}")

        print(
            "Total processing records:",
            DocumentProcessing.query.count()
        )


if __name__ == "__main__":
    run()
