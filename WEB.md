# Metadata-only Atlas Explorer

Use this edition to share an interactive view with authorised colleagues. It needs the complete cell metadata cache, UMAP coordinates and study TSV. The H5AD, expression queries and AnnData downloads stay in the full edition.

## Test on Snellius

Use the same Python 3.12 installation as the full app. From the checkout, run the following with your release directory.

```bash
DATA=/path/to/atlas-data
ATLAS_SNELLIUS_ONDEMAND=1 bash launch_web.sh "$DATA" 8503
```

Use the private OnDemand preview for 8503. Outside Snellius, omit the environment variable and use a browser on the same host or a private tunnel. The launcher binds to loopback. This test ends when the allocation ends.

To measure cold page times and peak process memory on Linux, run the benchmark separately in the same environment.

```bash
.venv/bin/python benchmark_web.py "$DATA"
```

The benchmark runs a Streamlit AppTest session including a 30k and 100k paired UMAP and a second visit to Study Explorer. RSS is cumulative peak process memory. It excludes the browser and other users. Check performance with your real release before inviting colleagues.

## What visitors see

Filters operate on every cached row. Overview, Study Explorer, composition and cross-tabs calculate counts from the matching cohort. Metadata Explorer describes the entire release. In Atlas Analysis, the display limit defaults to 30,000. Raise it to 100,000 or narrow the cohort. At or below the limit, every matching row is selected. Above it, both plots use the same lowest seeded hashes of row IDs. This is reproducible for a fixed cache and DuckDB version. It does not guarantee rare groups appear. Filter to the group of interest or use composition for counts.

The displayed UMAP CSV is a point sample when the display limit applies. Cohort settings and sample counts are separate downloads. The viewer can also export tables, source text and figures. Give access only to people authorised to receive these data.

## Private hosting

The application relies on the host for authentication. Do not expose it on an unauthenticated endpoint. Keep the code and data separate. The following options require institutional approval for the hosting location and recipients. The metadata contains identifiers and potentially sensitive text even without expression.

### Institutional server

Mount a read-only directory containing atlas_cache/cells.parquet, atlas_cache/manifest.json and sample_metadata_final.tsv. Run bash launch_web.sh with that directory and a port behind a private sign-in proxy configured for WebSockets. Use an approved server if data must remain on institutional infrastructure. A site needs a running host, but this can be a small server rather than a reserved HPC node.

### Streamlit Community Cloud

1. Select online.py as the entry point and Python 3.12. Before supplying any secrets, restrict the app to invited users and verify access is denied in a signed-out browser. A public code repository defaults to public app access. If you cannot restrict the app, stop here. Only trusted maintainers should be able to deploy changes.
2. Review all cached columns and TSV contents before bundling. The packer strips the original H5AD path from the manifest. It does not anonymise the records. Create a new file outside Git.

```bash
.venv/bin/python web_bundle.py "$DATA" "$DATA/atlas-web.zip"
```

3. Choose the private GitHub Release option below or store the ZIP on approved private storage that supports time-limited HTTPS downloads. Use a signed URL for the raw ZIP bytes. A portal sign-in page or the full SURFfilesender archive will fail validation. Save the URL and the SHA-256 printed by the packer in the app's private secrets settings.

```toml
[atlas]
url = "REPLACE_WITH_SIGNED_HTTPS_URL"
sha256 = "REPLACE_WITH_64_HEX_DIGEST"
```

4. Check that a signed-out browser is denied and that an invited user can open the app. Only then invite the approved list via Share. See [Streamlit sharing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app).
5. The host fetches the archive on cold start, checks its digest and extracts the three expected files in temporary storage. Allow disk space for both ZIP and extracted copy. Refresh expiring URLs before restarts. Restart the app when changing the dataset. Removing the URL alone does not revoke access to cached records. Manage viewer access on the host and take the app down to remove service access.

Capacity depends on the real data, storage limits, number of concurrent sessions and the selected charts. Queries run one at a time per process with one DuckDB thread and a 320 MB DuckDB memory target. Pandas, Plotly and session data require additional memory.

### Alternative to a signed URL — private GitHub Release

Use this only if GitHub and Streamlit Cloud are approved for the entire metadata bundle.

1. Create a separate private data repository with a README. Keep the existing app repository unchanged. In the data repository, create a release with tag `atlas-v1`, attach exactly `atlas-web.zip` as a release asset and publish the release inside the private repository.
2. Create an expiring fine-grained personal access token for that data repository only. Give Contents read-only access and keep the required Metadata read access.
3. Replace the signed URL configuration in Streamlit App settings → Secrets with one block like this. Substitute your owner, checksum and token.

```toml
[atlas]
github_repo = "OWNER/PanCancer-Atlas-Data"
github_tag = "atlas-v1"
github_token = "REPLACE_IN_STREAMLIT_ONLY"
sha256 = "REPLACE_WITH_64_HEX_DIGEST"
```

4. Save and reboot. Check the expected cell count and signed-out access before inviting colleagues. Never put the token in Git, a URL, a screenshot or chat. Rotate it before expiry. Reboot to clear cached data after changing credentials. For updates, publish a new tag and update both tag and checksum.

If loading fails, verify the repository is private, the release is published, the filename matches exactly, the token is authorised and the checksum belongs to the ZIP. A local mount via ATLAS_WEB_DATA takes precedence over secrets.
