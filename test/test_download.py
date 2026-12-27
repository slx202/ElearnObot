import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from utils.moodleUtils import File


class DownloadTest(TestCase):
    def test_repeated_downloads_preserve_previous_copies(self):
        for filename, numbered in (("README", "README({})"), ("notes.pdf", "notes({}).pdf")):
            with self.subTest(filename=filename), TemporaryDirectory() as tmp:
                dest = Path(tmp)
                (dest / filename).write_bytes(b"original")
                (dest / numbered.format(1)).write_bytes(b"first copy")
                item = File(mdl_token="", name=filename, path="/", size=3, timeModified=0,
                            mimeType="", author="", fileURL="https://example.org/file", License="", moduleID=1)

                # Fail promptly if the collision loop keeps trying the same path.
                checked = set()
                exists = os.path.exists

                def check(path):
                    self.assertNotIn(path, checked)
                    checked.add(path)
                    return exists(path)

                with patch("utils.moodleUtils.requests.get") as get, patch("os.path.exists", check):
                    get.return_value.__enter__.return_value.iter_content.return_value = [b"new"]
                    item.download(tmp)
                self.assertEqual((dest / filename).read_bytes(), b"original")
                self.assertEqual((dest / numbered.format(1)).read_bytes(), b"first copy")
                self.assertEqual((dest / numbered.format(2)).read_bytes(), b"new")
