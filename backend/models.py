from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash

from backend.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="investigator")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Examination(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(150), nullable=False)
    exam_code = db.Column(db.String(80), unique=True, nullable=False)
    exam_date = db.Column(db.Date, nullable=True)
    start_time = db.Column(db.String(20))
    end_time = db.Column(db.String(20))
    description = db.Column(db.Text)
    status = db.Column(db.String(30), nullable=False, default="scheduled")
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    papers = db.relationship(
        "OfficialPaper", back_populates="examination",
        cascade="all, delete-orphan"
    )
    reference_questions = db.relationship(
        "ReferenceQuestion", back_populates="examination",
        cascade="all, delete-orphan"
    )


class OfficialPaper(db.Model):
    __tablename__ = "official_papers"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    storage_path = db.Column(db.String(500), nullable=False)
    sha256_hash = db.Column(db.String(64), nullable=False)
    page_count = db.Column(db.Integer)
    uploaded_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    examination = db.relationship("Examination", back_populates="papers")


class ReferenceQuestion(db.Model):
    __tablename__ = "reference_questions"

    id = db.Column(db.Integer, primary_key=True)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=False
    )
    paper_id = db.Column(
        db.Integer, db.ForeignKey("official_papers.id"), nullable=False
    )
    question_number = db.Column(db.String(30))
    question_text = db.Column(db.Text, nullable=False)
    page_number = db.Column(db.Integer)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)

    examination = db.relationship(
        "Examination", back_populates="reference_questions"
    )


class MonitoringSource(db.Model):
    __tablename__ = "monitoring_sources"

    id = db.Column(db.Integer, primary_key=True)
    source_type = db.Column(db.String(30), nullable=False)
    source_name = db.Column(db.String(200), nullable=False)
    source_identifier = db.Column(db.String(500), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class Evidence(db.Model):
    __tablename__ = "evidence"

    id = db.Column(db.Integer, primary_key=True)
    evidence_id = db.Column(db.String(150), unique=True, nullable=False)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=True
    )
    source_type = db.Column(db.String(30), nullable=False, default="telegram")
    source_name = db.Column(db.String(200))
    source_identifier = db.Column(db.String(500))
    channel_name = db.Column(db.String(200))
    channel_id = db.Column(db.String(100))
    message_id = db.Column(db.Integer)
    message_link = db.Column(db.String(1000))
    message_text = db.Column(db.Text)
    original_date = db.Column(db.String(100))
    collected_at = db.Column(db.String(100))
    media_path = db.Column(db.String(500))
    media_type = db.Column(db.String(50))
    sha256_hash = db.Column(db.String(64))
    collection_status = db.Column(
        db.String(30), nullable=False, default="collected"
    )
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class DocumentProcessing(db.Model):
    __tablename__ = "document_processing"

    id = db.Column(db.Integer, primary_key=True)
    evidence_id = db.Column(
        db.Integer, db.ForeignKey("evidence.id"), nullable=False
    )
    extracted_text = db.Column(db.Text)
    extraction_method = db.Column(db.String(50))
    page_count = db.Column(db.Integer)
    processing_status = db.Column(
        db.String(30), nullable=False, default="pending"
    )
    error_message = db.Column(db.Text)
    processed_at = db.Column(db.DateTime(timezone=True))


class DetectionResult(db.Model):
    __tablename__ = "detection_results"

    id = db.Column(db.Integer, primary_key=True)
    evidence_id = db.Column(
        db.Integer, db.ForeignKey("evidence.id"), nullable=False
    )
    reference_question_id = db.Column(
        db.Integer, db.ForeignKey("reference_questions.id"), nullable=True
    )
    similarity_score = db.Column(db.Float, nullable=False)
    matching_method = db.Column(db.String(50), nullable=False)
    matched_text = db.Column(db.Text)
    risk_level = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    alert_code = db.Column(db.String(100), unique=True, nullable=False)
    evidence_id = db.Column(
        db.Integer, db.ForeignKey("evidence.id"), nullable=False
    )
    detection_result_id = db.Column(
        db.Integer, db.ForeignKey("detection_results.id"), nullable=True
    )
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=True
    )
    risk_level = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="pending")
    reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class Investigation(db.Model):
    __tablename__ = "investigations"

    id = db.Column(db.Integer, primary_key=True)
    case_code = db.Column(db.String(100), unique=True, nullable=False)
    alert_id = db.Column(
        db.Integer, db.ForeignKey("alerts.id"), nullable=False
    )
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(db.String(30), nullable=False, default="pending")
    decision = db.Column(db.String(30))
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class InvestigationNote(db.Model):
    __tablename__ = "investigation_notes"

    id = db.Column(db.Integer, primary_key=True)
    investigation_id = db.Column(
        db.Integer, db.ForeignKey("investigations.id"), nullable=False
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    note = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class CentreRecord(db.Model):
    __tablename__ = "centre_records"

    id = db.Column(db.Integer, primary_key=True)
    centre_code = db.Column(db.String(100), nullable=False)
    examination_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id"), nullable=True
    )
    average_score = db.Column(db.Float)
    top_scorer_percentage = db.Column(db.Float)
    historical_average = db.Column(db.Float)
    score_change = db.Column(db.Float)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class AnomalyResult(db.Model):
    __tablename__ = "anomaly_results"

    id = db.Column(db.Integer, primary_key=True)
    centre_record_id = db.Column(
        db.Integer, db.ForeignKey("centre_records.id"), nullable=False
    )
    anomaly_score = db.Column(db.Float)
    anomaly_flag = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(100))
    entity_id = db.Column(db.String(100))
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now)


class RelevanceAssessment(db.Model):
    __tablename__ = "relevance_assessments"

    id = db.Column(db.Integer, primary_key=True)

    evidence_id = db.Column(
        db.Integer,
        db.ForeignKey("evidence.id"),
        nullable=False,
        unique=True,
        index=True
    )

    category = db.Column(db.String(50), nullable=False)
    score = db.Column(db.Integer, nullable=False, default=0)
    reason = db.Column(db.Text, nullable=False)

    classifier_version = db.Column(
        db.String(20),
        nullable=False,
        default="v2"
    )

    classified_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    evidence = db.relationship("Evidence")

    review_status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    reviewed_category = db.Column(db.String(50), nullable=True)
    reviewer = db.Column(db.String(120), nullable=True)
    review_notes = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
