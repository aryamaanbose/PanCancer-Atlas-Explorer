import os,json,pathlib,io
import duckdb,streamlit as st,pandas as pd,numpy as np,plotly.express as px
st.set_page_config(page_title='PanCancer Atlas Explorer',layout='wide',page_icon='🧬')
from portal import style, metadata, tutorial, LABELS
from polish import setup, finish
setup()
style()
root=pathlib.Path(os.environ.get('ATLAS_CACHE','data/atlas_cache')).resolve()
m=json.loads((root/'manifest.json').read_text())
@st.cache_data(max_entries=32,show_spinner=False)
def query(sql,args=()):
 with duckdb.connect() as con:
  con.execute("SET memory_limit='4GB'"); con.execute('SET threads=4')
  for name in ['cells','genes']: con.read_parquet(str(root/(name+'.parquet'))).create_view(name)
  return con.execute(sql,args).fetchdf()
def I(s): return '"'+s.replace('"','""')+'"'
def download(d,key): st.download_button('Download CSV',d.to_csv(index=False),key+'.csv',key='dl_'+key)
def table(d,key): st.dataframe(d,hide_index=True); download(d,key)
def chart(fig,key):
 finish(fig)
 st.plotly_chart(fig,use_container_width=True,key=key)
 with st.expander("Export interactive figure"):
  st.download_button("Download HTML",fig.to_html(include_plotlyjs=True),key+".html",key="html_"+key)
def choose(label,options,default,key): return st.selectbox(label,options,index=options.index(default) if default in options else 0,key=key)
cols=query('DESCRIBE cells'); fields=[c for c in cols.column_name if c!='row_id' and not c.startswith('X_umap')]; cats=[c for c in cols.loc[cols.column_type.isin(['VARCHAR','BOOLEAN']),'column_name'] if c not in ['_index','atlas_cell_id']]; visual=[c for c in fields if c not in ['_index','atlas_cell_id']]; groups=[c for c in cats if c not in ['Sample_uid','Patient_uid','geo_sample_accession']]
@st.cache_data(max_entries=64)
def values(c): return query(f'SELECT DISTINCT {I(c)} v FROM cells WHERE {I(c)} IS NOT NULL ORDER BY 1 LIMIT 20000').v.tolist()
page=st.segmented_control('Navigation',['Overview','Study Explorer','Atlas Analysis','Metadata Explorer','Downloads','Tutorial'],default='Overview',selection_mode='single',label_visibility='collapsed') or 'Overview'
st.sidebar.header('Research cohort')
st.sidebar.caption('Choose a population once. Your selection follows you across analysis and downloads.')
selected=st.sidebar.multiselect('Original studies (empty = all)',values('original_study'),key='studies_scope')
clauses=[]; args=[]
def add(c,v):
 if v: clauses.append(I(c)+' IN ('+','.join('?' for _ in v)+')'); args.extend(v)
add('original_study',selected)
for c in st.sidebar.multiselect('Metadata filters',cats,key='filter_fields',format_func=lambda c: LABELS.get(c,c)):
 add(c,st.sidebar.multiselect(c,values(c),key='filter_'+c))
w=' WHERE '+' AND '.join(clauses) if clauses else ''; args=tuple(args)
def Q(sql,extra=''): return query(sql+w+extra,args)
def counts(a,b=None,measure='Cells'):
 metric={'Cells':'count(*)','Samples':'count(DISTINCT Sample_uid)','Patients':'count(DISTINCT Patient_uid)','Studies':'count(DISTINCT Study)'}[measure]
 return Q('SELECT '+','.join(map(I,[a]+([b] if b else [])))+f',{metric} AS n FROM cells',' GROUP BY ALL ORDER BY n DESC')
n=int(Q('SELECT count(*) n FROM cells').n.iloc[0]); st.sidebar.metric('Matching cells',f'{n:,}')
st.sidebar.caption(f'{100*n/max(1,m["cells"]):.1f}% of atlas cells · empty filters = all')
st.sidebar.progress(min(1.,n/max(1,m['cells'])))
if not n and page not in ['Metadata Explorer','Tutorial']: st.warning('No matching cells'); st.stop()
x,y='X_umap_x','X_umap_y'
def sample(columns,limit,seed=42): return Q('SELECT '+','.join(map(I,dict.fromkeys(['row_id']+columns)))+' FROM cells',f' ORDER BY hash(row_id,{int(seed)}),row_id LIMIT {int(limit)}')
def clean(d,columns):
 for c in columns: d[c]=d[c].astype('string').fillna('(missing)').astype(str)
 return d
