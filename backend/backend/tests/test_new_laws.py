import unittest

from services import corpus_service as corpus, rag_service as rag
from services.nlp_service import _extract_heuristic


class NewLawTests(unittest.TestCase):
    def test_new_acts_are_listed(self):
        self.assertTrue({'BNS', 'BNSS', 'BSA'} <= {spec.act for spec in corpus.ACTS})

    def test_questions_are_routed_to_the_new_acts(self):
        self.assertEqual(rag.query_filters('What is section 103 BNS?', None), ('BNS', ['103'], False))
        self.assertEqual(rag.query_filters('Section 63 of the Bharatiya Sakshya Adhiniyam', None), ('BSA', ['63'], False))
        self.assertEqual(rag.query_filters('Section 103 BNS', 'IPC')[2], True)

    def test_document_citations_name_the_new_acts(self):
        found = _extract_heuristic('The accused is charged under Section 103 of the Bharatiya Nyaya Sanhita. '
                                   'Bail is sought under Section 480 BNSS.', [])['cited_provisions']
        self.assertEqual({(p['act'], p['section']) for p in found}, {('BNS', '103'), ('BNSS', '480')})

    def test_section_headings_with_double_dash_are_parsed(self):
        import tempfile
        from pathlib import Path
        import fitz
        spec = corpus.ActSpec('TEST', 'Test Act, 2023', 'x', False, 2, 10)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'a.pdf'
            pdf = fitz.open()
            page = pdf.new_page()
            page.insert_text((50, 60), '1. Short title.--(1) This Act may be called the Test Act.')
            page.insert_text((50, 90), '2. Definitions.--In this Act, words have their usual meaning.')
            pdf.save(path)
            pdf.close()
            self.assertEqual([s['section'] for s in corpus.parse_pdf(path, spec)], ['1', '2'])


if __name__ == '__main__':
    unittest.main()
