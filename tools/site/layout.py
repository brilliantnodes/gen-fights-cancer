# shared header and footer for every page of the Gen Fights Cancer site
NAV = [("index.html", "Cases"), ("results.html", "Back-test"), ("method.html", "Method"), ("data.html", "Data")]
DESC = ("Gen Fights Cancer: a GenLayer Intelligent Contract that checks whether a breast screening category fits the "
        "reader's own findings and sends every doubt to a human. Research record on public cases; not for clinical use.")


def head(page, title):
    nav = "".join(f'<a href="{h}"{" aria-current=\"page\"" if h == page else ""}>{t}</a>' for h, t in NAV)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="description" content="{DESC}">
<link rel="icon" href="favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="assets/site.css"></head><body>
<header class="top"><div class="wrap"><a class="brand" href="index.html">Gen <b>Fights</b> Cancer</a><nav>{nav}</nav></div></header>
<div class="notice"><div class="wrap"><b>Research record. Not medical advice, not a medical device, not for clinical use.</b> Every case here is a public, historical, de-identified finding from the CBIS-DDSM dataset. Talk to a doctor about any screening result.</div></div>
<div class="notice"><div class="wrap"><b>Audit notice, 14 Dec 2026.</b> An independent audit of the v0.3 run found that 3 review transactions where validators split (18 cases) were retried until they were accepted, instead of being sent to a human as the method says. It also found that the false-alarm figure first shown here was redefined after the run; the figure set before the run is 48 of 248 benign findings flagged. The figures below are being corrected, and the held-out set is being re-run on a fixed contract (v0.4). Both runs will be published.</div></div>
<main><div class="wrap">
'''


FOOT = '''</div></main><footer><div class="wrap"><b>Built by Brilliant Nodes on GenLayer.</b> Research record, not for clinical use. Code MIT. Case data: CBIS-DDSM, The Cancer Imaging Archive (CC BY 3.0). No money, no token, no trading.
<a href="https://github.com/brilliantnodes/gen-fights-cancer">Source</a>
<div class="record" id="record-line">The record: one GenLayer contract (address in data/contract.json).</div></div></footer>
<script src="assets/site.js"></script>
'''
