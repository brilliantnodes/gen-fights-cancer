# Gen Fights Cancer

A GenLayer Intelligent Contract that checks whether a breast screening category (BI-RADS) fits the findings the reader
wrote down, and sends every doubt to another human reader.

**Research record on public, historical cases. Not medical advice, not a medical device, not for clinical use.**

- Fixed rules from the BI-RADS Atlas run in code on every node; a rule hit goes straight to a human.
- Otherwise each validator's own Artificial Intelligence Agent judges the case on its own; only full agreement on
  "consistent" closes it. A split network leaves the case open, and it is escalated to a human after 60 minutes.
- No images, no free text, no dates: a case is BI-RADS vocabulary codes only.
- Demo data: CBIS-DDSM (CC BY 3.0). The held-out set is the official CBIS-DDSM test split (412 findings), frozen
  before any validator run (data/heldout-manifest.json).

Build log and results: coming with the back-test.

## Run the tests

    python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m pytest -q
