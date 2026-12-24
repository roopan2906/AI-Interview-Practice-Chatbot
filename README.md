# InterviewIQ

**AI Interview Practice Chatbot – Intelligent Interview Preparation & Career Mentorship Platform**

InterviewIQ is a local, single-user Streamlit application for practicing interviews with Google Gemini. It combines persistent mock interview conversations, structured feedback, resume and job-description context, a study roadmap, practice questions, and real-data analytics. It is a functional foundation, **not a finished multi-user production service**; see limitations below.

## Abstract, problem and objectives

Candidates often lack affordable, repeatable, role-specific interview practice and actionable feedback. InterviewIQ aims to provide a private local workspace for iterative practice, evidence-aware feedback, and preparation planning. AI responses can be wrong; they are coaching suggestions, not hiring decisions.

## Features and usage

1. **Settings**: create/edit the candidate profile. The profile is used in mock interview and roadmap prompts.
2. **AI Mock Interview**: select role, category, difficulty, question count, language, duration goal and interviewer style. Generate a question, answer it, and request validated seven-dimension feedback. After each answer, generate the next question. Two consecutive strong or weak scores suggest a one-level difficulty adjustment; you can override it. A session can be ended early. Resume and job text are included if saved. Duration is a goal, not a timer.
3. **Voice Interview**: same session workflow; generate question audio with gTTS and optionally record/transcribe with Google Speech Recognition. Review/edit the transcript before evaluation. Text remains available. These services require network access; audio is not saved to the database.
4. **Resume Analyzer**: upload PDF/DOCX/TXT or paste text, review/edit extraction, request AI analysis, then explicitly save. Scanned PDFs without text are not supported. AI output must be checked for accuracy.
5. **Job Description Analyzer**: same upload/review/analyze/save flow; Gemini extracts job requirements. Save to use it as interview context.
6. **Technical Practice / HR & Behavioral Practice**: select curated prompts, bookmark, submit an answer and get AI feedback. Behavioral evaluations request STAR feedback without invented achievements.
7. **Aptitude Practice**: answer a small curated set and get the answer and explanation. Attempts are persisted.
8. **Coding Interview**: write a solution in a selected language and request AI review. **Code is never executed**; the review is not a test result.
9. **Skill Gap Analyzer**: compare profile/resume text against job text using exact matching against a small built-in skills vocabulary. Missing matches are called “not demonstrated,” not absent skills. The percentage is not a hiring probability.
10. **Learning Roadmap**: generate a plan with Gemini and check off persisted tasks. Multiple plans are retained.
11. **Question Bank**: search/filter the small curated bank, bookmark or remove bookmarks.
12. **Interview History**: review saved questions, answers and feedback; download JSON/PDF; delete sessions.
13. **Performance Analytics / Home Dashboard**: interview counts, evaluated answers, average score, actual score trend and aptitude attempt totals. Empty state appears until practice data exists.

## Installation

Requires Python 3.11+, internet access for AI/voice features and a Gemini API key. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
# Edit .env and set GEMINI_API_KEY. Optionally set GEMINI_MODEL.
streamlit run app.py
```

Open the URL printed by Streamlit. Never commit `.env`. Without a key, the UI, local question bank, aptitude, document extraction, history, and skill matching work; Gemini features display an actionable error. API access, model availability, billing and quotas depend on your Google account. The default model is `gemini-2.5-flash`; change `GEMINI_MODEL` if needed. `.env.example` includes proposed feature flags and directory options; the current application does **not** implement those flags or write uploads/reports to those directories. `MAX_UPLOAD_SIZE_MB` and `DATABASE_URL` are used. Streamlit's own upload limit may also apply.

## Architecture

```mermaid
flowchart LR
    U[Candidate] --> UI[Streamlit UI]
    UI --> AI[Gemini boundary and validated schemas]
    AI --> G[Google Gemini API]
    UI --> DOC[PDF / DOCX parsing and exact skill matching]
    UI --> VOICE[gTTS and SpeechRecognition]
    UI --> DB[(SQLite via SQLAlchemy)]
    UI --> REPORT[JSON and PDF reports]
