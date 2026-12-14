import re

from backend.app import app
from backend.models import Evidence, DocumentProcessing


TEST_PATTERNS = [
    r"paper-leak sentinel",
    r"pls-pdf-test",
    r"harmless sample document",
    r"not an examination paper",
    r"integrity verification",
    r"live test.*paper leak sentinel monitoring verification",
]

EXAM_PAPER_PATTERNS = [
    r"\bquestion\s*papers?\b",
    r"\bquestion\s*paper\b",
    r"\bqp\s*code\b",
    r"\bexamination\s+paper\b",
    r"\bexam\s+paper\b",
    r"\banswer\s+all\b",
    r"\banswer\s+any\b",
    r"\bmaximum\s+marks\b",
    r"\btime\s+allowed\b",
    r"\bsubject\s+code\b",
    r"\bsection\s+[abc]\b",
    r"\bpart\s+[abc]\b",
    r"\bquestion\s*\d+\b",
    r"\bq\s*[.)]?\s*\d+\b",
]

EXAM_INFO_PATTERNS = [
    r"\bprevious\s+year\s+(?:question\s+)?papers?\b",
    r"\bpyqs?\b",
    r"\bquestion\s+papers?\s+updated\b",
    r"\bquestion\s+papers?\s+available\b",
    r"\bexam\s+timetable\b",
    r"\bexam\s+time\s*table\b",
    r"\bdraft\s+(?:exam\s+)?time\s*table\b",
    r"\bsemester[\s-]*end\s+examinations?\b",
    r"\bsemester\s+examinations?\b",
    r"\bexaminations?\s*,?\s*(?:dec(?:ember)?|jan(?:uary)?)\s*\d{0,4}\b",
    r"\btime\s*table\s+for\s+eligible\s+students\b",
    r"\bdraft\s+time\s*table\s+for\s+eligible\s+students\b",
    r"\bexam\s+schedule\b",
    r"\bvtu\s+sync\b",
    r"\bdownload\s+(?:the\s+)?question\s+papers?\b",
]

UNRELATED_ACADEMIC_PATTERNS = [
    r"\binternship\b",
    r"\bintern today\b",
    r"\bplacement\b",
    r"\bpost[\s-]?doctoral fellowship\b",
    r"\bpdc application\b",
    r"\bprovisional degree certificate\b",
    r"\bresults updated\b",
    r"\bresult announcement\b",
    r"\bscholarship\b",
    r"\bjob vacancy\b",
    r"\brecruitment\b",
    r"\badmission\b",
]

UNRELATED_CONTENT_PATTERNS = [
    r"\btelegram turns \d+\b",
    r"\btelegram features\b",
    r"\baugust features\b",
    r"\bsigned gifts\b",
    r"\bapp updates\b",
    r"\bdevelopers\b",
    r"\bcustom flows\b",
    r"\bartemis\b",
    r"\bnasa\b",
    r"\bcrew highlights\b",
    r"\bkarnataka rajyotsava\b",
    r"\byoutube\.com/live/",
]


def normalize(text):
    text = (text or "").lower()
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def find_matches(text, patterns):
    return [
        pattern for pattern in patterns
        if re.search(pattern, text, re.IGNORECASE)
    ]


