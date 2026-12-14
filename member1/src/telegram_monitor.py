import os
import sys
import hashlib
from pathlib import Path
from datetime import datetime, timezone

from dotenv import load_dotenv
from telethon import TelegramClient, events

# ==========================================
# PROJECT PATHS
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MEMBER1_DIR = PROJECT_ROOT / "member1"
EVIDENCE_DIR = MEMBER1_DIR / "data" / "evidence"
SESSION_PATH = MEMBER1_DIR / "data" / "telegram_session"

sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.evidence_service import save_telegram_evidence, telegram_evidence_exists

# ==========================================
# LOAD TELEGRAM CREDENTIALS
# ==========================================

load_dotenv(MEMBER1_DIR / ".env")

api_id_value = os.getenv("API_ID")
API_HASH = os.getenv("API_HASH")

if not api_id_value or not API_HASH:
    raise RuntimeError(
        "Telegram API_ID or API_HASH is missing from member1/.env"
    )

API_ID = int(api_id_value)

client = TelegramClient(
    str(SESSION_PATH),
    API_ID,
    API_HASH
)

# ==========================================
# SHA-256 HASH CALCULATION
# ==========================================

def calculate_sha256(file_path):
    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(4096), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


# ==========================================
# DOWNLOAD IMAGE / PDF EVIDENCE
# ==========================================

async def download_media_evidence(message, evidence_id):

    if not message.photo and not message.document:
        return None, None, None

    mime_type = message.file.mime_type if message.file else None

    if message.photo:
        media_type = mime_type or "image/jpeg"
        extension = message.file.ext or ".jpg"

    elif message.document and (
        mime_type == "application/pdf"
        or (mime_type and mime_type.startswith("image/"))
    ):
        media_type = mime_type
        extension = message.file.ext or (
            ".pdf" if mime_type == "application/pdf" else ".jpg"
        )

    else:
        return None, None, None

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    destination = EVIDENCE_DIR / f"{evidence_id}{extension}"

    downloaded_path = await message.download_media(
        file=str(destination)
    )

    if not downloaded_path:
        return None, None, None

    downloaded_path = Path(downloaded_path)
    file_hash = calculate_sha256(downloaded_path)

    relative_path = downloaded_path.resolve().relative_to(
        PROJECT_ROOT
    ).as_posix()

    print("Media downloaded:", relative_path)
    print("SHA-256:", file_hash)

    return relative_path, media_type, file_hash


# ==========================================
# SAVE TELEGRAM MESSAGE TO CENTRAL DATABASE
# ==========================================

async def process_message(message, entity, channel):

    if not message:
        return

    collected_at = datetime.now(timezone.utc).isoformat()

    original_date = (
        message.date.isoformat()
        if message.date
        else None
    )

    username = getattr(entity, "username", None)

    if username:
        message_link = f"https://t.me/{username}/{message.id}"
    else:
        message_link = "No public message link"

    evidence_id = f"TG_{entity.id}_{message.id}"

    # Skip existing evidence before downloading media.
    if telegram_evidence_exists(evidence_id):
        print("Evidence already exists; skipped:", evidence_id)
        return

    media_path, media_type, sha256_hash = (
        await download_media_evidence(message, evidence_id)
    )

    saved = save_telegram_evidence(
        evidence_id=evidence_id,
        channel_name=channel,
        channel_id=entity.id,
        message_id=message.id,
        message_link=message_link,
        message_text=message.message or "",
        original_date=original_date,
        collected_at=collected_at,
        media_path=media_path,
        media_type=media_type,
        sha256_hash=sha256_hash
    )

    if saved:
        print("Saved to CENTRAL DATABASE:", evidence_id)
    else:
        print("Evidence already exists; skipped duplicate:", evidence_id)

    print("Message link:", message_link)


# ==========================================
# RESOLVE AN AUTHORISED TELEGRAM CHANNEL
# ==========================================

async def resolve_channel(channel):

    try:
        return await client.get_entity(channel)

    except Exception:
        # Search only dialogs already accessible to this account.
        async for dialog in client.iter_dialogs():

            if (
                dialog.is_channel
                and dialog.name.strip().lower()
                == channel.strip().lower()
            ):
                return dialog.entity

        raise ValueError(
            f"Channel '{channel}' is not accessible to this Telegram account."
        )


# ==========================================
# MAIN TELEGRAM MONITOR
# ==========================================

async def main():

    print("Connecting to Telegram...")

    await client.start()

    print("Telegram connected successfully!")

    channels_file = MEMBER1_DIR / "channels.txt"

    if not channels_file.exists():
        raise FileNotFoundError(
            f"Channel configuration not found: {channels_file}"
        )

    with open(channels_file, "r", encoding="utf-8") as file:
        channels = [
            line.strip().lstrip("@")
            for line in file
            if line.strip() and not line.strip().startswith("#")
        ]

    if not channels:
        print("No channels configured in channels.txt.")
        return

    monitored_entities = []
    monitored_ids = set()

    # ======================================
    # INITIAL COLLECTION FROM EVERY CHANNEL
    # ======================================

    for channel in channels:

        print(f"\nCollecting initial messages from {channel}")

        try:
            entity = await resolve_channel(channel)

            if entity.id not in monitored_ids:
                monitored_entities.append(entity)
                monitored_ids.add(entity.id)

            async for message in client.iter_messages(
                entity,
                limit=5
            ):
                await process_message(message, entity, channel)

        except Exception as error:
            print(f"Could not read {channel}: {error}")
            continue

    # ======================================
    # CONTINUOUS MONITORING
    # ======================================

    if not monitored_entities:
        print("No channels could be accessed. Monitoring stopped.")
        return

    async def new_message_handler(event):

        try:
            entity = await event.get_chat()

            channel = (
                getattr(entity, "username", None)
                or getattr(entity, "title", None)
                or str(entity.id)
            )

            print(f"\nNew message detected in {channel}")

            await process_message(
                event.message,
                entity,
                channel
            )

        except Exception as error:
            print("Error processing new message:", error)

    client.add_event_handler(
        new_message_handler,
        events.NewMessage(chats=monitored_entities)
    )

    print("\n===================================")
    print("CONTINUOUS TELEGRAM MONITORING ON")
    print("Listening for new messages...")
    print("New evidence will be saved to the central database.")
    print("Press Ctrl + C to stop monitoring.")
    print("===================================")

    await client.run_until_disconnected()


# ==========================================
# RUN PROGRAM
# ==========================================

if __name__ == "__main__":

    try:
        with client:
            client.loop.run_until_complete(main())

    except KeyboardInterrupt:
        print("\nTelegram monitoring stopped.")

    except Exception as error:
        print(f"\nTelegram monitor stopped due to an error: {error}")
        print("Check your Telegram configuration and internet connection.")
