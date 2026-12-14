# Gen Fights Cancer

A GenLayer Intelligent Contract that checks whether a breast screening category (BI-RADS) fits the findings the reader
wrote down, and sends every doubt to another human reader.

**Research record on public, historical cases. Not medical advice, not a medical device, not for clinical use.**

- Fixed rules from the BI-RADS Atlas (5th edition) run in code on every node; a rule hit goes straight to a human.
- Otherwise each validator's own Artificial Intelligence Agent reads the findings **without** the reader's category and
  gives the range of categories they support; code compares. GenLayer accepts a review on a majority of validator
  votes; only an accepted "consistent" closes a case, everything else goes to a human.
- One review attempt: a case can be reviewed only within 20 minutes of submission; after that it can only be
  escalated to a human. Only registered operators submit and review.
- No images, no free text, no dates: a case is BI-RADS vocabulary codes only.
- Demo data: CBIS-DDSM (CC BY 3.0). The held-out set is the official CBIS-DDSM test split (412 findings), frozen
  before any validator run (data/heldout-manifest.json).

## Results

Two held-out runs on GenLayer Studio, read back from their contracts:

- `eval/BACKTEST-v03.md`: the first run (v0.3), **corrected** after an independent audit found that 18 cases from 3
  split review transactions had been retried until accepted, that a false-alarm figure had been redefined after the
  run, and that acceptance had been described as unanimous.
- `eval/BACKTEST-v04.md`: the fixed contract (v0.4), pre-registered in `eval/PREREGISTRATION-v0.4.md` before it ran.
  Not a blind test: v0.4 was written after v0.3's results were seen.

In both runs the validators caught no cancer that the fixed rules missed. Site: `docs/` (GitHub Pages).

## Run the tests

    python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m pytest -q