def classify_document(message_text, extracted_text):
    message = normalize(message_text)
    document = normalize(extracted_text)
    combined = normalize(message + " " + document)

    if any(
        re.search(pattern, combined, re.IGNORECASE)
        for pattern in TEST_PATTERNS
    ):
        return {
            "category": "test_evidence",
            "score": 100,
            "reason": "Recognised project-generated test document."
        }

    if len(combined) < 40:
        return {
            "category": "uncertain",
            "score": 0,
            "reason": "Insufficient readable text."
        }

    paper_matches = find_matches(combined, EXAM_PAPER_PATTERNS)
    info_matches = find_matches(combined, EXAM_INFO_PATTERNS)
    academic_matches = find_matches(
        combined, UNRELATED_ACADEMIC_PATTERNS
    )
    content_matches = find_matches(
        combined, UNRELATED_CONTENT_PATTERNS
    )

    question_markers = len(re.findall(
        r"(?im)^\s*(?:q\s*\.?\s*\d+|question\s*\d+|\d+\s*[.)])",
        extracted_text or ""
    ))

    structural_markers = len(re.findall(
        r"\b(?:maximum marks|marks|answer all|answer any|"
        r"section [abc]|part [abc]|time allowed)\b",
        combined,
        re.IGNORECASE
    ))

    # An actual paper needs both paper-related wording and
    # supporting question/section/marks structure.
    if paper_matches and (
        question_markers >= 1 or structural_markers >= 2
    ):
        return {
            "category": "potential_exam_material",
            "score": min(
                95, 60 + 10 * question_markers
                + 10 * structural_markers
            ),
            "reason": "Question-paper indicators and document structure detected."
        }

    # Announcements and links about question papers are not
    # themselves evidence that a paper has leaked.
    if info_matches:
        return {
            "category": "exam_related_information",
            "score": min(95, 60 + 10 * len(info_matches)),
            "reason": "Examination information or question-paper announcement detected."
        }

    if academic_matches:
        return {
            "category": "unrelated_academic",
            "score": min(95, 60 + 10 * len(academic_matches)),
            "reason": "Unrelated academic indicators detected."
        }

    if content_matches:
        return {
            "category": "unrelated_content",
            "score": min(95, 60 + 10 * len(content_matches)),
            "reason": "General non-examination content detected."
        }

    return {
        "category": "uncertain",
        "score": 0,
        "reason": "No sufficiently strong classification indicators."
    }


def run_relevance_classification():
    records = Evidence.query.order_by(Evidence.id.asc()).all()

    summary = {
        "potential_exam_material": 0,
        "exam_related_information": 0,
        "unrelated_academic": 0,
        "unrelated_content": 0,
        "test_evidence": 0,
        "uncertain": 0,
        "total": len(records)
    }

    print("\nPAPER-LEAK SENTINEL")
    print("DOCUMENT RELEVANCE CLASSIFICATION V2")
    print("=" * 65)

    for evidence in records:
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

        summary[result["category"]] += 1

        print("\nEvidence:", evidence.evidence_id)
        print("Classification:", result["category"])
        print("Score:", result["score"])
        print("Reason:", result["reason"])

    print("\n" + "=" * 65)
    print("CLASSIFICATION SUMMARY")

    for category, count in summary.items():
        print(f"{category}: {count}")

    print("\nNo database records were modified.")



def save_relevance_assessments():
    from backend.app import app
    from backend.extensions import db
    from backend.models import Evidence, DocumentProcessing, RelevanceAssessment

    with app.app_context():
        records = Evidence.query.order_by(Evidence.id.asc()).all()

        counts = {
            "potential_exam_material": 0,
            "exam_related_information": 0,
            "unrelated_academic": 0,
            "unrelated_content": 0,
            "test_evidence": 0,
            "uncertain": 0
        }

        saved = 0

        try:
            for evidence in records:
                processing = DocumentProcessing.query.filter_by(
                    evidence_id=evidence.id
                ).first()

                extracted_text = (
                    processing.extracted_text
                    if processing
                    and processing.processing_status == "completed"
                    else ""
                )

                result = classify_document(
                    evidence.message_text,
                    extracted_text
                )

                assessment = RelevanceAssessment.query.filter_by(
                    evidence_id=evidence.id
                ).first()

                if assessment is None:
                    assessment = RelevanceAssessment(
                        evidence_id=evidence.id
                    )
                    db.session.add(assessment)

                assessment.category = result["category"]
                assessment.score = result["score"]
                assessment.reason = result["reason"]
                assessment.classifier_version = "v3"

                counts[result["category"]] += 1
                saved += 1

            db.session.commit()

        except Exception:
            db.session.rollback()
            raise

        print("\nRELEVANCE ASSESSMENTS SAVED")
        print("=" * 45)
        print("Records processed:", saved)

        for category, count in counts.items():
            print(f"{category}: {count}")

        print(
            "Total assessments in database:",
            RelevanceAssessment.query.count()
        )


if __name__ == "__main__":
    save_relevance_assessments()
