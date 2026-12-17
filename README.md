# Paper-Leak Sentinel

**An Intelligent Examination Paper Leak Detection and Monitoring System**

Paper-Leak Sentinel is an integrated examination-monitoring system designed to help authorised administrators identify potentially leaked examination material and unusual examination-centre performance patterns.

The system combines Telegram monitoring, digital evidence collection, OCR-based text extraction, question similarity analysis, centre-wise anomaly analysis, investigation management, and a React-based administrative dashboard.

**Important:** System-generated alerts and anomaly scores are investigative signals. They are not proof that an examination paper has leaked or that malpractice has occurred. All findings require human verification.

## 1. Problem Statement

Examination paper leaks can affect the fairness and credibility of examinations. Manually monitoring online sources, examining shared documents, and identifying unusual examination performance patterns can be difficult and time-consuming.

Paper-Leak Sentinel aims to support this process by collecting digital evidence, extracting and comparing examination content, identifying unusual performance patterns, and providing an administrative interface for reviewing potential concerns.

## 2. Key Features

- **Telegram Monitoring:** Monitors configured Telegram channels and collects messages and shared media.
- **Digital Evidence Collection:** Stores evidence metadata and downloaded files with SHA-256 integrity verification.
- **OCR Processing:** Extracts text from images and PDF documents using Tesseract OCR.
- **Evidence Classification:** Categorises collected evidence for further review.
- **Question Similarity Detection:** Compares extracted content with registered examination questions using TF-IDF and fuzzy text matching.
- **Risk-based Alerts:** Generates alerts based on configurable similarity thresholds.
- **Examination Management:** Supports registering examinations, uploading official papers, and managing reference questions.
- **Evidence Review:** Allows authorised reviewers to inspect evidence classifications and record decisions.
- **Investigation Management:** Supports investigation status updates, notes, and audit history.
- **Centre-wise Analysis:** Displays unusual examination-centre performance patterns.
- **Historical Analysis:** Compares current and historical centre performance.
- **Admin Dashboard:** Provides a central interface for examinations, evidence, alerts, investigations, and centre analytics.

## 3. System Architecture

```text
                 TELEGRAM CHANNELS
                         |
                         v
             MEMBER 1: TELEGRAM MONITOR
                         |
                  Messages and Media
                         |
                         v
               EVIDENCE COLLECTION
                         |
                   SHA-256 HASHING
                         |
                         v
              FLASK / SQLALCHEMY BACKEND
                         |
                         v
               MEMBER 2: EVIDENCE
                  OCR AND ANALYSIS
                         |
                  TEXT EXTRACTION
                         |
                QUESTION COMPARISON
                         |
                  RISK-BASED ALERTS
                         |
                         v
               INVESTIGATION WORKFLOW
                         |
                         v
              MEMBER 4: ADMIN DASHBOARD
                         ^
                         |
                  FLASK REST API
                         ^
                         |
             MEMBER 3: CENTRE ANALYSIS
                         |
                  ANOMALY DETECTION
                         |
                 HISTORICAL COMPARISON
                         |
                     CSV OUTPUTS
```

The application uses a Flask backend with SQLAlchemy for application records and a React frontend for administration. Centre-analysis outputs are supplied through generated CSV files.

Telegram collection and evidence processing are separate workflow steps. Collected evidence can be processed through the backend evidence-processing module.

## 4. Technologies Used

| Component | Technologies |
|---|---|
| Programming | Python |
| Telegram Monitoring | Telethon |
| Backend | Flask, Flask-CORS |
| Database | SQLite, SQLAlchemy |
| Frontend | React, Vite |
| OCR | Tesseract OCR |
| PDF Processing | PyMuPDF |
| Image Processing | Pillow |
| Text Similarity | TF-IDF, cosine similarity, RapidFuzz |
| Machine Learning | Scikit-learn, Isolation Forest |
| Data Processing | Pandas |
| File Integrity | SHA-256 |
| Icons | Lucide React |

## 5. Project Structure

