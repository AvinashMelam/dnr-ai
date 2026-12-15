# PlaceNova AI

[Live application](https://dnr-ai.onrender.com/) · [Tests](students/tests.py) · [Release notes](docs/PROJECT_STATUS.md)

A student can compare a PDF résumé with a job description, review missing skills and practise interview questions based on their latest report. The scores are AI estimates. They do not predict a hiring decision.

## Try it

1. Create an account and open **My profile**. Add a personal Gemini API key. Requests use your Google quota and may incur charges.
2. Upload a sample text PDF with fictional details. The upload accepts up to 5 MB, 15 pages and 50,000 extracted characters. Add a job description for a role-specific comparison.
3. Choose **Analyze** in **My resumes**. Review the report and use the browser print dialog to save a PDF.
4. Ask the assistant “Which two missing skills should I practise first? Give me one exercise for each.”

## How a report is built

| Step | Implementation |
| --- | --- |
| Upload | [PDF extraction](students/utils.py) checks the file and reads selectable text with PyMuPDF. Scanned images need OCR before upload. |
| Authorization | [Django views](myproj/views.py) look up a résumé by its ID and the signed-in owner before analysis or download. |
| Analysis | [Gemini client](ai_engine/gemini.py) submits résumé text and the job description using the student's encrypted key. [Report parsing](ai_engine/parser.py) checks score ranges and list fields. |
| Persistence | A student can have multiple résumés. Each résumé has at most one [analysis](ai_engine/models.py). The report and completion status are saved in a database transaction. |
| Coaching | [Chat view](ai_chat/views.py) selects fields from the student's latest report through Django ORM. The question, career goal and up to four earlier exchanges provide context. The model has no SQL execution role in this flow. |

## Run the tests locally

Use Python 3.11 and a POSIX shell. No production database or Gemini key is required for the isolated test suite.

```sh
git clone https://github.com/AvinashMelam/dnr-ai.git
cd dnr-ai
python3 -m venv env
. env/bin/activate
python -m pip install -r requirements.txt
python manage.py test --settings=myproj.test_settings
```

The tests use in-memory SQLite, synthetic PDFs, in-memory file storage and mocked Gemini responses. They cover registration, key management, cross-account access, CSRF checks, malformed uploads and report handling. Live Gemini output and production PostgreSQL require separate checks.

## Run a disposable development instance

Use a fresh clone with no existing db.sqlite3 file. Set a private development secret and keep it stable between runs because it protects stored keys. The following example uses a separate local SQLite file.

```sh
export SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
export DATABASE_URL="sqlite:///$PWD/db.sqlite3"
export DEBUG=True
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/. This example generates a fresh secret each time the setup block runs. Reuse the original secret for an existing database. Keep local databases, uploads and secrets out of version control.

## Deployment and limitations

Django templates and vanilla JavaScript serve the student workspace. Gunicorn runs on Render, WhiteNoise serves static assets, and Neon PostgreSQL holds application records. The original PDF is stored separately under MEDIA_ROOT. A persistent private storage volume is needed to retain PDFs across redeployments.

AI calls run within web requests. Background jobs, retries with usage limits and persistent private file storage are priorities for larger cohorts. The interface was adapted from a Lovable export and development included AI coding assistance.
