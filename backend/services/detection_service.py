import re

from sqlalchemy import and_, or_

from rapidfuzz import fuzz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from backend.app import app
from backend.extensions import db
from backend.models import (
    Examination,
    Evidence,
    DocumentProcessing,
    ReferenceQuestion,
    DetectionResult,
    Alert,
    RelevanceAssessment
)

ALERT_THRESHOLD = 70.0
HIGH_RISK_THRESHOLD = 85.0
CHUNK_SIZE = 900
CHUNK_OVERLAP = 180


def normalize_text(text):
    text = (text or "").lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def get_evidence_text(evidence):
    parts = []

    if evidence.message_text:
        parts.append(evidence.message_text)

    processing = (
        DocumentProcessing.query
        .filter_by(
            evidence_id=evidence.id,
            processing_status="completed"
        )
        .order_by(DocumentProcessing.id.desc())
        .first()
    )

    if processing and processing.extracted_text:
        parts.append(processing.extracted_text)

    return normalize_text(" ".join(parts))


def split_into_chunks(text):
    text = normalize_text(text)

    if not text:
        return []

    if len(text) <= CHUNK_SIZE:
        return [text]

    chunks = []
    step = CHUNK_SIZE - CHUNK_OVERLAP

    for start in range(0, len(text), step):
        chunk = text[start:start + CHUNK_SIZE].strip()

        if len(chunk) >= 15:
            chunks.append(chunk)

        if start + CHUNK_SIZE >= len(text):
            break

    return chunks


def calculate_similarity(reference, chunk, matrix,
                          reference_index, chunk_index):

    tfidf_score = cosine_similarity(
        matrix[reference_index],
        matrix[chunk_index]
    )[0][0] * 100

    fuzzy_score = fuzz.partial_ratio(reference, chunk)

    combined_score = (0.45 * tfidf_score) + (0.55 * fuzzy_score)

    return round(float(combined_score), 2)


def run_detection(examination_id):

    examination = db.session.get(Examination, examination_id)

    if examination is None:
        raise ValueError("Examination not found.")

    reference_questions = (
        ReferenceQuestion.query
        .filter_by(examination_id=examination_id)
        .order_by(ReferenceQuestion.id.asc())
        .all()
    )

    if not reference_questions:
        raise ValueError("No official reference questions found.")

    evidence_records = (
        Evidence.query
        .join(
            RelevanceAssessment,
            RelevanceAssessment.evidence_id == Evidence.id
        )
        .filter(
            Evidence.examination_id == examination_id,
            or_(
                and_(
                    RelevanceAssessment.review_status == "reviewed",
                    RelevanceAssessment.reviewed_category
                    == "potential_exam_material"
                ),
                and_(
                    RelevanceAssessment.review_status != "reviewed",
                    RelevanceAssessment.category == "potential_exam_material"
                )
            )
        )
        .order_by(Evidence.id.asc())
        .all()
    )

    evidence_items = []

    for evidence in evidence_records:
        text = get_evidence_text(evidence)

        if len(text) >= 15:
            chunks = split_into_chunks(text)

            if chunks:
                evidence_items.append((evidence, text, chunks))

    summary = {
        "examination": examination.exam_code,
        "reference_questions": len(reference_questions),
        "evidence_documents": len(evidence_items),
        "comparisons": 0,
        "alerts_created": 0,
        "alerts_updated": 0,
        "high_risk": 0,
        "medium_risk": 0,
        "low_risk": 0
    }

    if not evidence_items:
        print(
            "No eligible examination documents are available "
            "for automatic matching."
        )
        return summary

    reference_texts = [
        normalize_text(question.question_text)
        for question in reference_questions
    ]

    all_chunks = []

    for evidence, text, chunks in evidence_items:
        all_chunks.extend(chunks)

    all_texts = reference_texts + all_chunks

    vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        min_df=1
    )

    matrix = vectorizer.fit_transform(all_texts)

    chunk_offset = len(reference_texts)
    current_chunk_index = 0

    for evidence, evidence_text, chunks in evidence_items:

        best_score = -1
        best_question = None
        best_risk = None
        best_chunk = ""

        for question_index, question in enumerate(reference_questions):

            reference_text = reference_texts[question_index]

            question_best_score = -1
            question_best_chunk = ""

            for local_index, chunk in enumerate(chunks):

                chunk_index = chunk_offset + current_chunk_index + local_index

                score = calculate_similarity(
                    reference_text,
                    chunk,
                    matrix,
                    question_index,
                    chunk_index
                )

                if score > question_best_score:
                    question_best_score = score
                    question_best_chunk = chunk

            summary["comparisons"] += 1

            if question_best_score >= HIGH_RISK_THRESHOLD:
                risk = "high"
            elif question_best_score >= ALERT_THRESHOLD:
                risk = "medium"
            else:
                risk = "low"

            existing_result = DetectionResult.query.filter_by(
                evidence_id=evidence.id,
                reference_question_id=question.id
            ).first()

            if existing_result is None:
                result = DetectionResult(
                    evidence_id=evidence.id,
                    reference_question_id=question.id,
                    similarity_score=question_best_score,
                    matching_method="Chunked TF-IDF + RapidFuzz",
                    matched_text=question_best_chunk[:5000],
                    risk_level=risk
                )
                db.session.add(result)
                db.session.flush()
            else:
                result = existing_result
                result.similarity_score = question_best_score
                result.matching_method = "Chunked TF-IDF + RapidFuzz"
                result.matched_text = question_best_chunk[:5000]
                result.risk_level = risk

            if question_best_score > best_score:
                best_score = question_best_score
                best_question = question
                best_risk = risk
                best_chunk = question_best_chunk

        current_chunk_index += len(chunks)

        # Only the strongest question match can create an alert
        # for this evidence record during this detection run.
        if best_question and best_score >= ALERT_THRESHOLD:

            alert_code = (
                f"PLS-E{evidence.id}-Q{best_question.id}"
            )

            best_result = DetectionResult.query.filter_by(
                evidence_id=evidence.id,
                reference_question_id=best_question.id
            ).first()

            existing_alert = Alert.query.filter_by(
                alert_code=alert_code
            ).first()

            reason = (
                f"Similarity score: {best_score}%. "
                f"Strongest match with official question "
                f"{best_question.question_number}. "
                "Automated matching is an investigative indicator, "
                "not proof of a paper leak. Manual verification required."
            )

            if existing_alert is None:
                alert = Alert(
                    alert_code=alert_code,
                    evidence_id=evidence.id,
                    detection_result_id=best_result.id,
                    examination_id=examination.id,
                    risk_level=best_risk,
                    status="pending",
                    reason=reason
                )

                db.session.add(alert)
                summary["alerts_created"] += 1

            else:
                existing_alert.detection_result_id = best_result.id
                existing_alert.examination_id = examination.id
                existing_alert.risk_level = best_risk
                existing_alert.reason = reason
                summary["alerts_updated"] += 1

        if best_risk:
            summary[f"{best_risk}_risk"] += 1

        print(
            f"Evidence {evidence.evidence_id}: "
            f"best match Q{best_question.question_number}, "
            f"score {best_score}%, risk {best_risk}"
        )

    db.session.commit()

    return summary


if __name__ == "__main__":
    with app.app_context():
        try:
            result = run_detection(1)

            print("\n========== DETECTION SUMMARY ==========")

            for key, value in result.items():
                print(f"{key}: {value}")

            print("\nDetection results saved successfully.")

        except Exception as error:
            db.session.rollback()
            print("\nDETECTION FAILED:", error)
            raise
