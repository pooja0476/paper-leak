from pathlib import Path
import json
from datetime import date, time, datetime

import pandas as pd
from flask import Flask, jsonify, request, session
from flask_cors import CORS

from backend.config import Config
from backend.extensions import db, migrate
from backend.auth import auth_bp
from backend import models
from backend.models import (Examination, OfficialPaper, ReferenceQuestion, Evidence, DocumentProcessing, RelevanceAssessment, User)
from backend.services.examination_service import (
    register_examination,
    upload_official_paper
)


app = Flask(__name__)

@app.cli.command("create-admin")
def create_admin():
    """Create the first administrator account interactively."""
    import click

    with app.app_context():
        db.create_all()

        if User.query.filter_by(role="admin").first():
            click.echo("An administrator account already exists.")
            return

        username = click.prompt("Admin username").strip()
        if not username:
            raise click.ClickException("Username cannot be empty.")

        email = click.prompt("Admin email (optional)", default="").strip() or None
        password = click.prompt(
            "Admin password", hide_input=True, confirmation_prompt=True
        )
        if len(password) < 12:
            raise click.ClickException("Use a password with at least 12 characters.")

        user = User(
            username=username,
            email=email,
            role="admin",
            is_active=True
        )
        user.set_password(password)
        db.session.add(user)

        try:
            db.session.commit()
        except Exception as error:
            db.session.rollback()
            raise click.ClickException(f"Could not create administrator: {error}")

        click.echo("Administrator account created successfully.")

app.config.from_object(Config)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

# Create the central database directory if it does not exist.
database_directory = Path(app.config["SQLALCHEMY_DATABASE_URI"].replace(
    "sqlite:///", ""
)).parent
database_directory.mkdir(parents=True, exist_ok=True)

CORS(
    app,
    origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    supports_credentials=True
)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False
app.config["PERMANENT_SESSION_LIFETIME"] = 28800
app.register_blueprint(auth_bp)

# Initialize database and migration extensions.
db.init_app(app)
migrate.init_app(app, db)

ROOT = Path(__file__).resolve().parent.parent


def read_json(filename):
    path = ROOT / filename
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def read_csv(filename):
    path = ROOT / filename
    if not path.exists():
        return []
    try:
        df = pd.read_csv(path).fillna("")
        return df.to_dict(orient="records")
    except (ValueError, OSError):
        return []


def serialize_examination(examination):
    return {
        "id": examination.id,
        "name": examination.name,
        "subject": examination.subject,
        "exam_code": examination.exam_code,
        "exam_date": (
            examination.exam_date.isoformat()
            if examination.exam_date else None
        ),
        "start_time": (
            examination.start_time.isoformat()
            if examination.start_time else None
        ),
        "end_time": (
            examination.end_time.isoformat()
            if examination.end_time else None
        ),
        "description": examination.description,
        "status": examination.status
    }


@app.route("/")
def home():
    return jsonify({
        "project": "Paper Leak Sentinel",
        "message": "Backend API is running",
        "status": "success"
    })


@app.route("/api/health")
def health():
    return jsonify({"status": "healthy"})


# --------------------------------------------------
# EXISTING ALERT API
# --------------------------------------------------

@app.route("/api/alerts")
def alerts():
    """Return genuine database alerts separately from legacy processing output."""
    database_alerts = []

    records = models.Alert.query.order_by(
        models.Alert.created_at.desc()
    ).all()

    for alert in records:
        evidence = db.session.get(models.Evidence, alert.evidence_id)
        detection = (
            db.session.get(models.DetectionResult, alert.detection_result_id)
            if alert.detection_result_id else None
        )
        examination = (
            db.session.get(Examination, alert.examination_id)
            if alert.examination_id else None
        )
        investigation = models.Investigation.query.filter_by(
            alert_id=alert.id
        ).first()

        database_alerts.append({
            "id": alert.id,
            "alert_code": alert.alert_code,
            "evidence_id": alert.evidence_id,
            "examination_id": alert.examination_id,
            "exam": examination.name if examination else "Examination not linked",
            "source_type": evidence.source_type if evidence else "Unknown",
            "source_name": evidence.source_name if evidence else "Unknown",
            "source_identifier": evidence.source_identifier if evidence else None,
            "channel_name": evidence.channel_name if evidence else None,
            "message_link": evidence.message_link if evidence else None,
            "collected_at": (
                alert.created_at.isoformat()
                if alert.created_at else None
            ),
            "risk_level": alert.risk_level,
            "status": alert.status,
            "reason": alert.reason or "No detection reason recorded.",
            "similarity_score": (
                float(detection.similarity_score)
                if detection and detection.similarity_score is not None
                else None
            ),
            "matched_text": detection.matched_text if detection else None,
            "investigation_id": investigation.id if investigation else None,
            "case_code": investigation.case_code if investigation else None,
            "investigation_status": investigation.status if investigation else None
        })

    return jsonify({
        "count": len(database_alerts),
        "alerts": database_alerts,
        "telegram_results": read_json("telegram_ocr_results.json"),
        "integrated_results": read_json("integrated_results.json"),
        "legacy_telegram_alerts": read_json("telegram_ocr_alerts.json"),
        "legacy_integrated_alerts": read_json("integrated_alerts.json")
    })


