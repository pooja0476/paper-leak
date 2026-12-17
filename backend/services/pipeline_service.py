from backend.extensions import db
from backend.models import Evidence, DocumentProcessing, RelevanceAssessment
from backend.services.relevance_service import classify_document


def run_pipeline_classification_and_detection():
    records = Evidence.query.order_by(Evidence.id.asc()).all()
    examination_ids = set()

    for evidence in records:
        assessment = RelevanceAssessment.query.filter_by(
            evidence_id=evidence.id
        ).first()

        if assessment and assessment.review_status == "reviewed":
            category = assessment.reviewed_category
        else:
            processing = DocumentProcessing.query.filter_by(
                evidence_id=evidence.id
            ).first()

            extracted_text = (
                processing.extracted_text
                if processing and processing.processing_status == "completed"
                else ""
            )

            result = classify_document(
                evidence.message_text,
                extracted_text
            )

            if assessment is None:
                assessment = RelevanceAssessment(evidence_id=evidence.id)
                db.session.add(assessment)

            assessment.category = result["category"]
            assessment.score = result["score"]
            assessment.reason = result["reason"]
            assessment.classifier_version = "v3"
            category = result["category"]

        if (
            category == "potential_exam_material"
            and evidence.examination_id is not None
        ):
            examination_ids.add(evidence.examination_id)

    db.session.commit()

    from backend.services.detection_service import run_detection

    for examination_id in sorted(examination_ids):
        result = run_detection(examination_id)
        print(f"Detection for examination {examination_id}: {result}")

    print("Classification and detection pipeline completed.")
