import os
import tempfile
from pathlib import Path

import anndata as ad
import h5py
import numpy as np
import pandas as pd
import scipy.sparse as sp
from anndata.io import read_elem


def subset_bytes(source, rows, genes=None):
    rows = np.unique(np.asarray(rows, dtype=np.int64))
    with h5py.File(source, "r") as f:
        x = f["X"]
        n, g = map(int, x.attrs["shape"])
        genes = (
            np.arange(g)
            if genes is None
            else np.unique(np.asarray(genes, dtype=np.int64))
        )
        if not len(rows) or not len(genes):
            raise ValueError("Select cells and genes")
        if rows[0] < 0 or rows[-1] >= n or genes[0] < 0 or genes[-1] >= g:
            raise ValueError("Index out of bounds")
        if len(rows) > 20000:
            raise ValueError("Maximum 20,000 cells per interactive H5AD")
        # Read only selected rows, grouped into bounded contiguous blocks.
        blocks = []
        total = 0
        for block in np.unique(rows // 1024):
            rr = rows[rows // 1024 == block]
            a, b = int(rr[0]), int(rr[-1]) + 1
            ptr = x["indptr"][a : b + 1]
            start, end = int(ptr[0]), int(ptr[-1])
            mat = sp.csr_matrix(
                (x["data"][start:end], x["indices"][start:end], ptr - start),
                shape=(b - a, g),
            )[rr - a][:, genes]
            total += mat.nnz
            if total > 30_000_000:
                raise ValueError(
                    "Export exceeds 30 million stored entries; reduce cells or genes"
                )
            blocks.append(mat)

        def take(obj, ids):
            if isinstance(obj, h5py.Group):
                if "categories" in obj:
                    return pd.Categorical.from_codes(
                        obj["codes"][ids],
                        read_elem(obj["categories"]),
                        ordered=bool(obj.attrs.get("ordered", False)),
                    )
                if "values" in obj and "mask" in obj:
                    v = take(obj["values"], ids)
                    s = pd.Series(v)
                    s[obj["mask"][ids].astype(bool)] = pd.NA
                    return s.to_numpy()
                raise ValueError("Unsupported metadata encoding " + obj.name)
            return obj.asstr()[ids] if obj.dtype.kind in "OS" else obj[ids]

        def frame(axis, ids):
            o = f[axis]
            ix = o.attrs["_index"]
            ix = ix.decode() if isinstance(ix, bytes) else ix
            return pd.DataFrame(
                {k: take(o[k], ids) for k in o.attrs["column-order"]},
                index=pd.Index(take(o[ix], ids).astype(str), dtype=object),
            )

        obs = frame("obs", rows)
        var = frame("var", genes)
        xy = f["obsm/X_umap"][rows]
        a = ad.AnnData(
            X=sp.vstack(blocks, format="csr"), obs=obs, var=var, obsm={"X_umap": xy}
        )
        a.uns["export_note"] = (
            "Stored X values unchanged; UCE embedding omitted. Source-level gene availability flags retained in var."
        )
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "subset.h5ad")
        a.write_h5ad(p, compression="gzip")
        return Path(p).read_bytes()