```text
paper-leak/
|
|-- backend/
|   |-- app.py
|   |-- auth.py
|   |-- config.py
|   |-- models.py
|   |-- process_evidence.py
|   |-- services/
|
|-- member1/
|   |-- database/
|   |-- src/
|   |   |-- telegram_monitor.py
|   |   |-- verify_evidence.py
|   |-- channels.txt
|   |-- README.md
|
|-- member3/
|   |-- data/
|   |-- outputs/
|   |-- src/
|
|-- Member4/
|   |-- src/
|   |   |-- main.jsx
|   |   |-- EvidenceManagement.jsx
|   |   |-- ExaminationManagement.jsx
|   |   |-- style.css
|   |-- package.json
|   |-- package-lock.json
|   |-- index.html
|
|-- migrations/
|-- instance/                 Local database
|-- storage/                  Local uploaded evidence and papers
|
|-- integrated_workflow.py
|-- telegram_ocr_integration.py
|-- question_matching.py
|-- read_image.py
|-- read_pdf.py
|-- text_matching.py
|-- requirements.txt
|-- README.md
|-- .gitignore
```

Some generated files and local folders may differ depending on the runtime environment. The `instance/` database, `storage/` files, credentials, and other private runtime data are intentionally excluded from Git.

## 6. Team Responsibilities

### Member 1 â€“ Telegram Monitoring and Evidence Collection

- Telegram authentication and channel monitoring using Telethon.
- Collection of messages and newly received content.
- Downloading image and PDF attachments.
- Storing evidence metadata.
- Generating SHA-256 hashes and verifying file integrity.

### Member 2 â€“ OCR and Question Similarity Detection

- Extracting text from images and PDFs.
- Processing scanned documents using OCR.
- Extracting examination questions.
- Comparing extracted content against registered reference questions.
- Generating similarity results and potential alerts for manual review.

### Member 3 â€“ Machine Learning and Historical Analysis

- Cleaning and validating examination datasets.
- Calculating centre-wise performance metrics.
- Detecting unusual patterns using Isolation Forest.
- Comparing current and historical examination results.
- Identifying repeated unusual patterns.

### Member 4 â€“ Admin Dashboard

- Developing the React-based administrative dashboard.
- Displaying examinations and uploaded papers.
- Managing evidence reviews.
- Displaying potential leak alerts.
- Supporting investigation notes and audit history.
- Presenting centre-wise anomaly and historical analysis.

### Backend Integration

- Providing Flask API endpoints.
- Managing application records through SQLAlchemy.
- Supporting authentication and investigation workflows.
- Connecting the dashboard with examination, evidence, alert, and analytics data.

## 7. How to Run the Project

### Prerequisites

- Python
- Node.js and npm
- Tesseract OCR
- Git

### Step 1: Open the project

Open PowerShell in the project root directory:

```powershell
cd C:\Users\Admin\Desktop\paper-leak
```

### Step 2: Activate the Python environment

```powershell
.\.venv\Scripts\Activate.ps1
```

If setting up a new environment, create it using:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

### Step 3: Configure Tesseract OCR

Install Tesseract OCR and ensure that its executable path is correctly configured.

The development environment used:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

Update the configuration if Tesseract is installed in a different location.

### Step 4: Run the Flask backend

From the project root, open the first terminal:

```powershell
python -m backend.app
```

The backend runs at:

```text
http://127.0.0.1:5000
```

Health endpoint:

```text
http://127.0.0.1:5000/api/health
```

### Step 5: Run the React dashboard

Open a second terminal:

```powershell
cd C:\Users\Admin\Desktop\paper-leak\Member4
npm install
npm run dev
```

Open the local URL displayed by Vite, usually:

```text
http://localhost:5173
```

Keep the backend and frontend terminals running while using the dashboard.

### Step 6: Run Telegram monitoring

Configure the required Telegram API credentials in the local `member1/.env` file and configure the channel names in `member1/channels.txt`.

From the project root:

```powershell
python -m member1.src.telegram_monitor
```

Press `Ctrl + C` to stop monitoring.

### Step 7: Process collected evidence

From the project root:

```powershell
python -m backend.process_evidence
```

This processes collected evidence through the configured evidence-processing workflow, including integrity checks and text extraction where supported.

### Step 8: Run the centre analysis module

If the centre-analysis datasets and module dependencies are configured, run:

```powershell
python member3\src\run_all.py
```

The module generates centre-analysis outputs used by the backend and dashboard.

### Step 9: Verify evidence integrity

```powershell
python -m member1.src.verify_evidence
```

Refer to `member1/README.md` for module-specific configuration and setup details.

## 8. Backend API Endpoints

The Flask backend provides the following application endpoints:

| Endpoint | Purpose |
|---|---|
| `/api/health` | Backend health check |
| `/api/auth/login` | User login |
| `/api/auth/logout` | User logout |
| `/api/auth/me` | Current authenticated user |
| `/api/examinations` | Examination management |
| `/api/examinations/<id>/papers` | Examination paper records |
| `/api/examinations/<id>/questions` | Reference questions |
| `/api/examinations/<id>/detect` | Run examination detection |
| `/api/evidence` | Evidence records |
| `/api/evidence/review-queue` | Pending evidence reviews |
| `/api/evidence/<id>/review` | Submit an evidence review |
| `/api/evidence/<id>/examination` | Associate evidence with an examination |
| `/api/alerts` | Alert records |
| `/api/alerts/<id>/investigation` | Alert investigation details |
| `/api/investigations` | Investigation records |
| `/api/investigations/<id>` | Individual investigation |
| `/api/investigations/<id>/notes` | Investigation notes |
| `/api/centers` | Centre-wise and historical analysis |

`<id>` represents the relevant database record identifier.

Authenticated endpoints require a valid login session.

## 9. Detection and Analysis

### Question similarity detection

The question-matching workflow uses text processing and similarity techniques, including:

- TF-IDF vectorisation.
- Character-based text features.
- Cosine similarity.
- RapidFuzz matching.
- Text chunking for document comparison.

The configured detection thresholds are:

| Risk level | Similarity |
|---|---:|
| Alert threshold | 70% |
| High-risk threshold | 85% |

The current text-processing configuration uses a chunk size of 900 characters and an overlap of 180 characters.

These thresholds are configurable detection settings, not scientifically validated proof of a leak.

### Evidence classification

Evidence is classified into categories such as:

- `potential_exam_material`
- `exam_related_information`
- `unrelated_academic`
- `unrelated_content`
- `test_evidence`
- `uncertain`

Uncertain and potentially relevant records should be reviewed by authorised personnel.

### Centre analysis

The centre-analysis module evaluates examination performance and historical comparisons. Its anomaly scores and historical differences are indicators that may warrant further examination.

They should not be treated as proof of malpractice.

## 10. Testing and Verification

The integrated development environment was tested through backend, frontend, and dashboard checks.

### Backend verification

- Flask application health endpoint returned HTTP 200.
- Login and authenticated-user checks were successful.
- Examination and reference-question endpoints returned valid responses.
- Evidence and evidence-review endpoints returned valid responses.
- Alert and investigation endpoints returned valid responses.
- Centre-analysis endpoint returned valid data.

### Frontend verification

- React production build completed successfully.
- Dashboard loaded and displayed its backend connection status.
- Examination Management displayed registered examinations and reference questions.
- Evidence Management displayed evidence records and review information.
- Leak Alerts displayed alert information.
- Investigations displayed status, notes, and history.
- Centre Analysis and Historical Data displayed analysis results.

### Controlled test results

- A controlled synthetic question-matching test generated a high-similarity result of 95.86%.
- The resulting synthetic alert was `PLS-E19-Q1`.
- The associated test investigation was `PLS-INV-1`.
- Five sample examination centres were available for centre analysis.
- A sample historical comparison showed centre C004 increasing from 76.00 to 96.67, a difference of 20.67 marks.

**The synthetic test is not a real examination leak.** The result demonstrates a controlled detection workflow, not an actual incident.

OCR output also requires human verification, particularly for scanned documents containing mathematical notation, symbols, and complex formatting.

## 11. Limitations

- Telegram monitoring and evidence processing are separate workflow steps rather than a fully automated continuous pipeline.
- OCR accuracy depends on scan quality, document formatting, and language.
- Similarity scores depend on the quality of extracted text and reference questions.
- Centre anomaly detection depends on the availability and quality of examination datasets.
- Sample and synthetic test records must not be interpreted as actual leak incidents.
- Some runtime data, including uploaded examination papers and the local database, is stored locally and is not included in the Git repository.
- The project has been verified in a local development environment; production deployment and production-scale security have not been established.

## 12. Security and Responsible Use

- Never commit Telegram API credentials or `.env` files.
- Keep Telegram session files, databases, and collected evidence private.
- Restrict access to official examination papers and sensitive evidence.
- Use SHA-256 hashes to verify stored evidence integrity.
- Protect administrator credentials.
- Review evidence and similarity matches before taking action.
- Treat automated alerts and anomaly scores as investigative leads, not final conclusions.

## 13. Future Enhancements

- Automated continuous Telegram-to-OCR processing.
- More robust OCR for mathematical notation and scanned documents.
- Expanded datasets for anomaly-model validation.
- Enhanced role-based access control.
- Secure production deployment.
- Improved investigation reporting and evidence exports.

---

**Paper-Leak Sentinel**

*Supporting examination integrity through intelligent monitoring, evidence analysis, and anomaly detection.*
