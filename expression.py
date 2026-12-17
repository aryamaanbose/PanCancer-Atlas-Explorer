"""Single-pass, memory-bounded expression reads from row-indexed CSR."""

import os

import h5py
import numpy as np


def read_genes(root, m, genes, rows):
    rows = np.asarray(rows, dtype=np.int64)
    genes = np.asarray(genes, dtype=np.int64)
    with h5py.File(os.environ.get("ATLAS_SOURCE") or m["source"], "r") as f:
        x = f["X"]
        n, g = x.attrs["shape"]
        if (
            (rows < 0).any()
            or (rows >= n).any()
            or (genes < 0).any()
            or (genes >= g).any()
        ):
            raise IndexError("Cell or gene outside atlas")
        result = np.zeros(
            (len(rows), len(genes)), dtype=np.result_type(x["data"].dtype, np.float32)
        )
        order = np.argsort(rows)
        sorted_rows = rows[order]
        blocks = sorted_rows // 1024
        for block in np.unique(blocks):
            lo, hi = np.searchsorted(blocks, [block, block + 1])
            rr = sorted_rows[lo:hi]
            start, end = int(rr[0]), int(rr[-1]) + 1
            ptr = x["indptr"][start : end + 1]
            base = int(ptr[0])
            idx = x["indices"][base : int(ptr[-1])]
            val = x["data"][base : int(ptr[-1])]
            for j, r in enumerate(rr):
                a, b = ptr[r - start : r - start + 2] - base
                for k, gene in enumerate(genes):
                    result[order[lo + j], k] = val[a:b][idx[a:b] == gene].sum()
    return result


def read_gene(root, m, gene, rows):
    return read_genes(root, m, [gene], rows)[:, 0]
