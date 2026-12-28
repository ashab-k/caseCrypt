import tempfile
import unittest
from pathlib import Path

from services.nlp_service import _passages, extract_structured
from services.ocr_service import extract_text, pages_to_raw_text

DEMO = Path(__file__).resolve().parents[2] / "docs" / "demo"


class AbbreviationTests(unittest.TestCase):
    def test_amounts_and_references_stay_in_one_sentence(self):
        for text in ("He paid Rs. 500 to the clerk.", "The claim is for Rs.20,000 in total.",
                     "See Case No. 45 of 2023.", "Relief under Sec. 12 is sought."):
            with self.subTest(text=text):
                self.assertEqual(len(list(_passages(text))), 1)


class PartyTests(unittest.TestCase):
    def test_court_title_page(self):
        text = "IN THE SUPREME COURT\nBILKIS YAKUB RASOOL\n\n...PETITIONER\n\nVERSUS\nUNION OF INDIA & OTHERS\n\n…RESPONDENTS\n"
        parties = extract_structured(text, [])["parties"]
        self.assertEqual(parties["petitioner"], ["BILKIS YAKUB RASOOL"])
        self.assertEqual(parties["respondent"], ["UNION OF INDIA & OTHERS"])

    def test_wrapped_prose_is_not_a_party(self):
        text = "the\nrespondent-\nconvicts in prison hence\nApplicant: Date and Time for opening of bids\n"
        parties = extract_structured(text, [])["parties"]
        self.assertEqual(parties["petitioner"] + parties["respondent"], [])


class FormatTests(unittest.TestCase):
    def test_pdf_and_docx_give_the_same_facts(self):
        for name in ("01_mock_complaint", "02_mock_hearing_order"):
            with self.subTest(name=name):
                results = [extract_structured(pages_to_raw_text(extract_text(DEMO / f"{name}.{ext}", ext)), [])
                           for ext in ("pdf", "docx")]
                for key in ("parties", "claims", "cited_provisions"):
                    self.assertEqual(results[0][key], results[1][key], key)

    def test_renamed_old_word_file_gives_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "old.docx"
            path.write_bytes(b"\xd0\xcf\x11\xe0 old word")
            with self.assertRaisesRegex(ValueError, "old .doc"):
                extract_text(path, "docx")


if __name__ == "__main__":
    unittest.main()