# EXISTING CENTRE ANALYSIS API
# --------------------------------------------------

@app.route("/api/centers")
def centers():
    anomaly = read_csv("member3/outputs/anomaly_results.csv")
    metrics = read_csv("member3/outputs/centre_metrics.csv")
    history = read_csv("member3/outputs/historical_comparison.csv")
    patterns = read_csv("member3/outputs/repeated_patterns.csv")

    return jsonify({
        "anomaly_results": anomaly,
        "centre_metrics": metrics,
        "historical_comparison": history,
        "repeated_patterns": patterns
    })


# --------------------------------------------------
# EXAMINATION MANAGEMENT APIs
# --------------------------------------------------

@app.route("/api/examinations", methods=["POST"])
def create_examination():
    user = db.session.get(User, session.get("user_id"))
    if user is None or user.role != "admin":
        return jsonify({"error": "Administrator access required."}), 403

    data = request.get_json(silent=True) or {}

    try:
        exam_date = (
            date.fromisoformat(data["exam_date"])
            if data.get("exam_date") else None
        )

        start_time = (
            time.fromisoformat(data["start_time"]).isoformat()
            if data.get("start_time") else None
        )

        end_time = (
            time.fromisoformat(data["end_time"]).isoformat()
            if data.get("end_time") else None
        )

        examination = register_examination(
            name=data.get("name"),
            subject=data.get("subject"),
            exam_code=data.get("exam_code"),
            exam_date=exam_date,
            start_time=start_time,
            end_time=end_time,
            description=data.get("description")
        )

        return jsonify({
            "message": "Examination registered successfully.",
            "examination": serialize_examination(examination)
        }), 201

    except ValueError as error:
        return jsonify({"error": str(error)}), 400


@app.route("/api/examinations", methods=["GET"])
def list_examinations():
    examinations = Examination.query.order_by(
        Examination.id.desc()
    ).all()

    return jsonify({
        "count": len(examinations),
        "examinations": [
            serialize_examination(exam) for exam in examinations
        ]
    })


@app.route(
    "/api/examinations/<int:examination_id>/papers",
    methods=["POST"]
)
def add_official_paper(examination_id):
    user = db.session.get(User, session.get("user_id"))
    if user is None or user.role != "admin":
        return jsonify({"error": "Administrator access required."}), 403

    uploaded_file = request.files.get("paper")

    try:
        result = upload_official_paper(
            examination_id,
            uploaded_file
        )

        paper = result["paper"]

        return jsonify({
            "message": "Official paper uploaded and processed successfully.",
            "paper": {
                "id": paper.id,
                "examination_id": paper.examination_id,
                "original_filename": paper.original_filename,
                "page_count": result["page_count"],
                "sha256_hash": result["sha256_hash"]
            },
            "extracted_question_count": result["question_count"]
        }), 201

    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    except Exception:
        app.logger.exception("Official paper upload failed.")
        return jsonify({
            "error": "Paper upload failed due to a server error."
        }), 500


@app.route(
    "/api/examinations/<int:examination_id>/questions",
    methods=["GET"]
)
def get_official_questions(examination_id):
    examination = db.session.get(Examination, examination_id)

    if examination is None:
        return jsonify({"error": "Examination not found."}), 404

    questions = ReferenceQuestion.query.filter_by(
        examination_id=examination_id
    ).order_by(ReferenceQuestion.id.asc()).all()

    return jsonify({
        "examination": serialize_examination(examination),
        "question_count": len(questions),
        "questions": [
            {
                "id": question.id,
                "paper_id": question.paper_id,
                "question_number": question.question_number,
                "question_text": question.question_text,
                "page_number": question.page_number
            }
            for question in questions
        ]
    })