```

The centralized Gemini service implements interviewer, evaluator and roadmap roles through separate prompts and shared Pydantic response models. Resume and career analysis use focused prompts through the same boundary. API errors and malformed structured outputs are surfaced; no synthetic fallback scores are generated. Two previous scores guide difficulty and the prompt includes previous questions and the most recent answer rather than full transcripts.

```mermaid
flowchart TD
    A[Set profile and optional documents] --> B[Configure interview]
    B --> C[Generate question]
    C --> D[Type or record and edit answer]
    D --> E[Validate AI evaluation]
    E --> F[Persist answer and score]
    F -->|More questions| G[Adjust difficulty and generate next]
    G --> D
    F -->|Complete| H[History, analytics and report]
```

## Database and storage

`Base.metadata.create_all` initializes missing tables at startup; it is **not a migration system**. For schema changes, back up the database and use a migration tool or recreate it. Default SQLite file: `data/interviewiq.db`. Tables:

| Table | Purpose |
|---|---|
| `candidate_profiles` | Single local candidate profile JSON |
| `interview_sessions` | Session configuration, status, creation time |
| `interview_turns` | Foreign key to session; question, answer, structured feedback and score |
| `documents` | Explicitly saved reviewed text and optional analysis |
| `learning_roadmaps`, `roadmap_tasks` | Plans and checked-off tasks |
| `bookmarks` | Saved curated questions |
| `aptitude_attempts` | Actual topic and correctness records |

The database uses foreign keys for dependent records and deletes interview turns and roadmap tasks with their parents. It intentionally does not claim to implement the larger proposed 20-table schema. Profile, documents and answers are stored as local plaintext. Settings provides whole-database content deletion; interview history supports deleting an individual interview.

## Security and privacy

This app is **single-user local software, not a hosted multi-tenant service**. There is no authentication or user isolation; anyone who can access the server or database can read all local data. Do not expose it publicly or use real sensitive data without adding authentication, authorization, encryption, retention policies and deployment controls. The Gemini API receives candidate profile, document and answer content when relevant AI features are used; Google services process voice data when invoked. Review their policies and obtain consent before use. Raw audio and uploaded file bytes are not persistently stored; reviewed document text is stored only after Save. PDF/DOCX parsing is performed locally, validates extension and size, and does not use uploaded filenames as filesystem paths. Be cautious with untrusted documents and model-generated content. The app does not execute candidate code.

## Testing

```bash
python -m pytest -q
```

Tests use synthetic data, an in-memory database and mocked Gemini responses; they cover scoring, validation, file parsing, basic database relationships, report output, matching and AI error handling. For a real integration check, supply your own Gemini key, start an interview and exercise voice with working microphone/network access. Tests do not validate Gemini quality or provider availability.

## Project layout

```
app.py                    Streamlit interface and orchestration
interviewiq/ai.py         Gemini service and validated schemas
interviewiq/db.py         SQLAlchemy models and initialization
interviewiq/services.py   Document parsing, matching and reports
interviewiq/content.py    Curated starter questions
 tests/                   Automated tests
.env.example              Configuration template
```

## Known limitations and future work

- This is an initial functional implementation, not the complete requested platform or production-ready multi-user architecture. It does not implement authentication, isolation, encryption, migrations, or background reminders.
- The question bank and aptitude set are intentionally small; timed aptitude tests, broad role/topic coverage, generated question deduplication beyond exact interview matches, and previous-year verified sourcing are not implemented.
- Company-specific research, resource centre, dedicated answer improvement lab, comprehensive structured resume/job extraction, semantic matching, skill proficiency classification, configurable score weights in the UI, readiness score, topic analytics and session comparison are not implemented.
- Coding has one example problem, no persistent coding submissions and no secure code execution. Practice feedback outside mock interviews is not saved to analytics. Roadmap scheduling quality depends on Gemini.
- Language selection is passed to Gemini, but interface labels are English. Hinglish voice recognition uses Hindi; voice quality and availability vary. PDF output uses a standard Latin font, so complex scripts may not render correctly. AI and speech integrations require external connectivity; no live API key was available for verification.
- Duration is not enforced, the resume parser does not perform OCR, extraction is truncated at 50,000 characters, and PDF layout is basic. Generated content can be inaccurate and must be reviewed.
- No screenshots are bundled. Future work should add real screenshots, accessibility review, broader automated UI/integration tests, reliable structured document extraction, versioned migrations, secure deployment and a fully isolated execution service if code execution is ever added.
