import argparse
import json
import pathlib

import duckdb
import h5py
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

p = argparse.ArgumentParser()
p.add_argument("--source", required=True)
p.add_argument("--out", required=True)
a = p.parse_args()
out = pathlib.Path(a.out)
out.mkdir(parents=True, exist_ok=True)


def decode(x):
    return [v.decode() if isinstance(v, bytes) else v for v in x]


def reader(o):
    if isinstance(o, h5py.Group):
        if "categories" in o:
            cats = decode(o["categories"][:])
            return lambda s, e: pa.array(
                [cats[i] if i >= 0 else None for i in o["codes"][s:e]],
                type=pa.array(cats).type,
            )
        if "values" in o and "mask" in o:
            return lambda s, e: pa.array(
                decode(o["values"][s:e]), mask=o["mask"][s:e].astype(bool)
            )
        raise ValueError(f"Unsupported metadata: {o.name}")
    if o.dtype.kind in "OSU":
        return lambda s, e: pa.array(decode(o[s:e]), type=pa.string())
    return lambda s, e: pa.array(o[s:e])


with h5py.File(a.source, "r") as f:
    n, g = map(int, f["X"].attrs["shape"])
    embeddings = [
        k for k in f["obsm"] if k.startswith("X_umap") and f["obsm"][k].shape == (n, 2)
    ]
    for axis, size in [("obs", n), ("var", g)]:
        readers = {k: reader(v) for k, v in f[axis].items()}
        target = out / ("cells.parquet" if axis == "obs" else "genes.parquet")
        tmp = target.with_suffix(".tmp")
        writer = None
        try:
            for s in range(0, size, 100000):
                e = min(size, s + 100000)
                d = {
                    "row_id" if axis == "obs" else "gene_id": pa.array(
                        np.arange(s, e, dtype=np.int64)
                    )
                }
                d.update({k: r(s, e) for k, r in readers.items()})
                if axis == "obs":
                    for k in embeddings:
                        xy = f["obsm"][k][s:e]
                        d[k + "_x"] = pa.array(xy[:, 0])
                        d[k + "_y"] = pa.array(xy[:, 1])
                t = pa.table(d)
                if writer is None:
                    writer = pq.ParquetWriter(tmp, t.schema, compression="zstd")
                writer.write_table(t)
                print(axis, e, flush=True)
        finally:
            if writer:
                writer.close()
        tmp.replace(target)
con = duckdb.connect()
con.execute("SET memory_limit='8GB'")
con.execute("SET threads=4")
con.read_parquet(str(out / "cells.parquet")).create_view("cells")
for key, name in [("Study", "studies"), ("Sample_uid", "samples")]:
    con.sql(
        f'SELECT "{key}", count(*) AS cells, count(DISTINCT Sample_uid) AS samples, count(DISTINCT Patient_uid) AS patients FROM cells GROUP BY 1'
    ).write_parquet(str(out / (name + ".parquet")))
(out / "manifest.json").write_text(
    json.dumps(
        {
            "source": str(pathlib.Path(a.source).resolve()),
            "cells": n,
            "genes": g,
            "embeddings": embeddings,
        },
        indent=2,
    )
)
print("Cache complete")
