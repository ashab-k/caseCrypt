import asyncio
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from config import Settings
from routers import auth, upload


class SecretTests(unittest.TestCase):
    def test_public_defaults_are_replaced_and_stable(self):
        with tempfile.TemporaryDirectory() as folder:
            kwargs = dict(_env_file=None, sqlite_path=Path(folder) / 'a.db',
                          jwt_secret='changeme-anything', openai_api_key='sk-your-openai-api-key')
            first, second = Settings(**kwargs), Settings(**kwargs)
            self.assertEqual(first.openai_api_key, '')
            self.assertEqual(len(first.jwt_secret), 64)
            self.assertEqual(first.jwt_secret, second.jwt_secret)

    def test_your_own_secret_is_kept(self):
        self.assertEqual(Settings(_env_file=None, jwt_secret='my-own-long-secret').jwt_secret, 'my-own-long-secret')


class LoginLimitTests(unittest.TestCase):
    def test_sixth_wrong_password_is_blocked(self):
        auth._failures.clear()
        db = SimpleNamespace(execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)))
        payload = SimpleNamespace(email='a@example.com', password='wrong')
        request = SimpleNamespace(client=SimpleNamespace(host='1.2.3.4'))
        codes = []
        for _ in range(6):
            try:
                asyncio.run(auth.login(payload, request, db))
            except HTTPException as exc:
                codes.append(exc.status_code)
        auth._failures.clear()
        self.assertEqual(codes, [401] * 5 + [429])


class UploadLimitTests(unittest.TestCase):
    def _upload(self, folder, files):
        case = SimpleNamespace(document_count=0)
        with patch.object(upload, '_get_owned_case', AsyncMock(return_value=case)), \
                patch.object(upload.settings, 'upload_dir', Path(folder)):
            asyncio.run(upload.upload_documents('c1', SimpleNamespace(client=None), files,
                                                SimpleNamespace(id='u1', email='a@b.c'),
                                                SimpleNamespace(add=lambda _: None)))

    def _file(self, name, data):
        stream = io.BytesIO(data)

        async def read(size):
            return stream.read(size)
        return SimpleNamespace(filename=name, read=read)

    def test_bad_type_or_oversize_leaves_no_files(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(upload, 'MAX_UPLOAD_BYTES', 10):
            for files, code in (([self._file('a.pdf', b'ok'), self._file('b.exe', b'x')], 400),
                                ([self._file('a.pdf', b'ok'), self._file('b.pdf', b'x' * 11)], 413)):
                with self.assertRaises(HTTPException) as caught:
                    self._upload(folder, files)
                self.assertEqual(caught.exception.status_code, code)
                self.assertEqual(list(Path(folder).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