@app.route(
    "/api/evidence/<int:evidence_id>/examination",
    methods=["PATCH"]
)
def assign_evidence_to_examination(evidence_id):
    evidence = db.session.get(Evidence, evidence_id)

    if evidence is None:
        return jsonify({"error": "Evidence not found."}), 404

    data = request.get_json(silent=True) or {}
    examination_id = data.get("examination_id")

    if not isinstance(examination_id, int) or isinstance(examination_id, bool):
        return jsonify({
            "error": "A valid integer examination_id is required."
        }), 400

    examination = db.session.get(Examination, examination_id)

    if examination is None:
        return jsonify({"error": "Examination not found."}), 404

    evidence.examination_id = examination.id

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "message": "Evidence associated with examination successfully.",
        "evidence_id": evidence.evidence_id,
        "examination_id": examination.id,
        "exam_code": examination.exam_code
    }), 200





@app.route("/api/evidence", methods=["GET"])
def list_all_evidence():
    records = Evidence.query.order_by(Evidence.id.desc()).all()
    results = []

    for evidence in records:
        assessment = RelevanceAssessment.query.filter_by(
            evidence_id=evidence.id
        ).first()

        processing = (
            DocumentProcessing.query
            .filter_by(evidence_id=evidence.id)
            .order_by(DocumentProcessing.id.desc())
            .first()
        )

        examination = (
            db.session.get(Examination, evidence.examination_id)
            if evidence.examination_id else None
        )

        results.append({
            "id": evidence.id,
            "evidence_id": evidence.evidence_id,
            "source_type": evidence.source_type,
            "source": evidence.channel_name or evidence.source_name,
            "message_link": evidence.message_link,
            "message_text": evidence.message_text,
            "original_date": evidence.original_date,
            "collected_at": evidence.collected_at,
            "media_path": evidence.media_path,
            "media_type": evidence.media_type,
            "sha256_hash": evidence.sha256_hash,
            "collection_status": evidence.collection_status,
            "examination_id": evidence.examination_id,
            "exam_code": examination.exam_code if examination else None,
            "exam_name": examination.name if examination else None,
            "automated_assessment": {
                "category": assessment.category,
                "score": assessment.score,
                "reason": assessment.reason,
                "classifier_version": assessment.classifier_version
            } if assessment else None,
            "review_status": assessment.review_status if assessment else "not_reviewed",
            "reviewed_category": assessment.reviewed_category if assessment else None,
            "reviewer": assessment.reviewer if assessment else None,
            "review_notes": assessment.review_notes if assessment else None,
            "extracted_text": processing.extracted_text if processing else None,
            "processing_status": processing.processing_status if processing else "not_processed"
        })

    return jsonify({
        "count": len(results),
        "evidence": results
    }), 200




# Investigation management API
from datetime import datetime
from backend.models import Alert, Investigation, InvestigationNote, AuditLog


def serialize_investigation(case):
    alert = db.session.get(Alert, case.alert_id)

    return {
        "id": case.id,
        "case_code": case.case_code,
        "alert_id": case.alert_id,
        "alert_code": alert.alert_code if alert else None,
        "risk_level": alert.risk_level if alert else None,
        "alert_status": alert.status if alert else None,
        "alert_reason": alert.reason if alert else None,
        "assigned_to": case.assigned_to,
        "status": case.status,
        "decision": case.decision,
        "created_at": case.created_at.isoformat() if case.created_at else None,
        "updated_at": case.updated_at.isoformat() if case.updated_at else None
    }


def record_investigation_audit(action, case, details):
    user_id = session.get("user_id")
    if not user_id:
        raise RuntimeError("An authenticated user is required for audit logging.")

    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type="investigation",
        entity_id=str(case.id),
        details=details
    )
    db.session.add(entry)
    return True


@app.route("/api/investigations", methods=["GET"])
def list_investigations():
    cases = Investigation.query.order_by(
        Investigation.id.desc()
    ).all()

    return jsonify({
        "count": len(cases),
        "investigations": [
            serialize_investigation(case) for case in cases
        ]
    }), 200


@app.route(
    "/api/alerts/<int:alert_id>/investigation",
    methods=["POST"]
)
def create_investigation(alert_id):
    alert = db.session.get(Alert, alert_id)

    if alert is None:
        return jsonify({"error": "Alert not found."}), 404

    existing = Investigation.query.filter_by(
        alert_id=alert_id
    ).first()

    if existing:
        return jsonify({
            "message": "An investigation already exists for this alert.",
            "investigation": serialize_investigation(existing)
        }), 200

    case = Investigation(
        case_code=f"PLS-INV-{alert.id}",
        alert_id=alert.id,
        status="open",
        decision="pending"
    )

    db.session.add(case)
    db.session.flush()

    record_investigation_audit(
        "investigation_created",
        case,
        f"Investigation created for alert {alert.alert_code}."
    )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "message": "Investigation created successfully.",
        "investigation": serialize_investigation(case)
    }), 201


