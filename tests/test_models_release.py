"""scripts/models_release.py fetch, against a lock and files written here, with curl replaced: what it may replace.

    python3 -I -m unittest discover -s tests

A file here that differs from the pinned one is a build not yet published. Fetch once replaced three freshly built
golf tees with the published ones, without their new notches, and the next slice printed them (2026-12-28). So
fetch refuses while such a file is here, unless FORCE=1; a missing file it fetches, and a pinned one it leaves.
"""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "models_release.py"
PINNED = b"the published tee"


def load_module():
    spec = importlib.util.spec_from_file_location("models_release_under_test", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(SCRIPT.parent.parent / "site"))
    spec.loader.exec_module(mod)
    return mod


class Fetch(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()
        self.root = Path(tempfile.mkdtemp())
        (self.root / "site").mkdir()
        (self.root / "site" / "catalog.toml").write_text('[site]\nrepo = "example/workshop"\n', encoding="utf-8")
        self.tee = "models/golf/out/tee-54.stl"
        lock = {"release": "models-20261224-1", "commit": "abc1234",
                "files": {self.tee: {"asset": "tee-54.stl", "sha256": hashlib.sha256(PINNED).hexdigest(),
                                     "size": len(PINNED)}}}
        (self.root / "site" / "models.lock.json").write_text(json.dumps(lock), encoding="utf-8")
        self.mod.ROOT = self.root
        self.mod.LOCK = self.root / "site" / "models.lock.json"
        self.downloads = []

    def fake_curl(self, cmd, **_):
        """curl -o FILE URL: write the pinned bytes, as the release would."""
        out = Path(cmd[cmd.index("-o") + 1])
        out.write_bytes(PINNED)
        self.downloads.append(cmd[-1])

    def fetch(self, force=False):
        env = dict(os.environ, FORCE="1") if force else {k: v for k, v in os.environ.items() if k != "FORCE"}
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch.object(self.mod.subprocess, "run", side_effect=self.fake_curl):
            self.mod.cmd_fetch()

    def write_tee(self, data):
        f = self.root / self.tee
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        return f

    def test_missing_file_is_fetched(self):
        self.fetch()
        self.assertEqual((self.root / self.tee).read_bytes(), PINNED)
        self.assertEqual(self.downloads, ["https://github.com/example/workshop/releases/download/models-20261224-1/tee-54.stl"])

    def test_pinned_file_is_left(self):
        self.write_tee(PINNED)
        self.fetch()
        self.assertEqual(self.downloads, [])

    def test_unpublished_build_is_refused(self):
        f = self.write_tee(b"the tee with notches, just built")
        with self.assertRaises(SystemExit) as e:
            self.fetch()
        self.assertIn("a build not yet published", str(e.exception))
        self.assertIn(self.tee, str(e.exception))
        self.assertEqual(f.read_bytes(), b"the tee with notches, just built")  # untouched
        self.assertEqual(self.downloads, [])

    def test_force_replaces_the_build(self):
        self.write_tee(b"the tee with notches, just built")
        self.fetch(force=True)
        self.assertEqual((self.root / self.tee).read_bytes(), PINNED)


if __name__ == "__main__":
    unittest.main()
