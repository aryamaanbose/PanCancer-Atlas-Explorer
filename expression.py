import os,h5py,numpy as np,pathlib

def read_gene(root,m,gene,rows):
 # Bounded-memory fallback: read CSR in contiguous row blocks, not full AnnData.
 rows=np.asarray(rows,dtype=np.int64); result=np.zeros(len(rows),np.float32)
 with h5py.File(os.environ.get('ATLAS_SOURCE',m['source']),'r') as f:
  x=f['X']; order=np.argsort(rows); sorted_rows=rows[order]; blocks=sorted_rows//4096
  for block in np.unique(blocks):
   lo,hi=np.searchsorted(blocks,[block,block+1]); rr=sorted_rows[lo:hi]; start=int(rr[0]); end=int(rr[-1])+1; ptr=x['indptr'][start:end+1]; base=int(ptr[0]); idx=x['indices'][base:int(ptr[-1])]; val=x['data'][base:int(ptr[-1])]
   for j,r in enumerate(rr):
    a,b=ptr[r-start:r-start+2]-base; result[order[lo+j]]=val[a:b][idx[a:b]==gene].sum()
 return result
