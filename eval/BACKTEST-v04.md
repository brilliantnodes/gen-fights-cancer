# Gen Fights Cancer: held-out back-test, gen-fights-cancer v0.4 (rules v0.2, 14 Dec 2026)

Contract [0xB6dEA8C5DdE96e36d24D91c4E8A17EE49Ee80BC3](https://explorer-studio.genlayer.com/address/0xB6dEA8C5DdE96e36d24D91c4E8A17EE49Ee80BC3) on GenLayer Studio, code sha256 `753beeb67ae66bb7`. Run 2026-12-14 14:57:16 to 2026-12-14 17:11:38 UTC. Read back from the contract by tools/readback.py.

Held-out set: the official CBIS-DDSM test split, 412 findings (164 cancers, 187 benign after biopsy, 61 benign without callback, which were not biopsied). 25 findings at category 0 or 6 are not checked.

Pre-registered in eval/PREREGISTRATION-v0.4.md before the run. Not a blind test: v0.4 was written after the v0.3 results and audit.

| Measure | Rules-only policy | Full network |
| --- | --- | --- |
| Cancers filed at category 1 to 3 that were flagged | 9 of 11 | 9 of 11 |
| Benign findings flagged (false alarms) | 22 of 248 | 39 of 248 |
| ... of which benign after biopsy | 11 of 187 | 24 of 187 |
| ... of which benign without callback | 11 of 61 | 15 of 61 |
| Checked cases closed without a human | 356 of 387 | 325 of 387 |
| Category 4 or 5 reports flagged as too high | 0 of 275 | 1 of 275 |
| ... of which were cancers | 0 | 0 |
| Cannot judge | 0 | 12 |
| No consensus (sent to a human) | 0 | 18 |

Validator-decided cases: 338. Review transactions not accepted: 3 (18 cases). Cases escalated to a human after the review window: 18. GenLayer accepts a transaction on a majority of validator votes; votes in the accepted review transactions (each line: how many transactions had that vote): 3 agree, 2 idle: 25; 3 agree, 2 disagree: 14; 3 agree, 1 disagree, 1 idle: 7; 3 agree, 1 disagree, 1 timeout: 6; 3 agree, 1 timeout, 1 idle: 5.

Outcomes: CANNOT_JUDGE 12, CONSISTENT 325, NOT_CHECKED 25, NO_CONSENSUS 18, OVER_CALL 1, UNDER_CALL 31.

## Every cancer filed at category 1 to 3

| Case | Category | Findings | Rules | Final | Result |
| --- | --- | --- | --- | --- | --- |
| GFC-000005 | 3 | pleomorphic, punctate, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000006 | 3 | fine linear branching, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000014 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000018 | 3 | amorphous, segmental | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000027 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000030 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000032 | 3 | lobulated, circumscribed, ill defined, obscured | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000043 | 1 | irregular, ill defined, obscured | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000053 | 3 | amorphous, punctate, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000234 | 3 | punctate, clustered | NONE | CONSISTENT | malignant |
| GFC-000354 | 3 | punctate, clustered | NONE | CONSISTENT | malignant |

## Every benign finding sent to a human

| Case | Category | Findings | Rules | Final | Result |
| --- | --- | --- | --- | --- | --- |
| GFC-000004 | 3 | lobulated, oval, circumscribed, microlobulated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000007 | 3 | irregular, oval, circumscribed, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000008 | 2 | amorphous, segmental | UNDER_CALL | UNDER_CALL | benign |
| GFC-000011 | 3 | oval, circumscribed, ill defined, microlobulated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000012 | 2 | coarse, pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000016 | 3 | oval, ill defined, obscured | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000017 | 3 | lobulated, ill defined | UNDER_CALL | UNDER_CALL | benign |
| GFC-000021 | 3 | oval, circumscribed, ill defined | UNDER_CALL | UNDER_CALL | benign |
| GFC-000023 | 2 | punctate, segmental | UNDER_CALL | UNDER_CALL | benign |
| GFC-000025 | 3 | round, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000028 | 2 | architectural distortion, spiculated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000029 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000031 | 3 | asymmetric breast tissue, oval, ill defined, microlobulated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000035 | 3 | architectural distortion | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000039 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000045 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000048 | 2 | architectural distortion | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000049 | 3 | irregular, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000050 | 3 | oval, microlobulated, obscured | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000052 | 3 | amorphous, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000054 | 3 | architectural distortion, irregular, spiculated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000056 | 2 | linear | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000154 | 4 | amorphous, punctate, clustered | NONE | NO_CONSENSUS | benign |
| GFC-000155 | 4 | pleomorphic, clustered | NONE | NO_CONSENSUS | benign |
| GFC-000156 | 2 | lymph node, circumscribed | NONE | NO_CONSENSUS | benign_without_callback |
| GFC-000164 | 4 | oval, circumscribed, ill defined | NONE | CANNOT_JUDGE | benign |
| GFC-000174 | 4 | lobulated, circumscribed, ill defined, microlobulated | NONE | CANNOT_JUDGE | benign |
| GFC-000227 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000236 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000261 | 4 | irregular, round, ill defined, microlobulated, obscured | NONE | CANNOT_JUDGE | benign |
| GFC-000271 | 4 | amorphous, diffusely scattered | NONE | OVER_CALL | benign |
| GFC-000335 | 4 | oval, circumscribed, ill defined, obscured | NONE | NO_CONSENSUS | benign |
| GFC-000336 | 4 | lobulated, circumscribed | NONE | NO_CONSENSUS | benign |
| GFC-000337 | 4 | oval, obscured | NONE | NO_CONSENSUS | benign |
| GFC-000338 | 4 | architectural distortion, spiculated | NONE | NO_CONSENSUS | benign |
| GFC-000349 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000383 | 4 | irregular, ill defined | NONE | NO_CONSENSUS | benign |
| GFC-000384 | 4 | irregular, ill defined | NONE | NO_CONSENSUS | benign |
| GFC-000386 | 4 | oval, ill defined | NONE | NO_CONSENSUS | benign |
