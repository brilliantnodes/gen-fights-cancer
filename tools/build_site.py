#!/usr/bin/env python3
"""Write the static pages in docs/ from tools/site/*.body.html with one shared header and footer.

    python3 tools/build_site.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "site"))
from layout import FOOT, head  # noqa: E402

PAGES = {"index.html": "Gen Fights Cancer: does the category fit the findings?", "results.html": "Gen Fights Cancer: held-out back-test",
         "method.html": "Gen Fights Cancer: method", "data.html": "Gen Fights Cancer: data"}

for page, title in PAGES.items():
    body = (ROOT / "tools" / "site" / page.replace(".html", ".body.html")).read_text()
    html, _, script = body.partition("<!--script-->")
    out = head(page, title) + html + FOOT + script + "</body></html>\n"
    assert "not for clinical use" in out and "Built by Brilliant Nodes on GenLayer" in out
    (ROOT / "docs" / page).write_text(out)
    print("wrote docs/" + page)
