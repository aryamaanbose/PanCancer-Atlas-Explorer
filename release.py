"""Validate and stream a private, portable, ZIP64-compatible atlas handover."""

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

import h5py
import numpy as np
import pyarrow.parquet as pq

from cohort import UNKNOWN, load_samples

ATLAS = "pan_cancer_atlas_release.h5ad"
TSV = "sample_metadata_final.tsv"
CACHE = (
    "cells.parquet",
    "genes.parquet",
    "studies.parquet",
    "samples.parquet",
    "manifest.json",
)
EXPECTED = (6743204, 41843)
REQUIRED = {
    "row_id",
    "Sample_uid",
    "Patient_uid",
    "Study",
    "original_study",
    "Cancer",
    "refined_cell_type",
    "refined_l3",
    "X_umap_x",
    "X_umap_y",
}


def check(test, message):
    if not test:
        raise ValueError(message)


def source_files(root, cache=None, tsv=None):
    cache = cache or root / "atlas_cache"
    files = {ATLAS: root / ATLAS, TSV: tsv or root / TSV}
    files.update({"atlas_cache/" + k: cache / k for k in CACHE})
    for name, path in files.items():
        check(
            path.is_file() and path.stat().st_size > 0 and os.access(path, os.R_OK),
            f"Missing, empty or unreadable {name} at {path}",
        )
    return files


def decode(v):
    return v.decode() if isinstance(v, bytes) else v


def vector(obj):
    if isinstance(obj, h5py.Dataset):
        src = obj.asstr() if obj.dtype.kind in "OS" else obj
        return lambda a, b: src[a:b]
    if "codes" in obj and "categories" in obj:
        cat = vector(obj["categories"])(0, len(obj["categories"]))
        look = np.append(np.asarray(cat, dtype=object), None)
        return lambda a, b: look[obj["codes"][a:b]]
    if "values" in obj and "mask" in obj:
        reader = vector(obj["values"])
        return lambda a, b: np.where(obj["mask"][a:b], None, reader(a, b))
    raise ValueError("Unknown annotation encoding at " + obj.name)


def check_axis(f, axis, parquet):
    group = f[axis]
    ix = decode(group.attrs["_index"])
    names = parquet.schema_arrow.names
    key = "_index" if "_index" in names else ix
    check(key in names, "Missing cached " + axis + " index")
    idx = "row_id" if axis == "obs" else "gene_id"
    reads = {key: vector(group[ix])}
    xy = []
    if axis == "obs":
        xy = ["X_umap_x", "X_umap_y"]
        for field in (
            "Sample_uid",
            "Study",
            "original_study",
            "atlas_cell_id",
            "refined_cell_type",
        ):
            if field in names and field in group and field != key:
                reads[field] = vector(group[field])
    a = 0
    for batch in parquet.iter_batches(columns=[idx, *reads, *xy], batch_size=65536):
        b = a + len(batch)
        check(
            np.array_equal(batch.column(idx).to_numpy(), np.arange(a, b)),
            f"{idx} order mismatch at rows {a}–{b}",
        )
        for k, reader in reads.items():
            check(
                np.array_equal(
                    np.asarray(batch.column(k).to_pylist(), dtype=object), reader(a, b)
                ),
                f"{axis} {k} differs from cache at rows {a}–{b}",
            )
        if xy:
            coords = np.column_stack([batch.column(k).to_numpy() for k in xy])
            check(
                np.allclose(
                    coords, f["obsm/X_umap"][a:b], rtol=1e-6, atol=1e-6, equal_nan=True
                ),
                f"UMAP mismatch at rows {a}–{b}",
            )
        a = b
    print(f"Verified {a:,} {axis} positions and identifiers", flush=True)


