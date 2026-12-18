"""Metadata-only entry point. Access control is provided by the private host."""
import os
import re
import zipfile
import runpy
from pathlib import Path

import streamlit as st

# A live Streamlit process can retain an older web_bundle in sys.modules.
# Resolve the helpers from the same checkout as this entry point on each rerun.
helpers = runpy.run_path(str(Path(__file__).with_name("web_bundle.py")))
if not all(callable(helpers.get(name)) for name in ("fetch", "fetch_github", "validate")):
    st.error("Web deployment is incomplete. Reboot the app from Streamlit Cloud to load matching files.")
    st.stop()


@st.cache_resource(show_spinner="Loading the private atlas cache…")
def load_release(url, digest, repo="", tag="", _token=""):
    if repo:
        return helpers["fetch_github"](repo, tag, _token, digest)
    return helpers["fetch"](url, digest)


def setting(config, key):
    return str(config.get(key, "")).strip()


def resolve_folder():
    if os.getenv("ATLAS_WEB_DATA"):
        local = Path(os.environ["ATLAS_WEB_DATA"]).resolve()
        helpers["validate"](local)
        return local
    try:
        private = st.secrets["atlas"]
        if not hasattr(private, "get"):
            raise ValueError()
    except Exception:
        raise helpers["BundleError"]("Configuration: save a valid [atlas] section in Streamlit Secrets.") from None
    digest = setting(private, "sha256").lower().removeprefix("sha256:")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise helpers["BundleError"]("Configuration: sha256 must contain 64 hexadecimal characters.")
    repo = setting(private, "github_repo")
    url = setting(private, "url")
    if not repo and not url:
        raise helpers["BundleError"]("Configuration: set github_repo or url under [atlas].")
    token = setting(private, "github_token")
    tag = setting(private, "github_tag")
    if repo and not tag:
        raise helpers["BundleError"]("Configuration: github_tag is missing.")
    if repo and not token:
        raise helpers["BundleError"]("Configuration: github_token is missing.")
    bundle = load_release(url, digest, repo, tag, token)
    return Path(bundle.name)


try:
    folder = resolve_folder()
except Exception as error:
    # Never print raw exceptions, URLs, authentication headers or secret values.
    if isinstance(error, helpers["BundleError"]):
        message = str(error)
    elif isinstance(error, zipfile.BadZipFile):
        message = "Archive: invalid ZIP or incomplete download."
    elif isinstance(error, TimeoutError):
        message = "Network timeout. Retry the download."
    elif isinstance(error, OSError):
        message = "Network or temporary storage failure. Check host connectivity and disk space."
    else:
        message = "Unexpected loader failure. Check the deployed Python version and release format."
    st.error("Metadata unavailable. " + message)
    st.stop()

os.environ.update(ATLAS_METADATA_ONLY="1", ATLAS_CACHE=str(folder / "atlas_cache"),
                  ATLAS_SAMPLE_METADATA=str(folder / "sample_metadata_final.tsv"))
runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