if page=='Metadata Explorer':
 metadata(query,fields,I)
elif page=='Tutorial':
 tutorial()
elif page=='Overview':
 d=Q('SELECT count(*) cells,count(DISTINCT Study) studies,count(DISTINCT Sample_uid) samples,count(DISTINCT Patient_uid) patients FROM cells').iloc[0]
 for c,(k,v) in zip(st.columns(5),[('Cells',d.cells),('Genes',m['genes']),('Studies',d.studies),('Samples',d.samples),('Patients',d.patients)]): c.metric(k,f'{int(v):,}')
 st.subheader('Explore metadata distributions'); st.caption('Choose a grouping to compare atlas populations. Counts are calculated from the complete filtered scope.'); a,b,c,e=st.columns(4)
 g=a.selectbox('Group by',groups,index=groups.index('Cancer')); color=b.selectbox('Colour by',['None']+[v for v in groups if v!=g]); measure=c.selectbox('Measure',['Cells','Samples','Patients','Studies']); kind=e.selectbox('Chart',['Horizontal bar','Vertical bar','Donut','Treemap'])
 d=counts(g,None if color=='None' or kind in ['Donut','Treemap'] else color,measure); d=clean(d,[v for v in d if v!='n']); top=st.slider('Maximum groups',5,100,25); keep=d.groupby(g).n.sum().nlargest(top).index; d=d[d[g].isin(keep)]
 hue=color if color in d else None
 fig=px.treemap(d,path=[g],values='n') if kind=='Treemap' else px.pie(d,names=g,values='n',hole=.65) if kind=='Donut' else px.bar(d,x='n' if kind=='Horizontal bar' else g,y=g if kind=='Horizontal bar' else 'n',color=hue,orientation='h' if kind=='Horizontal bar' else 'v'); fig.update_layout(title=measure+' by '+LABELS.get(g,g),height=max(420,min(1200,28*len(keep)+120)) if kind=='Horizontal bar' else 480); chart(fig,'overview');
 with st.expander('View underlying counts and download'): table(d,'overview_counts')
 st.caption('Distinct sample/patient counts may overlap between categories. Top groups only.')
elif page=='Study Explorer':
 from study import show_studies
 show_studies(Q,table)