@app.route(
    "/api/investigations/<int:investigation_id>",
    methods=["GET"]
)
def get_investigation(investigation_id):
    case = db.session.get(Investigation, investigation_id)

    if case is None:
        return jsonify({"error": "Investigation not found."}), 404

    notes = InvestigationNote.query.filter_by(
        investigation_id=case.id
    ).order_by(InvestigationNote.id.desc()).all()

    audit_entries = AuditLog.query.filter_by(
        entity_type="investigation",
        entity_id=str(case.id)
    ).order_by(AuditLog.id.desc()).all()

    result = serialize_investigation(case)

    result["notes"] = [
        {
            "id": note.id,
            "note": note.note,
            "author": (
                db.session.get(User, note.user_id).username
                if note.user_id and db.session.get(User, note.user_id)
                else "Unknown user"
            ),
            "created_at": (
                note.created_at.isoformat() if note.created_at else None
            )
        }
        for note in notes
    ]

    result["history"] = [
        {
            "id": entry.id,
            "action": entry.action,
            "details": entry.details,
            "author": (
                db.session.get(User, entry.user_id).username
                if entry.user_id and db.session.get(User, entry.user_id)
                else "System"
            ),
            "created_at": (
                entry.created_at.isoformat()
                if entry.created_at else None
            )
        }
        for entry in audit_entries
    ]

    return jsonify({"investigation": result}), 200


@app.route(
    "/api/investigations/<int:investigation_id>",
    methods=["PATCH"]
)
def update_investigation(investigation_id):
    case = db.session.get(Investigation, investigation_id)

    if case is None:
        return jsonify({"error": "Investigation not found."}), 404

    data = request.get_json(silent=True) or {}

    allowed_statuses = {
        "open", "in_progress", "under_review", "closed"
    }
    allowed_decisions = {
        "pending", "verified", "dismissed", "inconclusive"
    }

    new_status = data.get("status")
    new_decision = data.get("decision")

    if new_status is None and new_decision is None:
        return jsonify({
            "error": "Provide a status or decision to update."
        }), 400

    if new_status is not None and new_status not in allowed_statuses:
        return jsonify({"error": "Invalid investigation status."}), 400

    if new_decision is not None and new_decision not in allowed_decisions:
        return jsonify({"error": "Invalid investigation decision."}), 400

    changes = []

    if new_status is not None:
        case.status = new_status
        changes.append(f"status changed to {new_status}")

    if new_decision is not None:
        case.decision = new_decision
        changes.append(f"decision changed to {new_decision}")

    case.updated_at = datetime.utcnow()

    record_investigation_audit(
        "investigation_updated",
        case,
        "; ".join(changes)
    )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "message": "Investigation updated successfully.",
        "investigation": serialize_investigation(case)
    }), 200


@app.route(
    "/api/investigations/<int:investigation_id>/notes",
    methods=["POST"]
)
def add_investigation_note(investigation_id):
    case = db.session.get(Investigation, investigation_id)

    if case is None:
        return jsonify({"error": "Investigation not found."}), 404

    data = request.get_json(silent=True) or {}
    note_text = (data.get("note") or "").strip()

    if not note_text:
        return jsonify({"error": "Investigation note cannot be empty."}), 400

    if len(note_text) > 10000:
        return jsonify({"error": "Investigation note is too long."}), 400

    note = InvestigationNote(
        investigation_id=case.id,
        user_id=session["user_id"],
        note=note_text
    )

    db.session.add(note)

    record_investigation_audit(
        "investigation_note_added",
        case,
        "An investigation note was added."
    )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({
        "message": "Investigation note added successfully.",
        "note_id": note.id
    }), 201


# Investigator evidence review API

REVIEW_CATEGORIES = {
    "potential_exam_material",
    "exam_related_information",
    "unrelated_academic",
    "unrelated_content",
    "test_evidence",
    "uncertain"
}


