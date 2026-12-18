import unittest
from unittest.mock import patch

import pymupdf

from app.services.pdf_reader import extract_pdf_pages
from app.services.text_reader import extract_text


class PdfReaderTests(unittest.TestCase):
    def test_extracts_multiple_pages_with_one_based_numbers(self) -> None:
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), "First page")
            document.new_page().insert_text((72, 72), "Second page")
            pdf_bytes = document.tobytes()

        self.assertEqual(
            extract_pdf_pages(pdf_bytes),
            [
                {"page": 1, "text": "First page\n"},
                {"page": 2, "text": "Second page\n"},
            ],
        )

    def test_rejects_invalid_and_corrupted_pdfs(self) -> None:
        for pdf_bytes in (b"", b"not a PDF", b"%PDF-1.7\ntruncated"):
            with self.subTest(pdf_bytes=pdf_bytes):
                with self.assertRaisesRegex(ValueError, "Invalid or corrupted PDF"):
                    extract_pdf_pages(pdf_bytes)

    def test_rejects_password_protected_pdf(self) -> None:
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), "Protected page")
            pdf_bytes = document.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw="owner-password",
                user_pw="user-password",
            )

        with self.assertRaisesRegex(ValueError, "encrypted PDF"):
            extract_pdf_pages(pdf_bytes)

    def test_accepts_pdf_with_200_pages(self) -> None:
        with pymupdf.open() as document:
            for _ in range(200):
                document.new_page()
            pdf_bytes = document.tobytes()

        pages = extract_pdf_pages(pdf_bytes)
        self.assertEqual(len(pages), 200)
        self.assertEqual(pages[-1]["page"], 200)

    def test_rejects_201_pages_before_extracting_text(self) -> None:
        with pymupdf.open() as document:
            for _ in range(201):
                document.new_page()
            pdf_bytes = document.tobytes()

        with patch.object(pymupdf.Page, "get_text") as get_text:
            with self.assertRaisesRegex(ValueError, "200-page limit"):
                extract_pdf_pages(pdf_bytes)
            get_text.assert_not_called()


class TextReaderTests(unittest.TestCase):
    def test_decodes_utf8(self) -> None:
        text = "Knowledge: café 世界\n"
        self.assertEqual(extract_text(text.encode("utf-8")), text)

    def test_rejects_invalid_utf8(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid UTF-8") as raised:
            extract_text(b"\xff")
        self.assertIsInstance(raised.exception.__cause__, UnicodeDecodeError)


if __name__ == "__main__":
    unittest.main()
