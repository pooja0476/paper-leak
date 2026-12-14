import hashlib
import sqlite3
from pathlib import Path

from backend.app import app
from backend.extensions import db
from backend.models import Evidence

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DB = ROOT / "member1" / "data" / "evidence.db"


def resolve_media_path(original_path, expected_hash):
    if not original_path:
        return None

    relative = Path(str(original_path).replace("\\", "/"))

    candidates = (
        [relative] if relative.is_absolute()
        else [ROOT / relative, ROOT / "member1" / relative]
    )

    media_file = next(
        (path.resolve() for path in candidates if path.exists()),
        None
    )

    if media_file is None:
        raise FileNotFoundError(
            f"Evidence media file not found: {original_path}"
        )

    try:
        stored_path = media_file.relative_to(ROOT).as_posix()
    except ValueError:
        raise ValueError("Media file is outside the project directory.")

    actual_hash = hashlib.sha256(media_file.read_bytes()).hexdigest()

    if expected_hash and actual_hash.lower() != expected_hash.lower():
        raise ValueError(
            f"SHA-256 mismatch for media file: {original_path}"
        )

    return stored_path


def migrate():
    if not SOURCE_DB.exists():
        raise FileNotFoundError("Original evidence database not found.")

    source_uri = (
        f"file:{SOURCE_DB.resolve().as_posix()}?mode=ro"
    )

    with sqlite3.connect(source_uri, uri=True) as source:
        source.row_factory = sqlite3.Row

        records = source.execute("""
            SELECT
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
            FROM evidence
        """).fetchall()

    imported = 0
    skipped = 0

    with app.app_context():
        try:
            existing_ids = {
                row[0] for row in
                db.session.query(Evidence.evidence_id).all()
            }

            for record in records:
                evidence_id = record["evidence_id"]

                if evidence_id in existing_ids:
                    skipped += 1
                    continue

                stored_media_path = resolve_media_path(
                    record["media_path"],
                    record["sha256_hash"]
                )

                evidence = Evidence(
                    evidence_id=evidence_id,
                    source_type="telegram",
                    source_name=record["channel_name"],
                    source_identifier=(
                        str(record["channel_id"])
                        if record["channel_id"] is not None
                        else None
                    ),
                    channel_name=record["channel_name"],
                    channel_id=(
                        str(record["channel_id"])
                        if record["channel_id"] is not None
                        else None
                    ),
                    message_id=record["message_id"],
                    message_link=record["message_link"],
                    message_text=record["message_text"],
                    original_date=record["original_date"],
                    collected_at=record["collected_at"],
                    media_path=stored_media_path,
                    media_type=record["media_type"],
                    sha256_hash=record["sha256_hash"],
                    collection_status="collected"
                )

                db.session.add(evidence)
                existing_ids.add(evidence_id)
                imported += 1

            db.session.commit()

            print("EVIDENCE MIGRATION SUCCESSFUL")
            print("Source records:", len(records))
            print("New records imported:", imported)
            print("Existing records skipped:", skipped)

            total = db.session.query(Evidence).count()
            print("Central evidence record count:", total)

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    migrate()
