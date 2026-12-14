# PlaceNova AI student release

## Implemented

- Public student signup, profile creation, institution and course entry, password validation and sign-out.
- Lovable student workspace, upload history, analysis history and printable reports. Choose Save as PDF in the browser print dialog.
- Personal Gemini key setup, testing, replacement and removal. Blank submissions preserve a saved key.
- Private PDF download and resume analysis. Reports are available only to their owners. Existing database relationships are unchanged.
- AI career coaching with interview practice, study plans and resume feedback. The browser sends up to four previous turns along with the new question. The server includes selected fields from the student's latest report and their career goal. It does not execute AI-generated queries.
- Platform-wide dashboard for superusers. No public key directory.

## Verification

Run `python manage.py test --settings=myproj.test_settings` with the dependencies in requirements.txt. Tests use in-memory files and tables, synthetic students and mocked Gemini responses. Run `node --check static/js/dnr-ai.js` for the browser script.

Before inviting students, verify real Gemini access with a dedicated test account and a non-sensitive PDF. Check a second account, the mobile layout, printing, and the persistence of private uploads across restarts. Review previously configured API keys for possible exposure and arrange rotation with their owners.

## Operations

Use a private, stable SECRET_KEY and DATABASE_URL in production. The encrypted field depends on the historical secret. Back up the database and plan re-encryption before changing that secret. Legacy development defaults must never be relied on in production. Keep MEDIA_ROOT on a persistent private volume. If storage is ephemeral, the original PDF may be unavailable after restart even when the database still has a report. Run collectstatic during builds. GEMINI_MODEL overrides the model if the account requires another model.

## Pending work

- Confirm production secrets, private file retention, quotas and restoration procedures. Add centralized abuse controls before scaling public traffic.
- Validate actual Gemini output and student experience on desktop and mobile.
- Dedicated interview sessions and tracked learning plans are future work. Current practice and planning run inside the career assistant.
- Institutional memberships, college administrators, placement officers and tenant analytics require separate architecture and migration approval. Self-entered college names never grant access.
- Internship features and commercial billing remain deferred.
