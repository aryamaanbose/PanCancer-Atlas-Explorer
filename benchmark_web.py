"""Exercise the metadata edition in a dedicated process on an existing cache."""
import os
import resource
import sys
import time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
os.environ["ATLAS_WEB_DATA"] = str(root)
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(str(Path(__file__).with_name("online.py")), default_timeout=300)
for page, panel in [("Overview", None), ("Study Explorer", None), ("Atlas Analysis", None),
                    ("Atlas Analysis", "100k"), ("Atlas Analysis", "Composition"),
                    ("Atlas Analysis", "Cross-tabs"), ("Metadata Explorer", None),
                    ("Downloads", None), ("Tutorial", None), ("Study Explorer", None)]:
    start = time.monotonic()
    if panel == "100k":
        app.slider(key="shared_limit").set_value(100000)
    elif panel:
        app.segmented_control[1].set_value(panel)
    elif page != "Overview":
        app.segmented_control[0].set_value(page)
    app.run()
    if app.exception or app.error:
        raise RuntimeError(str((app.exception, app.error)))
    print(panel or page, round(time.monotonic()-start, 2), "s | peak RSS",
          round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), "MiB",
          next((c.value for c in app.caption if c.value.startswith("Showing ")), ""), flush=True)
