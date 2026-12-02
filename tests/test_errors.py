import pymupdf
import pytest

from rca import EncryptedPDFError, UnreadableFileError, UnsupportedFileTypeError
from rca.pdf_ingest import extract_pages


def test_non_pdf_extension_rejected(tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("hello", encoding="utf-8")
    with pytest.raises(UnsupportedFileTypeError) as excinfo:
        extract_pages(txt)
    assert "PDF" in excinfo.value.user_message("en")


def test_damaged_file_rejected(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a pdf at all")
    with pytest.raises(UnreadableFileError) as excinfo:
        extract_pages(broken)
    assert "نعتذر" in excinfo.value.user_message("ar")
    assert "حلول مقترحة" in excinfo.value.user_message("ar")


def test_encrypted_pdf_rejected(tmp_path):
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 100), "secret text")
    locked = tmp_path / "locked.pdf"
    doc.save(
        locked,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner",
        user_pw="user",
    )
    doc.close()
    with pytest.raises(EncryptedPDFError) as excinfo:
        extract_pages(locked)
    message = excinfo.value.user_message("ar")
    assert "محمي بكلمة مرور" in message
    assert "حلول مقترحة" in message


def test_metadata_and_pages_returned(tmp_path):
    doc = pymupdf.open()
    doc.new_page().insert_textbox(
        pymupdf.Rect(72, 72, 520, 700),
        "First paragraph of the page.\n\nSecond paragraph of the page.",
        fontsize=11,
    )
    doc.set_metadata({"title": "Meta Title", "author": "A. Writer",
                      "creationDate": "D:20210101000000"})
    pdf = tmp_path / "meta.pdf"
    doc.save(pdf)
    doc.close()

    pages, metadata = extract_pages(pdf)
    assert len(pages) == 1
    assert pages[0].paragraphs == [
        "First paragraph of the page.",
        "Second paragraph of the page.",
    ]
    assert metadata["title"] == "Meta Title"
