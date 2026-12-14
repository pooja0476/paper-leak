import hashlib
import re
import uuid
from pathlib import Path

import pymupdf
from werkzeug.utils import secure_filename

from backend.extensions import db
from backend.models import Examination, OfficialPaper, ReferenceQuestion
from integrated_workflow import extract_text

ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = ROOT / "storage" / "official_papers"


def register_examination(
    name, subject, exam_code, exam_date=None,
    start_time=None, end_time=None, description=None
):
    name = (name or "").strip()
    subject = (subject or "").strip()
    exam_code = (exam_code or "").strip().upper()

    if not name or not subject or not exam_code:
        raise ValueError("Name, subject and exam code are required.")

    if Examination.query.filter_by(exam_code=exam_code).first():
        raise ValueError("An examination with this exam code already exists.")

    examination = Examination(
        name=name,
        subject=subject,
        exam_code=exam_code,
        exam_date=exam_date,
        start_time=start_time,
        end_time=end_time,
        description=description,
        status="registered"
    )

    db.session.add(examination)
    db.session.commit()
    return examination


def extract_reference_questions(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    pattern = re.compile(
        r"(?im)^[ \t|]*Q[ \t]*\.?[ \t]*(\d{1,2}|S)\b[ \t|]*"
    )
    matches = list(pattern.finditer(text))
    sections = []

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():end].strip()

        next_number = None
        if index + 1 < len(matches):
            value = matches[index + 1].group(1)
            next_number = 5 if value.upper() == "S" else int(value)

        number = 5 if match.group(1).upper() == "S" else int(match.group(1))

        or_match = re.search(r"(?im)^[ \t|]*OR\b[ \t|:_-]*$", body)

        if next_number == number + 2 and or_match:
            sections.extend([
                body[:or_match.start()].strip(),
                body[or_match.end():].strip()
            ])
        else:
            sections.append(body)

    final_sections = []

    for section in sections:
        # Recognise an OCR-damaged or unnumbered CFG-to-PDA heading.
        special = re.search(
            r"(?i)(?=Convert\s+the\s+following\s+CFG[’']?s?\s+to\s+PDA)",
            section
        )

        if special and special.start() > 20:
            final_sections.append(section[:special.start()].strip())
            final_sections.append(section[special.start():].strip())
        else:
            final_sections.append(section)

    cleaned = []

    for section in final_sections:
        section = re.sub(r"[ \t]*\|[ \t]*", " ", section)
        section = re.sub(r"[ \t]+", " ", section)
        section = re.sub(r"\n{3,}", "\n\n", section)
        section = section.strip()

        if len(section) >= 10:
            cleaned.append(section)

    return cleaned


def upload_official_paper(examination_id, uploaded_file):
    if uploaded_file is None or not uploaded_file.filename:
        raise ValueError("Select a PDF file.")

    original_filename = secure_filename(uploaded_file.filename)

    if not original_filename.lower().endswith(".pdf"):
        raise ValueError("Only PDF files are accepted.")

    examination = db.session.get(Examination, examination_id)

    if examination is None:
        raise ValueError("Examination not found.")

    PAPER_DIR.mkdir(parents=True, exist_ok=True)

    stored_filename = f"{uuid.uuid4().hex}.pdf"
    destination = PAPER_DIR / stored_filename

    try:
        uploaded_file.save(destination)

        if not destination.is_file() or destination.stat().st_size == 0:
            raise ValueError("Uploaded PDF is empty.")

        file_hash = hashlib.sha256(destination.read_bytes()).hexdigest()

        existing_paper = OfficialPaper.query.filter_by(
            examination_id=examination.id,
            sha256_hash=file_hash
        ).first()

        if existing_paper:
            raise ValueError(
                "This exact PDF has already been uploaded for this examination."
            )


        with pymupdf.open(destination) as pdf:
            if len(pdf) == 0:
                raise ValueError("PDF contains no pages.")

            page_count = len(pdf)
            native_text = "\n".join(
                page.get_text("text") for page in pdf
            ).strip()

        if len(native_text) >= 50:
            full_text = native_text
            extraction_method = "PyMuPDF text extraction"
        else:
            print("Scanned PDF detected. Starting OCR...")
            full_text = extract_text(str(destination))
            extraction_method = "Tesseract OCR"

        if not full_text.strip():
            raise ValueError("No readable text could be extracted.")

        questions = extract_reference_questions(full_text)

        if not questions:
            raise ValueError(
                "No numbered questions identified. "
                "Please check the PDF layout and OCR output."
            )

        paper = OfficialPaper(
            examination_id=examination.id,
            original_filename=original_filename,
            stored_filename=stored_filename,
            storage_path=destination.relative_to(ROOT).as_posix(),
            sha256_hash=file_hash,
            page_count=page_count
        )

        db.session.add(paper)
        db.session.flush()

        for number, question_text in enumerate(questions, start=1):
            reference_question = ReferenceQuestion(
                examination_id=examination.id,
                paper_id=paper.id,
                question_number=str(number),
                question_text=question_text
            )
            db.session.add(reference_question)

        examination.status = "paper_uploaded"
        db.session.commit()

        print("Extraction method:", extraction_method)

        return {
            "paper": paper,
            "question_count": len(questions),
            "page_count": page_count,
            "sha256_hash": file_hash
        }

    except Exception:
        db.session.rollback()

        if destination.exists():
            destination.unlink()

        raise

