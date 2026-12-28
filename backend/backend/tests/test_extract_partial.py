import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from routers import extract


class OneBadFileTests(unittest.TestCase):
    def test_bad_file_is_reported_and_the_rest_continue(self):
        docs = [SimpleNamespace(filename=n, original_name=n, file_type='docx', extracted=False,
                                extraction=None, id=n, sha256='0') for n in ('one.docx', 'two.docx')]
        result = SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: docs))
        db = SimpleNamespace(execute=AsyncMock(return_value=result))
        seen = []

        def pipeline(path, file_type):
            seen.append(path.name)
            raise ValueError('unreadable')

        with tempfile.TemporaryDirectory() as folder:
            for doc in docs:
                (Path(folder) / doc.filename).write_bytes(b'x')
            with patch.object(extract.settings, 'upload_dir', Path(folder)), \
                    patch.object(extract, '_get_owned_case', AsyncMock(return_value=SimpleNamespace())), \
                    patch.object(extract, '_run_pipeline', pipeline):
                out = asyncio.run(extract.extract_case_documents(
                    'c1', SimpleNamespace(client=None, headers={}), False,
                    SimpleNamespace(id='u', email='a@b.c'), db))
        self.assertEqual(seen, ['one.docx', 'two.docx'])
        self.assertEqual(out.failed, ['one.docx: unreadable', 'two.docx: unreadable'])


if __name__ == '__main__':
    unittest.main()
