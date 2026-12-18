"""Prepare a private metadata bundle or load one from a trusted signed HTTPS URL."""
import hashlib
import http.client
import re
from contextlib import closing
from urllib.parse import quote, urlsplit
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


class BundleError(ValueError):
    """Only fixed messages and numeric status codes may be shown to visitors."""


def validate(root):
    meta = json.loads((root / MANIFEST).read_text())
    cells = pq.ParquetFile(root / CELLS)
    required = {"row_id", "X_umap_x", "X_umap_y", "Study", "Sample_uid",
                "Patient_uid", "Cancer", "original_study", "refined_cell_type"}
    missing = required.difference(cells.schema_arrow.names)
    if missing or cells.metadata.num_rows != meta["cells"] or not meta["cells"]:
        raise BundleError("Schema: check cell count and required atlas fields.")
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
            raise BundleError("Metadata archive checksum mismatch")
        with zipfile.ZipFile(tmp) as z:
            if sorted(z.namelist()) != sorted([CELLS, MANIFEST, TSV]):
                raise BundleError("Unexpected metadata archive contents")
            for name in (CELLS, MANIFEST, TSV):
                z.extract(name, root)
    validate(root)


def fetch_github(repo, tag, token, digest):
    """Read a named release from a private GitHub.com repo, without forwarding credentials."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9_.-]*", repo):
        raise BundleError("Expected owner/repository")
    if not tag or not token:
        raise BundleError("Missing tag or token")

    def request(conn, path, accept):
        conn.request("GET", path, headers={
            "Authorization": "Bearer " + token,
            "Accept": accept,
            "User-Agent": "PanCancer-Atlas-Explorer",
        })
        return conn.getresponse()

    def metadata(path, stage):
        with closing(http.client.HTTPSConnection("api.github.com", timeout=30)) as conn:
            with request(conn, path, "application/vnd.github+json") as response:
                if response.status != 200:
                    hint = "Check token expiration and access to the data repository."
                    if stage == "Release" and response.status == 404:
                        hint = "Check the published release tag and Contents read permission."
                    elif response.status == 403:
                        hint = "Check read permissions, organisation approval and API limits."
                    raise BundleError(f"{stage} HTTP {int(response.status)}. {hint}")
                return json.load(response)

    base = "/repos/" + repo
    if metadata(base, "Repository").get("private") is not True:
        raise BundleError("Data repository must be private")
    release = metadata(base + "/releases/tags/" + quote(tag, safe=""), "Release")
    assets = [a for a in release["assets"] if a["name"] == "atlas-web.zip"
              and a["state"] == "uploaded"]
    if len(assets) != 1:
        raise BundleError("Asset missing. Attach atlas-web.zip to the published release.")
    asset = assets[0]
    path = base + "/releases/assets/" + str(int(asset["id"]))
    folder = tempfile.TemporaryDirectory()
    with closing(http.client.HTTPSConnection("api.github.com", timeout=90)) as conn:
        with request(conn, path, "application/octet-stream") as response:
            if response.status == 200:
                unpack(response, digest, Path(folder.name))
                return folder
            if response.status != 302:
                raise BundleError(f"Asset HTTP {int(response.status)}. Check Contents read permission.")
            target = urlsplit(response.getheader("Location", ""))
    if target.scheme != "https" or target.netloc not in {
        "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        "github-releases.githubusercontent.com",
    }:
        raise BundleError("Unexpected release download host")
    # Signed storage URL gets a separate connection and no Authorization header.
    with closing(http.client.HTTPSConnection(target.netloc, timeout=90)) as conn:
        conn.request("GET", target.path + "?" + target.query)
        with conn.getresponse() as response:
            if response.status != 200:
                raise BundleError(f"Storage HTTP {int(response.status)}. Retry the download.")
            unpack(response, digest, Path(folder.name))
    return folder


def fetch(url, digest):
    if not url.startswith("https://"):
        raise BundleError("HTTPS required")
    folder = tempfile.TemporaryDirectory()
    with urllib.request.urlopen(url, timeout=90) as response:
        if not response.geturl().startswith("https://"):
            raise BundleError("HTTPS required")
        unpack(response, digest, Path(folder.name))
    return folder


if __name__ == "__main__":
    import os
    os.umask(0o077)
    print(pack(Path(sys.argv[1]), Path(sys.argv[2])))
