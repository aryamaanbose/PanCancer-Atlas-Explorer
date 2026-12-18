import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from synthetic import create

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cohort import execute, load_samples
from lightweight import points
from web_bundle import pack, unpack


class WebTest(unittest.TestCase):
    def test_web(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ):
            src = Path(tmp) / "source"
            create(src)
            archive = Path(tmp) / "test.zip"
            digest = pack(src, archive)
            data = Path(tmp) / "isolated"
            with archive.open("rb") as f:
                with self.assertRaises(ValueError):
                    unpack(f, "0"*64, data)
            with archive.open("rb") as f:
                unpack(f, digest, data)
            self.assertEqual(len(list(data.rglob("*.*"))), 3)
            os.environ.update(ATLAS_WEB_DATA=str(data), ATLAS_METADATA_ONLY="1")
            os.environ.pop("ATLAS_SOURCE", None)
            cache = data / "atlas_cache"
            evidence = load_samples(data / "sample_metadata_final.tsv")
            where = ' WHERE "Cancer" = ?'
            args = ("Group A",)
            exact = execute(cache, evidence, "SELECT row_id FROM cells" + where +
                            " ORDER BY hash(row_id,42),row_id LIMIT 3", args)
            sampled = points(cache, evidence, ["Cancer"], where, args, 12, 3, 42)
            self.assertEqual(list(sampled.row_id), list(exact.row_id))
            self.assertEqual(len(points(cache, evidence, [], where, args, 12, 50, 42)), 12)
            app = AppTest.from_file(str(ROOT / "online.py"), default_timeout=60).run()
            self.assertFalse(app.exception or app.error)
            self.assertIn("22", [m.value for m in app.metric])
            for page in ["Study Explorer", "Atlas Analysis", "Downloads", "Tutorial"]:
                app.segmented_control[0].set_value(page).run()
                self.assertFalse(app.exception or app.error, str((app.exception, app.error)))
                if page == "Atlas Analysis":
                    self.assertNotIn("Gene expression", app.segmented_control[1].options)
                    self.assertTrue(any("all matching cells" in c.value for c in app.caption))
                if page == "Downloads":
                    self.assertNotIn("Build AnnData subset", [b.label for b in app.button])
