"""Publishing must retain the last verified export if the registry denies a refresh."""
from contextlib import redirect_stdout
import io
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.output = redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def test_scheduled_denial_is_an_error_and_never_restores_old_data(self):
        error = HTTPError(build.SOURCE, 403, "Forbidden", {}, None)
        with patch.object(sys, "argv", ["build.py", "--refresh-seed"]), \
                patch.object(build, "download", side_effect=error), \
                patch.object(build, "restore_seed") as fallback, \
                patch.object(build, "preserve_snapshot") as persist:
            with self.assertRaises(HTTPError):
                build.main()
            fallback.assert_not_called()
            persist.assert_not_called()

    def test_local_first_run_can_use_the_verified_seed_on_a_denial(self):
        error = HTTPError(build.SOURCE, 403, "Forbidden", {}, None)
        with patch.object(sys, "argv", ["build.py"]), \
                patch.object(build, "download", side_effect=error), \
                patch.object(build, "restore_seed") as fallback:
            build.main()
            fallback.assert_called_once_with()

    def test_refresh_rejects_a_source_older_than_the_stored_edition(self):
        stub = io.BytesIO()
        with ZipFile(stub, "w") as archive:
            archive.writestr("example", "data")
        with patch.object(sys, "argv", ["build.py", "--refresh-seed"]), \
                patch.object(build, "download", return_value=stub.getvalue()), \
                patch.object(build, "build", return_value={"sourceDate": "2026-01-05"}), \
                patch.object(build, "seed_manifest", return_value={"sourceDate": "2026-01-12"}), \
                patch.object(build, "preserve_snapshot") as persist:
            with self.assertRaisesRegex(ValueError, "predates"):
                build.main()
            persist.assert_not_called()

    def test_offline_release_uses_the_sample_capture_dates_and_all_shards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "web").mkdir()
            (root / "data").mkdir()
            (root / "data/seed").symlink_to(build.ROOT / "data/seed")
            with patch.object(build, "ROOT", root), patch.object(sys, "argv", ["build.py", "--seed"]), \
                    patch.object(build, "download") as fetch:
                build.main()
                fetch.assert_not_called()
            index = json.loads((root / "dist/index.json").read_text())
            self.assertEqual(index["snapshotKind"], "bundled")
            self.assertGreaterEqual(index["retrievedAt"][:10], index["sourceDate"])
            self.assertEqual(len(list((root / "dist/data").glob("*.json"))), build.BUCKETS)

    def test_unchanged_archive_persists_check_without_rewriting_capture(self):
        import shutil
        from hashlib import sha256
        stub=io.BytesIO()
        with ZipFile(stub,"w") as archive:
            archive.writestr("unused","stub")
        with TemporaryDirectory() as tmp:
            root=Path(tmp); (root/"web").mkdir(); (root/"data").mkdir()
            shutil.copytree(build.ROOT/"data/seed",root/"data/seed")
            target=root/"data/seed/manifest.json"
            manifest=json.loads(target.read_text())
            manifest["sourceSha256"]=sha256(stub.getvalue()).hexdigest()
            target.write_text(json.dumps(manifest))
            original=(root/"data/seed"/(manifest["sha256"]+".zip")).read_bytes()
            with ZipFile(io.BytesIO(original)) as archive:
                fresh=json.loads(archive.read("index.json"))
            stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
            fresh.update(retrievedAt=stamp, checkedAt=stamp)
            manifest.pop("sourceReceipt",None)  # exercise migration from the legacy manifest
            target.write_text(json.dumps(manifest))
            with patch.dict("os.environ", {"GITHUB_ACTIONS":"true"}), patch.object(build,"ROOT",root),patch.object(sys,"argv",["build.py","--refresh-seed"]),patch.object(build,"download",return_value=stub.getvalue()),patch.object(build,"build",return_value=fresh):
                build.main()
            self.assertEqual(json.loads(target.read_text())["checkedAt"],stamp)
            self.assertEqual((root/"data/seed"/(manifest["sha256"]+".zip")).read_bytes(),original)
            with patch.object(build,"ROOT",root):build.restore_seed()
            index=json.loads((root/"dist/index.json").read_text())
            self.assertEqual(index["checkedAt"],stamp)
            self.assertNotEqual(index["retrievedAt"],stamp)
            receipt=json.loads((root/"dist/source-receipt.json").read_text())
            self.assertEqual(receipt["method"],"github-actions-https")
            self.assertEqual(receipt["sourceSha256"],sha256(stub.getvalue()).hexdigest())
            self.assertEqual(receipt["sourceBytes"],len(stub.getvalue()))
            self.assertEqual(receipt["seedSha256"],sha256(original).hexdigest())

    def test_incomplete_official_export_cannot_become_the_new_snapshot(self):
        stub = io.BytesIO()
        with ZipFile(stub, "w") as archive:
            archive.writestr("wrong.csv", "nothing")
        with patch.object(sys, "argv", ["build.py", "--refresh-seed"]), \
                patch.object(build, "download", return_value=stub.getvalue()), \
                patch.object(build, "preserve_snapshot") as persist:
            with self.assertRaises(KeyError):
                build.main()
            persist.assert_not_called()

    def test_only_exact_committed_manifest_pins_the_public_receipt(self):
        import subprocess
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "data/seed/manifest.json"
            path.parent.mkdir(parents=True)
            manifest = {"sourceReceipt":{"schema":1}}
            path.write_text(json.dumps(manifest))
            with patch.object(build, "ROOT", root):
                self.assertNotIn("manifestCommit", build.public_receipt(manifest))
                git = ["git", "-C", temp, "-c", "user.name=Receipt test", "-c", "user.email=receipt@example.invalid"]
                subprocess.run(git + ["init", "-q"], check=True)
                subprocess.run(git + ["add", "data/seed/manifest.json"], check=True)
                subprocess.run(git + ["commit", "-qm", "Fixture manifest"], check=True)
                commit = subprocess.check_output(git + ["rev-parse", "HEAD"]).decode().strip()
                self.assertEqual(build.public_receipt(manifest)["manifestCommit"], commit)
                self.assertNotIn("manifestCommit", manifest["sourceReceipt"])
                path.write_text(json.dumps(manifest, indent=2))
                self.assertNotIn("manifestCommit", build.public_receipt(manifest))


if __name__ == "__main__":
    unittest.main()
