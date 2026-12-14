# Gen Fights Cancer v0.4: pre-registered held-out back-test

Written and committed **before** the v0.4 run starts. The run tag is `record-heldout-412-v04`; it is never resumed or repeated under that tag, and whatever it produces is published.

## Not a blind test

v0.4 was written after the v0.3 held-out results were seen and after an independent audit that read them (14 Dec 2026). The held-out set is therefore no longer untouched for these changes. v0.4 shows whether the corrected protocol behaves as described. It is not an unbiased estimate of performance. Both runs are published side by side.

| Change in v0.4 | Source |
| --- | --- |
| Only registered operators submit and review | audit (contract safety) |
| Review only within 20 minutes of submission. After that, only escalation to a human. The runner sends each review transaction once and never retries one that reached the chain | audit: in v0.3, 18 cases from 3 split transactions were retried until accepted |
| A pathology result recorded before arbitration blocks arbitration | audit (arbiter must not see the result) |
| Validators no longer see the reader's category: they give the range the findings support, and code compares | audit (anchoring) |
| Over-call only when the range stops at routine screening (2). A biopsy category on findings whose range stops at 3 is consistent (A_C3), because category 3 needs work-up facts that codes cannot show | audit, after seeing 11 of 30 v0.3 over-calls were cancers |
| R8 not for amorphous in a diffuse distribution. R9/R10 not for benign forms. COARSE off the benign list. R11 includes category 3 | audit (BI-RADS 5th edition lexicon), cases found in the data |
| Prompt uses 5th-edition words for CBIS-DDSM's older terms. No breast density | audit |
| The CC and MLO views of a finding are merged (union of descriptors, highest category, malignant if any view says so) | audit: v0.3 kept the first view only |

## Code

`contracts/gen_fights_cancer.py` sha256 `753beeb67ae66bb7cfc919f11a4bd79c1aacb1769dfe3934a2345ad487663727` (gen-fights-cancer v0.4, rules v0.2). The run deploys exactly this file. A 24-case development pilot on this code (tag `pilot4-dev-24`, 14 Dec 14:48 UTC) accepted all 4 review transactions. Its votes show acceptance by majority, not unanimity (for example 3 agree, 1 disagree, 1 idle).

## Data

Same 412 findings as v0.3: the official CBIS-DDSM test split (`data/heldout-manifest.json`), views merged by `tools/cases.py load()`.
- 164 malignant, 187 benign, 61 benign without callback (not biopsied; reported separately).
- 387 checked (category 1 to 5), 25 not checked (category 0 or 6).
- 11 cancers filed at category 1 to 3. The fixed rules alone flag 9 of them.
- The rules flag 22 benign findings.

## Protocol

See the docstring of `tools/live4.py`. In short:
- The owner submits the findings the rules settle.
- Each of two operator lanes submits up to 6 findings that need validators, then sends one review transaction.
- A transaction that is not accepted is never sent again. Its cases stay OPEN and are escalated to a human after the 20-minute window.
- Then the published pathology labels are recorded.
- Every transaction hash, status and validator vote is logged.

## Measures

The definitions are the same as in v0.3's pre-registered `eval/backtest.py` (commit 58b6d2a). A finding is **flagged** when its final outcome is UNDER_CALL, OVER_CALL, CANNOT_JUDGE or NO_CONSENSUS, whether that comes from a rule or from validators.

**Primary**, each for (a) a rules-only policy and (b) the full network:
- (a) The rules-only policy flags a case when a rule hits and closes every other checked case.
- (b) The full network is rules first, then validators.

1. Cancers filed at category 1 to 3 that are flagged, out of all such cancers.
2. Benign findings flagged (false alarms), out of all benign findings, with and without callback.
3. Checked cases closed without a human, out of 387.

**Secondary:**
- Over-call flags, and how many were on cancers.
- CANNOT_JUDGE count.
- Review transactions not accepted, and the cases in them.
- Escalations.
- Benign without callback reported apart from biopsied benign.
- Validator votes per accepted transaction.
- Agreement is reported as GenLayer accepts it: by validator majority.

All numbers are read back from the contract by `tools/readback.py`. Nothing is excluded after the run. Any deviation from this protocol is listed in the results.