elif page=='Atlas Analysis':
 mode=st.segmented_control('Analysis',['UMAP','Composition','Cross-tabs','Gene expression'],default='UMAP') or 'UMAP'
 if mode in ['UMAP','Gene expression']:
  limit=st.slider('Display cells',1000,250000,30000,1000,key='shared_limit'); seed=st.number_input('Sampling seed',0,999999,42,key='shared_seed'); size=st.slider('Point size',1,8,3,key='shared_size'); opacity=st.slider('Opacity',.1,1.,.7,key='shared_opacity')
  with st.expander('Cell inspection & plot appearance',expanded=True):
   hover=st.multiselect('Metadata shown when hovering over a cell',fields,default=[c for c in ['atlas_cell_id','refined_cell_type','Cancer','original_study','Sample_uid','site_sampling_site'] if c in fields],max_selections=12,key='hover_fields',format_func=lambda c:LABELS.get(c,c))
   palette=st.selectbox('Colour palette',['Atlas','Safe','Dark24','Pastel'],key='plot_palette')
   px.defaults.color_discrete_sequence={'Atlas':__import__('polish').PALETTE,'Safe':px.colors.qualitative.Safe,'Dark24':px.colors.qualitative.Dark24,'Pastel':px.colors.qualitative.Pastel}[palette]
   st.caption('Hover over any point to inspect its selected annotations. All panels use the same sampled cells.')
  panel_height=st.slider("UMAP panel height (px)",280,650,380,10,key="umap_panel_height",help="Adjust vertical space; width follows the browser automatically.")
  def scatter(d,c):
   z=clean(d.copy(),[v for v in dict.fromkeys([c]+hover) if v in cats])
   return px.scatter(z,x=x,y=y,color=c,render_mode='webgl',hover_data={**{v:True for v in hover},'row_id':True,x:False,y:False},labels={**LABELS,'row_id':'Atlas row','expression':'Stored expression'})
  def umap(d,c,key):
   if c in cats: d=clean(d.copy(),[c])
   fig=scatter(d,c); fig.update_traces(marker=dict(size=size,opacity=opacity)); fig.update_xaxes(constrain='domain'); fig.update_yaxes(scaleanchor='x',scaleratio=1,constrain='domain'); fig.update_layout(autosize=True,height=panel_height,margin=dict(l=20,r=20,t=35,b=30)); chart(fig,key)
 if mode=='UMAP':
  cs=st.multiselect('Colour panels',visual,default=['refined_cell_type','Cancer'],max_selections=6); d=sample([x,y]+cs+hover,limit,seed)
  if cs:
   from plotly.subplots import make_subplots
   # Independent legends and continuous scales, with linked coordinate axes.
   panels=[scatter(clean(d.copy(),[c]) if c in cats else d,c) for c in cs]
   layout_mode=st.segmented_control('Panel arrangement',['Side by side','Stacked'],default='Side by side',key='umap_arrangement') or 'Side by side'
   nc=min(2,len(cs)) if layout_mode=='Side by side' else 1
   nr=(len(cs)+nc-1)//nc
   row_height=panel_height
   fig=make_subplots(rows=nr,cols=nc,subplot_titles=[LABELS.get(c,c) for c in cs],horizontal_spacing=.08 if nc==2 else .05,vertical_spacing=min(.09,.4/nr))
   for i,(c,panel) in enumerate(zip(cs,panels)):
    k=i+1; suffix=str(k) if k>1 else ''; legend='legend'+suffix; coloraxis='coloraxis'+suffix
    axis=fig.layout['xaxis'+suffix]; ya=fig.layout['yaxis'+suffix]
    left,right=axis.domain; bottom,top=ya.domain
    axis.domain=[left,left+(right-left)*.63]
    lx=axis.domain[1]+.012
    fig.update_layout({legend:dict(x=lx,y=top,xanchor='left',yanchor='top',title=dict(text=LABELS.get(c,c)),font=dict(size=10),itemsizing='constant',groupclick='toggleitem')})
    for tr in panel.data:
     tr.update(marker=dict(size=size,opacity=opacity),legendgroup=f'{k}:{tr.name}',legend=legend)
     if tr.marker.coloraxis:
      tr.marker.coloraxis=coloraxis
      ca=panel.layout.coloraxis.to_plotly_json()
      ca['colorbar']=dict(x=lx,y=(top+bottom)/2,len=(top-bottom)*.8,thickness=12,title=dict(text=LABELS.get(c,c),side='right'))
      fig.update_layout({coloraxis:ca})
     else: tr.showlegend=True
     fig.add_trace(tr,row=i//nc+1,col=i%nc+1)
    fig.layout.annotations[i].x=sum(axis.domain)/2
   fig.update_xaxes(matches='x',constrain='domain',showgrid=False,showticklabels=False,title_text='UMAP 1'); fig.update_yaxes(matches='y',constrain='domain',showgrid=False,showticklabels=False,title_text='UMAP 2')
   # Only the reference y axis is scale-anchored; other axes match its range.
   fig.layout.xaxis.matches=None
   fig.layout.yaxis.matches=None
   fig.layout.yaxis.scaleanchor='x'; fig.layout.yaxis.scaleratio=1
   fig.update_layout(autosize=True,height=row_height*nr,dragmode='pan',hovermode='closest',uirevision=str((tuple(cs),limit,seed,w,args,layout_mode))); chart(fig,'linked_umaps')
   st.caption('Same cells and linked zoom/pan. Each panel has its own legend or colour scale. Click legend entries to toggle that panel only. Use Stacked for narrow windows or long legends. Adjust panel height if needed.')
   with st.expander('Inspect individual displayed cells'):
    rid=st.selectbox('Atlas row',d.row_id.tolist(),key='inspect_row'); st.dataframe(d.loc[d.row_id==rid,['row_id']+list(dict.fromkeys(cs+hover))].T.rename(columns=lambda _: 'Value'),use_container_width=True)
  download(d,'umap_points')
 elif mode in ['Composition','Cross-tabs']:
  a=choose('Rows / group',groups,'Cancer','group'); b=choose('Columns / colour',[c for c in groups if c!=a],'refined_l3','colour'); d=clean(counts(a,b),[a,b]); scale=st.radio('Scale',['Counts','Row percentages','Column percentages'],horizontal=True); d['value']=d.n if scale=='Counts' else 100*d.n/d.groupby(a if scale=='Row percentages' else b).n.transform('sum')
  if mode=='Composition': chart(px.bar(d,x=a,y='value',color=b),'composition')
  else: chart(px.imshow(d.pivot(index=a,columns=b,values='value').fillna(0),aspect='auto',color_continuous_scale='Tealblues'),'cross_tabs')
  table(d,'aggregate')
 else:
  from expression import read_gene
  genes=query('SELECT gene_id,"_index" AS name FROM genes'); labels=dict(zip(genes.gene_id,genes.name)); frequencies=genes.name.value_counts(dropna=False).to_dict(); gs=st.multiselect('Genes',list(labels),format_func=lambda g: str(labels[g]) if frequencies[labels[g]]==1 else f'{labels[g]} [{g}]',max_selections=5); group=choose('Group by',groups,'refined_cell_type','expr_group'); st.warning('Sampled expression; stored scale unverified. Unmeasured genes may appear as zero. CSR fallback can be slow.')
  if gs and st.button('Load expression'):
   d=sample([x,y,group]+hover,limit,seed); summaries=[]
   for g in gs:
    with st.spinner(f'Reading {labels[g]}'): v=read_gene(root,m,int(g),d.row_id.to_numpy())
    z=d.assign(expression=v); umap(z,'expression','gene_'+str(g)); chart(px.violin(z,x=group,y='expression',box=True),'violin_'+str(g)); s=z.assign(detected=v>0).groupby(group,dropna=False).agg(mean=('expression','mean'),percent=('detected','mean')).reset_index(); s['percent']*=100; s['gene']=f'{labels[g]} [{g}]'; summaries.append(s); d[str(g)]=v
   s=pd.concat(summaries); chart(px.scatter(s,x='gene',y=group,size='percent',color='mean',size_max=28,range_color=None,labels={'percent':'Detected cells (%)','mean':'Mean stored expression'},title='Marker expression · size = detection, colour = mean'),'dotplot'); download(d,'expression')
else:
 st.subheader('Take your analysis further')
 st.caption('Export the current global scope for independent Scanpy or R analysis.')
 st.info('Full reference H5AD: request an authorised copy from the atlas team. The 70 GiB reference is not streamed through this portal.')
 st.markdown('### 01 · Analysis-ready AnnData')
 st.caption('Includes stored expression X, curated obs, gene annotations var and original UMAP. UCE is omitted to keep downloads manageable.')
 gene_mode=st.radio('Expression content',['All genes','Selected genes'],horizontal=True)
 gg=query('SELECT gene_id,"_index" AS name FROM genes'); names=dict(zip(gg.gene_id,gg.name))
 chosen_genes=st.multiselect('Select genes',list(names),format_func=lambda g:f'{names[g]} [{g}]') if gene_mode=='Selected genes' else None
 cap=st.number_input('Cells in H5AD (maximum 20,000)',1,20000, min(5000,n))
 if st.button('Build AnnData subset',type='primary'):
  from exports import subset_bytes
  try:
   ids=sample([],cap).row_id.to_numpy(); payload=subset_bytes(os.environ.get('ATLAS_SOURCE',m['source']),ids,chosen_genes); st.session_state['h5ad_payload']=(payload,w,args,cap,gene_mode,chosen_genes)
  except Exception as e: st.error(str(e))
 saved=st.session_state.get('h5ad_payload')
 if saved and saved[1:]==(w,args,cap,gene_mode,chosen_genes):
  st.download_button('Download analysis-ready H5AD',saved[0],'atlas_subset.h5ad',mime='application/octet-stream')
  st.code('import scanpy as sc\nadata = sc.read_h5ad("atlas_subset.h5ad")\nprint(adata)\n# adata.X: stored expression; adata.obs: cell metadata',language='python')
 st.caption('When scope exceeds the cap, cells are reproducibly sampled (seed 42). Stored expression is not renormalised.')
 st.markdown('### 02 · Metadata and coordinates')
 cs=st.multiselect('Metadata columns',fields,default=['Study','Sample_uid','Cancer','refined_cell_type']); limit=st.number_input('Maximum rows',1000,250000,100000,1000)
 if st.button('Prepare metadata and UMAP export'):
  d=sample(cs+[x,y],limit); download(d,'filtered_metadata'); buf=io.BytesIO(); d.to_parquet(buf,index=False); st.download_button('Download Parquet',buf.getvalue(),'filtered_metadata.parquet'); st.caption(f'{len(d):,} reproducibly sampled rows from {n:,} matching cells.')
 if st.button('Prepare sample summary'): table(Q('SELECT Sample_uid,original_study,count(*) cells FROM cells',' GROUP BY ALL'),'sample_summary')
 st.download_button('Download filter settings',json.dumps({'where':w,'parameters':args},default=str,indent=2),'filters.json')
