import fitz


def extract_resume_text(upload):
    if (
        not upload
        or upload.size > 5 * 1024 * 1024
        or not upload.name.lower().endswith(".pdf")
    ):
        raise ValueError
    raw = upload.read()
    upload.seek(0)
    if not raw.startswith(b"%PDF-"):
        raise ValueError
    with fitz.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not 1 <= len(doc) <= 15:
            raise ValueError
        text = "\n".join(page.get_text() for page in doc).strip()
        if not text or len(text) > 50000 or "\x00" in text:
            raise ValueError
        return text
