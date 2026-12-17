import pathlib, os, re
import pandas as pd
import streamlit as st

GROUPS={
'Clinical & anatomical': 'primary_site sampling_site sampling_site_detail sample_type tissue_region cell_enrichment histology disease_stage procedure treatment_status treatment_detail clinical_label patient_id inferred_site inferred_label atlas_Organ atlas_Tissue atlas_Cancer',
'Experimental methods': 'assay chemistry_version cells_or_nuclei tissue_preservation dissociation multiplexing processing_pipeline reference_genome qc_thresholds sequencer_in_protocol geo_sequencer geo_platform geo_library_strategy geo_library_source geo_library_selection geo_molecule technical_label geo_submission_date',
'Publications & accessions': 'original_study Study Sample_uid Sample GSM biosample sra paper_pmid paper_doi paper_citation pmid',
'Evidence & review': 'status review_reason confidence evidence_level label_source site_quote clinical_quote technical_quote site_quote_verified clinical_quote_verified technical_quote_verified atlas_check tissue_check sequencer_check organ_mismatch metadata_match_method metadata_match_confidence metadata_review_required metadata_source_sample_uid secondary_metadata_uid p_primary_site p_sampling_site p_sampling_site_detail p_sample_type p_cell_enrichment p_histology p_treatment_status p_quote p_quote_verified p_confidence p_status paper_text'}
@st.cache_data(show_spinner=False)
def load_evidence(path,mtime):
 return pd.read_csv(path,sep='\t',dtype=str,keep_default_na=False)
def present(s):
 return s.notna() & ~s.astype(str).str.strip().str.lower().isin(['','na','nan','none','unknown','not_stated','<na>'])
def show_studies(Q, table):
 st.subheader('Study catalogue')
 st.caption('Explore publications, clinical context, experimental protocols and original annotation evidence. Counts follow the global cohort.')
 d=Q('SELECT original_study,Study,count(*) cells,count(DISTINCT Sample_uid) samples,count(DISTINCT Patient_uid) patients FROM cells',' GROUP BY ALL ORDER BY cells DESC')
 p=pathlib.Path(os.environ.get('ATLAS_SAMPLE_METADATA','data/sample_metadata_final.tsv'))
 ev=load_evidence(str(p),p.stat().st_mtime) if p.exists() else pd.DataFrame()
 if not {'Sample_uid','original_study'}.issubset(ev.columns):
  st.warning('Rich sample metadata unavailable. Check ATLAS_SAMPLE_METADATA and its columns.'); table(d,'studies'); return
 # Scope evidence by actual sample IDs, not just study name.
 sub=Q('SELECT Sample_uid,original_study,Study,count(*) cells FROM cells',' GROUP BY ALL')
 ev=ev[ev.Sample_uid.isin(sub.Sample_uid.dropna().astype(str))].copy()
 term=st.text_input('Search studies, publications, samples, clinical or technical metadata')
 if term:
  hit=d.astype(str).apply(lambda s:s.str.contains(term,case=False,regex=False)).any(axis=1)
  matches=ev[ev.astype(str).apply(lambda s:s.str.contains(term,case=False,regex=False)).any(axis=1)]
  hit |= d.original_study.isin(matches.original_study); d=d[hit]
 table(d,'studies')
 opts=d.original_study.dropna().unique().tolist()
 if not opts: st.info('No studies match.'); return
 chosen=st.multiselect('Inspect studies (empty = all search results)',opts)
 chosen=chosen or opts
 e=ev[ev.original_study.isin(chosen)].copy(); s=sub[sub.original_study.isin(chosen)]
 a,b,c=st.columns(3); a.metric('Studies',len(chosen)); b.metric('Matching cells',f'{s.cells.sum():,}'); c.metric('Samples with metadata rows',e.Sample_uid.nunique())
 st.caption('Metadata rows may contain unknown values. Study-level summaries below describe sample records, not necessarily uniform study protocols.')
 if e.empty: st.info('No linked metadata records for this selection.'); return
 tabs=st.tabs(['Summary','Clinical','Methods','Publications','Evidence','All fields'])
 def section(name,key):
  cols=[v for v in GROUPS[name].split() if v in e and v not in ['Sample_uid','original_study']]
  if not cols: st.info('No fields available.'); return
  coverage=pd.DataFrame([{'Field':v,'Annotated samples':int(present(e[v]).sum()),'Coverage (%)':round(100*present(e[v]).mean(),1)} for v in cols]); st.dataframe(coverage,hide_index=True)
  f=st.selectbox('Explore field',cols,key=key); v=e.loc[present(e[f]),f].value_counts().rename_axis(f).reset_index(name='Samples'); st.dataframe(v,hide_index=True)
  table(e[['original_study','Sample_uid']+cols],key+'_records')
 with tabs[0]:
  for f in ['paper_citation','paper_doi','histology','sample_type','assay','cells_or_nuclei']:
   if f in e:
    st.markdown('**'+f.replace('_',' ').title()+'**'); st.dataframe(e.loc[present(e[f]),f].value_counts().head(20).rename_axis('Value').reset_index(name='Samples'),hide_index=True)
 with tabs[1]: section('Clinical & anatomical','clinical')
 with tabs[2]: section('Experimental methods','methods')
 with tabs[3]: section('Publications & accessions','publications')
 with tabs[4]: section('Evidence & review','evidence')
 with tabs[5]:
  st.caption('Complete reconciled sample metadata, including fields not retained in AnnData.'); table(e,'all_mined_metadata')
 st.caption('Use the sidebar Original studies selector to apply studies to analysis and downloads. Review flags and source evidence before interpreting mined annotations.')