@app.route("/api/evidence/review-queue", methods=["GET"])
def get_evidence_review_queue():
    assessments = (
        RelevanceAssessment.query
        .join(Evidence, Evidence.id == RelevanceAssessment.evidence_id)
        .filter(
            RelevanceAssessment.category == "uncertain",
            RelevanceAssessment.review_status == "pending"
        )
        .order_by(RelevanceAssessment.id.asc())
        .all()
    )

    results = []

    for assessment in assessments:
        evidence = db.session.get(Evidence, assessment.evidence_id)
        processing = DocumentProcessing.query.filter_by(
            evidence_id=evidence.id
        ).first()

        results.append({
            "assessment_id": assessment.id,
            "evidence_db_id": evidence.id,
            "evidence_id": evidence.evidence_id,
            "source": evidence.source_name,
            "source_type": evidence.source_type,
            "message_link": evidence.message_link,
            "message_text": evidence.message_text,
            "media_path": evidence.media_path,
            "media_type": evidence.media_type,
            "sha256_hash": evidence.sha256_hash,
            "extracted_text": (
                processing.extracted_text
                if processing and processing.processing_status == "completed"
                else None
            ),
            "processing_status": (
                processing.processing_status if processing else "not_processed"
            ),
            "automated_assessment": {
                "category": assessment.category,
                "score": assessment.score,
                "reason": assessment.reason,
                "classifier_version": assessment.classifier_version
            },
            "review_status": assessment.review_status
        })

    return jsonify({
        "count": len(results),
        "review_queue": results
    })


@app.route(
    "/api/evidence/<int:evidence_id>/review",
    methods=["PATCH"]
)
def review_evidence(evidence_id):
    evidence = db.session.get(Evidence, evidence_id)

    if evidence is None:
        return jsonify({"error": "Evidence not found."}), 404

    assessment = RelevanceAssessment.query.filter_by(
        evidence_id=evidence.id
    ).first()

    if assessment is None:
        return jsonify({"error": "Relevance assessment not found."}), 404

    data = request.get_json(silent=True) or {}

    reviewed_category = data.get("reviewed_category")
    reviewer = data.get("reviewer")
    review_notes = data.get("review_notes", "")
    examination_id = data.get("examination_id")

    if reviewed_category not in REVIEW_CATEGORIES:
        return jsonify({
            "error": "Invalid reviewed_category.",
            "allowed_categories": sorted(REVIEW_CATEGORIES)
        }), 400

    if not isinstance(reviewer, str) or not reviewer.strip():
        return jsonify({"error": "Reviewer is required."}), 400

    if len(reviewer.strip()) > 120:
        return jsonify({"error": "Reviewer name is too long."}), 400

    if not isinstance(review_notes, str) or len(review_notes) > 5000:
        return jsonify({
            "error": "Review notes must be text up to 5000 characters."
        }), 400

    examination = None

    if reviewed_category == "potential_exam_material":
        if (
            not isinstance(examination_id, int)
            or isinstance(examination_id, bool)
        ):
            return jsonify({
                "error": "A valid integer examination_id is required for potential exam material."
            }), 400

        examination = db.session.get(Examination, examination_id)

        if examination is None:
            return jsonify({"error": "Examination not found."}), 404

    elif examination_id is not None:
        return jsonify({
            "error": "Only potential_exam_material can be linked to an examination."
        }), 400

    assessment.reviewed_category = reviewed_category
    assessment.reviewer = reviewer.strip()
    assessment.review_notes = review_notes.strip()
    assessment.review_status = "reviewed"
    assessment.reviewed_at = datetime.utcnow()

    evidence.examination_id = examination.id if examination else None

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Evidence review could not be saved.")
        return jsonify({"error": "Could not save evidence review."}), 500

    return jsonify({
        "message": "Evidence review saved successfully.",
        "evidence_id": evidence.evidence_id,
        "automated_category": assessment.category,
        "reviewed_category": assessment.reviewed_category,
        "review_status": assessment.review_status,
        "reviewer": assessment.reviewer,
        "review_notes": assessment.review_notes,
        "examination_id": evidence.examination_id,
        "reviewed_at": assessment.reviewed_at.isoformat()
    }), 200


@app.route(
    "/api/examinations/<int:examination_id>/detect",
    methods=["POST"]
)
def trigger_examination_detection(examination_id):
    from backend.services.detection_service import run_detection

    try:
        result = run_detection(examination_id)
        return jsonify({
            "message": "Detection run completed.",
            "summary": result
        }), 200

    except ValueError as error:
        db.session.rollback()
        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("Examination detection failed.")
        return jsonify({
            "error": "Detection failed. Check the backend log."
        }), 500

@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "File is too large. Maximum upload size is 25 MB."
    }), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

