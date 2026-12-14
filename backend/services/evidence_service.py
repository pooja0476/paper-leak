from backend.extensions import db
from backend.models import Evidence


def save_telegram_evidence(
    evidence_id,
    channel_name,
    channel_id,
    message_id,
    message_link,
    message_text,
    original_date,
    collected_at,
    media_path,
    media_type,
    sha256_hash
):
    from backend.app import app

    with app.app_context():
        existing = Evidence.query.filter_by(
            evidence_id=evidence_id
        ).first()

        if existing:
            return False

        evidence = Evidence(
            evidence_id=evidence_id,
            source_type="telegram",
            source_name=channel_name,
            source_identifier=str(channel_id),
            channel_name=channel_name,
            channel_id=str(channel_id),
            message_id=message_id,
            message_link=message_link,
            message_text=message_text,
            original_date=original_date,
            collected_at=collected_at,
            media_path=(
                media_path.replace("\\", "/")
                if media_path else None
            ),
            media_type=media_type,
            sha256_hash=sha256_hash,
            collection_status="collected"
        )

        try:
            db.session.add(evidence)
            db.session.commit()
            return True

        except Exception:
            db.session.rollback()
            raise

def telegram_evidence_exists(evidence_id):
    from backend.app import app

    with app.app_context():
        return (
            db.session.query(Evidence.id)
            .filter_by(evidence_id=evidence_id)
            .first()
            is not None
        )
