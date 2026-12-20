import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import anndata as ad
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from streamlit.testing.v1 import AppTest
from synthetic import create

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cohort import execute, load_samples
from exports import subset_bytes
from expression import read_genes
from release import ATLAS, TSV, pack, source_files, validate


class ReleaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "test with spaces"
        create(cls.root)
        cls.cache = cls.root / "atlas_cache"
        cls.files = source_files(cls.root)
        cls.env = patch.dict(
            os.environ,
            ATLAS_CACHE=str(cls.cache),
            ATLAS_SAMPLE_METADATA=str(cls.root / TSV),
            ATLAS_SOURCE=str(cls.root / ATLAS),
        )
        cls.env.start()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()
        cls.tmp.cleanup()

    def test_batch_python(self):
        """A fresh checkout must reuse the selected venv even with an empty job environment."""
        checkout = self.root / "new checkout"
        checkout.mkdir()
        for name in ("snellius_release.sh", "package.slurm", "prepare_data_zip.sh",
                     "release.py", "cohort.py"):
            shutil.copy2(ROOT / name, checkout)
        old = self.root / "working project"
        interpreter = old / ".venv/bin/python"
        interpreter.parent.mkdir(parents=True)
        # Keep the interpreter path intact, including spaces.
        interpreter.write_text('#!/usr/bin/env bash\nexec "' + sys.executable + '" "$@"\n')
        interpreter.chmod(0o700)
        stub = checkout / "sbatch"
        stub.write_text(
            "#!/usr/bin/env bash\nset -eu\n"
            '[[ "$1" == --parsable && "$2" == --partition=test ]]\n'
            'shift 2\nprintf "%s\\0" "$@" > submitted.args\necho 12345\n'
        )
        stub.chmod(0o700)
        result = subprocess.run(
            ["bash", str(checkout / "snellius_release.sh"), "--partition=test"],
            env={"PATH":str(checkout)+":/usr/bin:/bin", "ATLAS_PROJECT":str(old),
                 "ATLAS_DATA_DIR":str(self.root)},
            text=True, capture_output=True, check=True,
        )
        self.assertIn("Job 12345 submitted", result.stdout)
        self.assertIn("Atlas structure OK",result.stdout)
        args = (checkout / "submitted.args").read_bytes().decode().split("\0")[:-1]
        self.assertEqual(args[:3], ["package.slurm","--python",str(interpreter)])
        batch = subprocess.run(
            ["bash",str(checkout / args[0]), *args[1:]],
            cwd=self.root,
            env={"PATH":"/usr/bin:/bin", "SLURM_SUBMIT_DIR":str(checkout)},
            capture_output=True, text=True,
        )
        self.assertIn(str(interpreter), batch.stdout)
        # The real packer must start and reject this miniature atlas as a full release.
        self.assertEqual(batch.returncode, 1, batch.stderr)
        self.assertIn("Expected (6743204, 41843), got (22, 4)",batch.stderr)
        self.assertFalse((self.root / "PanCancer-Atlas-Data.zip").exists())

    def test_zip(self):
        dest = self.root / "test.zip"
        pack(self.files, dest, expected=(22, 4))
        self.assertEqual(
            hashlib.sha256(dest.read_bytes()).hexdigest(),
            Path(str(dest) + ".sha256").read_text().split()[0],
        )
        with zipfile.ZipFile(dest) as z:
            self.assertEqual(
                set(z.namelist()),
                set(self.files) | {"SHA256SUMS.txt", "DATA_README.md"},
            )
            self.assertEqual(
                json.loads(z.read("atlas_cache/manifest.json"))["source"], ATLAS
            )
            for line in z.read("SHA256SUMS.txt").decode().splitlines():
                digest, name = line.split("  ")
                self.assertEqual(digest, hashlib.sha256(z.read(name)).hexdigest())
            z.extractall(self.root / "extracted")
        validate(source_files(self.root / "extracted"), full=True)
        with self.assertRaises(ValueError):
            pack(self.files, dest)
        with self.assertRaises(ValueError):
            pack(self.files, self.root / "wrong-release.zip")

    def test_mismatch(self):
        key = "atlas_cache/cells.parquet"
        cells = pq.read_table(self.files[key])
        bad = cells.set_column(
            cells.schema.get_field_index("_index"),
            "_index",
            cells["_index"].take(list(reversed(range(len(cells))))),
        )
        pq.write_table(bad, self.root / "wrong.parquet")
        with self.assertRaisesRegex(ValueError, "differs from cache"):
            validate({**self.files, key: self.root / "wrong.parquet"}, full=True)

    def test_linkage(self):
        ev = load_samples(self.root / TSV)
        out = execute(
            self.cache, ev, "SELECT sample_link, count(*) AS n FROM cells GROUP BY 1"
        )
        self.assertEqual(
            dict(zip(out.sample_link, out.n)),
            {"Linked": 19, "No TSV match": 2, "No sample ID": 1},
        )
        pd.concat([ev, ev.assign(status="conflict")]).to_csv(
            self.root / "bad.tsv", sep="\t", index=False
        )
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            load_samples(self.root / "bad.tsv")

    def test_expression(self):
        full = ad.read_h5ad(self.root / ATLAS)
        rows = [14, 3, 17]
        genes = [2, 0]
        np.testing.assert_equal(
            read_genes(None, {}, genes, rows), full[rows, genes].X.toarray()
        )
        f = self.root / "export.h5ad"
        f.write_bytes(subset_bytes(self.root / ATLAS, rows, genes))
        export = ad.read_h5ad(f)
        np.testing.assert_equal(
            export.X.toarray(), full[sorted(rows), sorted(genes)].X.toarray()
        )
        self.assertEqual(
            export.obs_names.tolist(), full.obs_names[sorted(rows)].tolist()
        )

    def test_refined_labels(self):
        from portal import LABELS

        descriptions = ["Malignancy", "Compartment", "Lineage", "Major cell type", "Cell subtype", "Fine subtype"]
        for i, description in enumerate(descriptions):
            self.assertEqual(LABELS[f"refined_l{i}"], f"Refined L{i} · {description}")

    def test_interface(self):
        test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=45).run()

        def checked():
            self.assertFalse(
                test.exception or test.error, str((test.exception, test.error))
            )

        def nav(view, panel=0):
            test.segmented_control[panel].set_value(view).run()
            checked()

        def button(label):
            next(b for b in test.button if b.label == label).click().run()
            checked()

        def metric(label):
            return next(m.value for m in test.metric if m.label == label)

        checked()
        def group_options():
            return next(s for s in test.selectbox if s.label == "Group by").options

        core = group_options()
        self.assertIn("Refined L1 · Compartment", core)
        test.toggle(key="extended_metadata").set_value(True).run()
        self.assertTrue(set(core) < set(group_options()))
        nav("Metadata Explorer")
        self.assertIn("dict_site_status", [w.key for w in test.checkbox])
        test.toggle(key="extended_metadata").set_value(False).run()
        self.assertNotIn("dict_site_status", [w.key for w in test.checkbox])
        self.assertIn("dict_refined_l1", [w.key for w in test.checkbox])
        nav("Study Explorer")
        self.assertEqual(metric("Linked IDs"), "4 / 5")
        compare = next(s for s in test.selectbox if s.label == "Compare by")
        self.assertIn("Refined L1 · Compartment", compare.options)
        self.assertIn("Refined L3 · Major cell type", compare.options)
        for page in (
            "Clinical",
            "Methods",
            "Evidence",
            "Sample record",
            "Publications",
            "All fields",
            "Compare",
        ):
            nav(page, 1)
        test.text_input(key="study_search").set_value("V2").run()
        self.assertEqual(metric("Cells"), "12")
        button("Use these studies in Atlas Analysis")
        self.assertEqual(metric("Matching cells"), "12")
        button("Reset cohort")
        nav("Study Explorer")
        nav("Methods", 1)
        test.selectbox(key="detail_Methods").set_value("chemistry_version").run()
        next(e for e in test.multiselect if e.label.startswith("Limit")).set_value(
            ["V2"]
        ).run()
        button("Use these sample IDs in Atlas Analysis")
        self.assertEqual(metric("Matching cells"), "5")
        button("Reset cohort")
        test.multiselect(key="filter_fields").set_value(
            ["mined_chemistry_version"]
        ).run()
        test.multiselect(key="filter_mined_chemistry_version").set_value(["V1"]).run()
        self.assertEqual(metric("Matching cells"), "11")
        for mode in ["Composition", "Cross-tabs", "Gene expression"]:
            nav(mode, 1)
        next(e for e in test.multiselect if e.label == "Genes").set_value([0, 1]).run()
        button("Load expression")
        nav("Downloads")
        button("Build AnnData subset")
        nav("Tutorial")
        guide = " ".join(item.value for item in test.markdown)
        for key in ["site_quote", "clinical_quote", "technical_quote", "paper_doi"]:
            self.assertIn(key, guide)
        self.assertNotIn("nuclei", guide.lower())
        self.assertIn("Atlas Analysis → Gene expression", guide)
        for target in ("Composition", "Cross-tabs", "UMAP", "Gene expression"):
            button("Open " + target)
            self.assertEqual(test.segmented_control[1].value, target)
            self.assertEqual(metric("Matching cells"), "11")
            nav("Tutorial")
        button("Open Study Explorer")
        self.assertEqual(test.session_state["nav"], "Study Explorer")
        self.assertEqual(metric("Matching cells"), "11")
        nav("Metadata Explorer")
        button("Calculate atlas-wide field coverage")
        button("Reset cohort")
        nav("Study Explorer")
        test.multiselect(key="inspect_keys").set_value(["Atlas · Study D"]).run()
        checked()
        self.assertEqual(metric("Sample IDs"), "0")


if __name__ == "__main__":
    unittest.main()
