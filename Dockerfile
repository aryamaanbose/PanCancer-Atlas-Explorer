FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY DATA_README.md app.py online.py web_bundle.py lightweight.py expression.py portal.py exports.py polish.py study.py cohort.py release.py build_atlas_cache.py ./
COPY .streamlit/config.toml .streamlit/config.toml
ENV ATLAS_CACHE=/atlas_data/atlas_cache ATLAS_SOURCE=/atlas_data/pan_cancer_atlas_release.h5ad ATLAS_SAMPLE_METADATA=/atlas_data/sample_metadata_final.tsv
EXPOSE 8501
CMD ["streamlit","run","app.py","--server.address=0.0.0.0","--server.port=8501"]
