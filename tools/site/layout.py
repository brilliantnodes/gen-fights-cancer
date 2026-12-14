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
<div class="notice"><div class="wrap"><b>Audit notice, 14 Dec 2026.</b> An independent audit found flaws in the first held-out run (v0.3): split reviews were retried, a false-alarm figure was redefined after the run, and validator acceptance was described as unanimous when GenLayer accepts on a majority. v0.3 is shown corrected; v0.4 fixes the contract and was pre-registered. <a href="results.html">Both runs</a>.</div></div>
<main><div class="wrap">
'''


FOOT = '''</div></main><footer><div class="wrap"><b>Built by Brilliant Nodes on GenLayer.</b> Research record, not for clinical use. Code MIT. Case data: CBIS-DDSM, The Cancer Imaging Archive (CC BY 3.0). No money, no token, no trading.
<a href="https://github.com/brilliantnodes/gen-fights-cancer">Source</a>
<div class="record" id="record-line">The record: one GenLayer contract (address in data/contract.json).</div></div></footer>
<script src="assets/site.js"></script>
'''
