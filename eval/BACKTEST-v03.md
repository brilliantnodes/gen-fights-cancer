# Gen Fights Cancer: held-out back-test, gen-fights-cancer v0.3 (rules v0.1, 14 Dec 2026)

Contract [0x36826D004e4B7949670f935CaDfE921a02C34a84](https://explorer-studio.genlayer.com/address/0x36826D004e4B7949670f935CaDfE921a02C34a84) on GenLayer Studio, code sha256 `4dc3b5ceebec03c5`. Run 2026-12-14 12:05:00 to 2026-12-14 14:22:50 UTC. Read back from the contract by tools/readback.py.

Held-out set: the official CBIS-DDSM test split, 412 findings (164 cancers, 187 benign after biopsy, 61 benign without callback, which were not biopsied). 25 findings at category 0 or 6 are not checked.

**Correction (independent audit, 14 Dec 2026).** In this run 3 review transactions were not accepted (UNDETERMINED) and the runner reviewed their 18 cases again until they were accepted. The stated method sends such cases to a human, so the main column counts them as no consensus. The false-alarm measure is the one set before the run (any flag on a benign finding); a narrower measure first published after the run has been withdrawn. This run kept only the first view of each finding (CC or MLO); 12 findings have views that disagree on category or pathology. v0.4 fixes all of these.

| Measure | Rules-only policy | Full network | Full network as recorded on chain |
| --- | --- | --- | --- |
| Cancers filed at category 1 to 3 that were flagged | 10 of 13 | 10 of 13 | 10 of 13 |
| Benign findings flagged (false alarms) | 20 of 248 | 58 of 248 | 48 of 248 |
| ... of which benign after biopsy | 11 of 187 | 38 of 187 | 33 of 187 |
| ... of which benign without callback | 9 of 61 | 20 of 61 | 15 of 61 |
| Checked cases closed without a human | 357 of 387 | 303 of 387 | 316 of 387 |
| Category 4 or 5 reports flagged as too high | 0 of 272 | 26 of 272 | 30 of 272 |
| ... of which were cancers | 0 | 9 | 11 |
| Cannot judge | 0 | 10 | 11 |
| No consensus (sent to a human) | 0 | 18 | 0 |

Validator-decided cases: 357. Review transactions not accepted: 3 (18 cases). Cases escalated to a human after the review window: 0. GenLayer accepts a transaction on a majority of validator votes; votes in the accepted review transactions (each line: how many transactions had that vote): 3 agree, 2 idle: 27; 3 agree, 1 disagree, 1 idle: 11; 3 agree, 1 disagree, 1 timeout: 10; 3 agree, 1 timeout, 1 idle: 8; 3 agree, 2 disagree: 6; 3 agree, 2 timeout: 6.

Outcomes: CANNOT_JUDGE 10, CONSISTENT 303, NOT_CHECKED 25, NO_CONSENSUS 18, OVER_CALL 26, UNDER_CALL 30.

## Every cancer filed at category 1 to 3

| Case | Category | Findings | Rules | Final | Result |
| --- | --- | --- | --- | --- | --- |
| GFC-000059 | 3 | pleomorphic, punctate, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000066 | 3 | fine linear branching, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000081 | 2 | irregular, ill defined | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000131 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000159 | 3 | amorphous, segmental | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000201 | 3 | punctate, clustered | NONE | CONSISTENT | malignant |
| GFC-000238 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000256 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000264 | 3 | lobulated, circumscribed, ill defined, obscured | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000276 | 3 | irregular, ill defined, spiculated | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000316 | 1 | irregular, ill defined, obscured | UNDER_CALL | UNDER_CALL | malignant |
| GFC-000346 | 3 | punctate, clustered | NONE | CONSISTENT | malignant |
| GFC-000378 | 3 | punctate, clustered | NONE | CONSISTENT | malignant |

## Every benign finding sent to a human

| Case | Category | Findings | Rules | Final | Result |
| --- | --- | --- | --- | --- | --- |
| GFC-000002 | 2 | punctate | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000003 | 4 | architectural distortion, spiculated | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000004 | 3 | oval, circumscribed, obscured | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000006 | 4 | amorphous, segmental | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000031 | 4 | lobulated, obscured | NONE | CANNOT_JUDGE | benign |
| GFC-000037 | 4 | oval, circumscribed | NONE | OVER_CALL | benign |
| GFC-000065 | 2 | round and regular | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000068 | 2 | coarse | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000069 | 4 | round, obscured | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000070 | 2 | coarse, lucent center | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000071 | 3 | focal asymmetric density | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000074 | 3 | irregular, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000076 | 4 | oval, circumscribed | NONE | OVER_CALL | benign |
| GFC-000083 | 4 | lobulated, obscured | NONE | OVER_CALL | benign |
| GFC-000089 | 4 | lobulated, circumscribed | NONE | OVER_CALL | benign |
| GFC-000091 | 4 | lobulated, circumscribed | NONE | OVER_CALL | benign |
| GFC-000096 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000100 | 2 | amorphous, segmental | UNDER_CALL | UNDER_CALL | benign |
| GFC-000103 | 4 | oval, circumscribed | NONE | OVER_CALL | benign |
| GFC-000118 | 3 | oval, circumscribed, microlobulated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000119 | 2 | coarse, pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000127 | 4 | round, circumscribed | NONE | OVER_CALL | benign |
| GFC-000156 | 3 | lobulated, ill defined | UNDER_CALL | UNDER_CALL | benign |
| GFC-000169 | 2 | round and regular | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000171 | 4 | irregular, ill defined | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000173 | 4 | amorphous, clustered | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000174 | 4 | lobulated, circumscribed | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000175 | 3 | oval, ill defined | UNDER_CALL | UNDER_CALL | benign |
| GFC-000180 | 4 | oval, circumscribed, obscured | NONE | OVER_CALL | benign |
| GFC-000190 | 4 | punctate, clustered | NONE | OVER_CALL | benign |
| GFC-000192 | 2 | punctate, segmental | UNDER_CALL | UNDER_CALL | benign |
| GFC-000194 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000204 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000219 | 4 | lobulated, circumscribed, obscured | NONE | OVER_CALL | benign |
| GFC-000220 | 3 | asymmetric breast tissue | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000222 | 3 | round, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000243 | 2 | architectural distortion, spiculated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000248 | 4 | lobulated, circumscribed | NONE | OVER_CALL | benign |
| GFC-000249 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000257 | 3 | oval, microlobulated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000262 | 4 | oval, circumscribed, ill defined, obscured | NONE | CANNOT_JUDGE | benign |
| GFC-000267 | 3 | architectural distortion | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000280 | 4 | oval, circumscribed | NONE | OVER_CALL | benign |
| GFC-000299 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000323 | 4 | oval, circumscribed, ill defined, obscured | NONE | CANNOT_JUDGE | benign |
| GFC-000325 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000338 | 2 | architectural distortion | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000341 | 2 | punctate | NONE | CANNOT_JUDGE | benign_without_callback |
| GFC-000354 | 3 | irregular, spiculated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000356 | 4 | lobulated, circumscribed | NONE | OVER_CALL | benign |
| GFC-000361 | 4 | round, circumscribed | NONE | OVER_CALL | benign |
| GFC-000364 | 3 | oval, microlobulated | UNDER_CALL | UNDER_CALL | benign_without_callback |
| GFC-000375 | 3 | amorphous, clustered | UNDER_CALL | UNDER_CALL | benign |
| GFC-000389 | 4 | oval, obscured | NONE | OVER_CALL | benign |
| GFC-000396 | 4 | lobulated, circumscribed | NONE | OVER_CALL | benign |
| GFC-000397 | 3 | architectural distortion, irregular, spiculated | UNDER_CALL | UNDER_CALL | benign |
| GFC-000405 | 4 | lobulated, obscured | NONE | OVER_CALL | benign |
| GFC-000411 | 2 | linear | UNDER_CALL | UNDER_CALL | benign_without_callback |

## Cases from review transactions that were not accepted, then retried

| Case | Category | Findings | Rules | Final | Result |
| --- | --- | --- | --- | --- | --- |
| GFC-000001 | 4 | punctate, clustered | NONE | NO_CONSENSUS (retried) | malignant |
| GFC-000002 | 2 | punctate | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000003 | 4 | architectural distortion, spiculated | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000004 | 3 | oval, circumscribed, obscured | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000005 | 5 | irregular, spiculated | NONE | NO_CONSENSUS (retried) | malignant |
| GFC-000006 | 4 | amorphous, segmental | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000065 | 2 | round and regular | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000067 | 4 | pleomorphic, clustered | NONE | NO_CONSENSUS (retried) | malignant |
| GFC-000068 | 2 | coarse | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000069 | 4 | round, obscured | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000070 | 2 | coarse, lucent center | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000071 | 3 | focal asymmetric density | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000169 | 2 | round and regular | NONE | NO_CONSENSUS (retried) | benign_without_callback |
| GFC-000171 | 4 | irregular, ill defined | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000172 | 4 | oval, circumscribed | NONE | NO_CONSENSUS (retried) | malignant |
| GFC-000173 | 4 | amorphous, clustered | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000174 | 4 | lobulated, circumscribed | NONE | NO_CONSENSUS (retried) | benign |
| GFC-000176 | 4 | fine linear branching, linear | NONE | NO_CONSENSUS (retried) | malignant |
