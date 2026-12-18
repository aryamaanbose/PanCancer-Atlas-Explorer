"""Metadata-only entry point. Access control is provided by the private host."""
import os
import runpy
from pathlib import Path

import streamlit as st

from web_bundle import fetch, fetch_github, validate


@st.cache_resource(show_spinner="Loading the private atlas cache…")
def load_release(url, digest, repo="", tag="", _token=""):
    if repo:
        return fetch_github(repo, tag, _token, digest)
    return fetch(url, digest)


try:
    if os.getenv("ATLAS_WEB_DATA"):
        folder = Path(os.environ["ATLAS_WEB_DATA"]).resolve()
        validate(folder)
    else:
        private = st.secrets["atlas"]
        bundle = load_release(
            private.get("url", ""), private["sha256"],
            private.get("github_repo", ""), private.get("github_tag", ""),
            private.get("github_token", ""),
        )
        folder = Path(bundle.name)
except Exception:
    st.error("Metadata unavailable. Ask the host to check the data source, access credentials and archive checksum.")
    st.stop()

os.environ.update(ATLAS_METADATA_ONLY="1", ATLAS_CACHE=str(folder / "atlas_cache"),
                  ATLAS_SAMPLE_METADATA=str(folder / "sample_metadata_final.tsv"))
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
