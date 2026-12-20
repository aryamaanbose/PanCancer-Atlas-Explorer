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
            # Simulate an old import retained across a Streamlit redeploy.
            import web_bundle
            previous = web_bundle.fetch_github
            del web_bundle.fetch_github
            try:
                app = AppTest.from_file(str(ROOT / "online.py"), default_timeout=60).run()
            finally:
                web_bundle.fetch_github = previous
            self.assertFalse(app.exception or app.error)
            self.assertIn("22", [m.value for m in app.metric])
            for page in ["Study Explorer", "Atlas Analysis", "Downloads", "Tutorial"]:
                app.segmented_control[0].set_value(page).run()
                self.assertFalse(app.exception or app.error, str((app.exception, app.error)))
                if page == "Atlas Analysis":
                    self.assertNotIn("Gene expression", app.segmented_control[1].options)
                    self.assertTrue(any("all matching cells" in c.value for c in app.caption))
                if page == "Tutorial":
                    guide = " ".join(item.value for item in app.markdown)
                    self.assertIn("Rows / group", guide)
                    self.assertNotIn("nuclei", guide.lower())
                    self.assertNotIn("Open Gene expression", [b.label for b in app.button])
                    next(b for b in app.button if b.label == "Open Composition").click().run()
                    self.assertEqual(app.segmented_control[1].value, "Composition")
                if page == "Downloads":
                    self.assertNotIn("Build AnnData subset", [b.label for b in app.button])

    def test_private_release(self):
        import io
        from unittest.mock import MagicMock
        from web_bundle import fetch_github

        def response(body, status=200):
            result = io.BytesIO(body)
            result.status = status
            result.getheader = lambda *a: "https://release-assets.githubusercontent.com/file?sig=test"
            return result

        def connection(body, status=200):
            conn = MagicMock()
            conn.getresponse.return_value = response(body, status)
            return conn

        with patch("web_bundle.http.client.HTTPSConnection") as https, patch("web_bundle.unpack") as unpack:
            https.side_effect = [connection(b'{"private":false}')]
            with self.assertRaises(ValueError):
                fetch_github("owner/data", "v1", "fake", "hash")
            unpack.assert_not_called()
            for redirect in (False, True):
                api = connection(b"zip", 302 if redirect else 200)
                storage = connection(b"zip")
                https.side_effect = [
                    connection(b'{"private":true}'),
                    connection(b'{"assets":[{"name":"atlas-web.zip","state":"uploaded","id":42}]}'),
                    api, storage,
                ]
                with fetch_github("owner/data", "v1", "fake", "hash"):
                    self.assertEqual(api.request.call_args.kwargs["headers"]["Authorization"], "Bearer fake")
                    if redirect:
                        storage.request.assert_called_once_with("GET", "/file?sig=test")
                    else:
                        storage.request.assert_not_called()
            self.assertEqual(unpack.call_count, 2)

    def test_cloud_diagnostics(self):
        from unittest.mock import MagicMock
        import io
        with patch.dict(os.environ), patch("http.client.HTTPSConnection") as https:
            os.environ.pop("ATLAS_WEB_DATA", None)
            app = AppTest.from_file(str(ROOT / "online.py"), default_timeout=60)
            config = dict(github_repo="owner/repo", github_tag="atlas-v1",
                          github_token="secret-marker", sha256="a"*64)
            app.secrets["atlas"] = config

            def reply(body, code=200):
                conn = MagicMock()
                response = io.BytesIO(body)
                response.status = code
                conn.getresponse.return_value = response
                return conn

            for responses, expected in [
                ([reply(b"secret-marker", 401)], "Repository HTTP 401"),
                ([reply(b'{"private":true}'), reply(b"", 404)], "Release HTTP 404"),
                ([reply(b'{"private":true}'), reply(b'{"assets":[]}')], "Asset missing"),
            ]:
                https.side_effect = responses
                app.run()
                self.assertFalse(app.exception)
                self.assertIn(expected, app.error[0].value)
                self.assertNotIn("secret-marker", app.error[0].value)
