"""Prepare a private metadata bundle or load one from a trusted signed HTTPS URL."""
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import pyarrow.parquet as pq

CELLS = "atlas_cache/cells.parquet"
MANIFEST = "atlas_cache/manifest.json"
TSV = "sample_metadata_final.tsv"


def validate(root):
    meta = json.loads((root / MANIFEST).read_text())
    cells = pq.ParquetFile(root / CELLS)
    required = {"row_id", "X_umap_x", "X_umap_y", "Study", "Sample_uid",
                "Patient_uid", "Cancer", "original_study", "refined_cell_type"}
    missing = required.difference(cells.schema_arrow.names)
    if missing or cells.metadata.num_rows != meta["cells"] or not meta["cells"]:
        raise ValueError(f"Check manifest, cell count and required fields {sorted(missing)}")
    return {k: meta[k] for k in ("cells", "genes")}


def pack(root, dest):
    meta = validate(root)
    with dest.open("xb") as out, zipfile.ZipFile(out, "w") as z:
        z.write(root / CELLS, CELLS)
        z.writestr(MANIFEST, json.dumps(meta))
        z.write(root / TSV, TSV, compress_type=zipfile.ZIP_DEFLATED)
    with dest.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unpack(source, digest, root):
    with tempfile.TemporaryFile() as tmp:
        shutil.copyfileobj(source, tmp, 1024 * 1024)
        tmp.seek(0)
        if hashlib.file_digest(tmp, "sha256").hexdigest() != digest:
            raise ValueError("Metadata archive checksum mismatch")
        with zipfile.ZipFile(tmp) as z:
            if sorted(z.namelist()) != sorted([CELLS, MANIFEST, TSV]):
                raise ValueError("Unexpected metadata archive contents")
            for name in (CELLS, MANIFEST, TSV):
                z.extract(name, root)
    validate(root)


def fetch(url, digest):
    if not url.startswith("https://"):
        raise ValueError("HTTPS required")
    folder = tempfile.TemporaryDirectory()
    with urllib.request.urlopen(url, timeout=90) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("HTTPS required")
        unpack(response, digest, Path(folder.name))
    return folder


if __name__ == "__main__":
    import os
    os.umask(0o077)
    print(pack(Path(sys.argv[1]), Path(sys.argv[2])))