def validate(files, full=False, expected=None):
    meta = json.loads(files["atlas_cache/manifest.json"].read_text())
    tables = {
        k.split(".")[0]: pq.ParquetFile(files["atlas_cache/" + k]) for k in CACHE[:-1]
    }
    cells, genes = tables["cells"], tables["genes"]
    check(
        not (REQUIRED - set(cells.schema_arrow.names)),
        f"Missing cell fields {sorted(REQUIRED - set(cells.schema_arrow.names))}",
    )
    check(
        {"gene_id", "_index"}.issubset(genes.schema_arrow.names),
        "Missing gene_id or _index",
    )
    ev = load_samples(files[TSV])
    check(not ev.empty, "No valid sample IDs in TSV")
    with h5py.File(files[ATLAS], "r") as f:
        x = f["X"]
        check(decode(x.attrs.get("encoding-type")) == "csr_matrix", "Expected CSR X")
        n, g = map(int, x.attrs["shape"])
        if expected:
            check((n, g) == expected, f"Expected {expected}, got {(n, g)}")
        check(
            (n, g)
            == (int(meta["cells"]), int(meta["genes"]))
            == (cells.metadata.num_rows, genes.metadata.num_rows),
            "H5AD, manifest and cache dimensions disagree",
        )
        check(
            f["obsm/X_umap"].shape == (n, 2), "Expected two UMAP coordinates per cell"
        )
        check(
            len(x["indptr"]) == n + 1
            and x["indptr"][0] == 0
            and int(x["indptr"][-1]) == len(x["indices"]) == len(x["data"]),
            "CSR pointer or data length mismatch",
        )
        check(
            "Sample_uid" in f["obs"] and "original_study" in f["obs"],
            "Wrong atlas release. Curated metadata missing.",
        )
        check(
            all(t.metadata.num_rows > 0 for t in tables.values()), "Empty cache table"
        )
        if full:
            check_axis(f, "var", genes)
            check_axis(f, "obs", cells)
            ids = set()
            for batch in cells.iter_batches(columns=["Sample_uid"], batch_size=100000):
                ids.update(
                    str(v)
                    for v in batch.column(0).unique().to_pylist()
                    if v is not None and str(v).strip().lower() not in UNKNOWN
                )
            linked = len(ids.intersection(ev.Sample_uid))
            check(linked > 0, "The sample TSV has no matching IDs")
            print(
                f"Sample linkage {linked:,} / {len(ids):,} distinct known IDs. TSV has {len(ev):,} IDs.",
                flush=True,
            )
    print(f"Atlas structure OK · {n:,} cells × {g:,} genes", flush=True)
    return dict(
        source=ATLAS, cells=n, genes=g, embeddings=meta.get("embeddings", ["X_umap"])
    )


class HashingWriter:
    """A sequential writer lets zipfile use data descriptors, hashing the final bytes once."""

    def __init__(self, out):
        self.out = out
        self.digest = hashlib.sha256()

    def write(self, buf):
        written = self.out.write(buf)
        if written != len(buf):
            raise OSError("Short write on release storage")
        self.digest.update(buf)
        return written

    def flush(self):
        self.out.flush()


def fingerprint(files):
    return [
        (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
        for info in (p.stat() for p in files.values())
    ]


def pack(files, out, expected=EXPECTED):
    out = out.absolute()
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".partial")
    sha = out.with_name(out.name + ".sha256")
    check(out.suffix == ".zip", "Choose an output ending in .zip")
    check(
        not any(os.path.lexists(p) for p in (part, out, sha)),
        "Output, checksum or partial exists. Select a fresh output path.",
    )
    need = sum(p.stat().st_size for p in files.values()) + 16 * 1024**2
    check(
        shutil.disk_usage(out.parent).free >= need,
        "Insufficient space for ZIP. Select another destination.",
    )
    print(
        f"ZIP needs about {need / 1024**3:.2f} GiB. Check personal storage quota separately.",
        flush=True,
    )
    before = fingerprint(files)
    manifest = validate(files, full=True, expected=expected)
    parts = {**files, "DATA_README.md": Path(__file__).with_name("DATA_README.md")}
    parts["atlas_cache/manifest.json"] = (
        json.dumps(manifest, indent=2) + "\n"
    ).encode()
    checksums = []
    with part.open("xb") as dest:
        writer = HashingWriter(dest)
        with ZipFile(writer, "w", compression=ZIP_STORED, allowZip64=True) as z:
            for name, src in parts.items():
                print("Packing", name, flush=True)
                h = hashlib.sha256()
                if isinstance(src, bytes):
                    z.writestr(name, src)
                    h.update(src)
                else:
                    with (
                        src.open("rb") as inp,
                        z.open(
                            name, "w", force_zip64=src.stat().st_size >= 2**31 - 1
                        ) as target,
                    ):
                        size = 0
                        while buf := inp.read(8 * 1024**2):
                            target.write(buf)
                            h.update(buf)
                            size += len(buf)
                            if size % (8 * 1024**3) == 0:
                                print(f"  {size // 1024**3} GiB", flush=True)
                        check(
                            size == src.stat().st_size,
                            "File size changed while reading " + name,
                        )
                checksums.append(h.hexdigest() + "  " + name + "\n")
            z.writestr("SHA256SUMS.txt", "".join(checksums))
        dest.flush()
        os.fsync(dest.fileno())
    check(before == fingerprint(files), "Source file changed during release build")
    print("Testing ZIP integrity. This reads the archive once.", flush=True)
    with ZipFile(part) as z:
        check(
            set(z.namelist()) == set(parts) | {"SHA256SUMS.txt"},
            "Unexpected ZIP members",
        )
        check(z.testzip() is None, "Archive integrity failure")
    with sha.open("x") as checkfile:
        checkfile.write(writer.digest.hexdigest() + "  " + out.name + "\n")
    part.rename(out)
    print("Ready to send", out, sha, sep="\n", flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "validate", "pack"])
    parser.add_argument("data", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--tsv", type=Path)
    args = parser.parse_args()
    files = source_files(args.data, args.cache, args.tsv)
    if args.action == "pack":
        if not args.output:
            parser.error("pack needs a destination ZIP")
        pack(files, args.output)
    else:
        validate(files, full=args.action == "validate")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit("Release check failed: " + str(exc))
