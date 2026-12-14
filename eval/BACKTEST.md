# Gen Fights Cancer: held-out back-test

Contract [0x36826D004e4B7949670f935CaDfE921a02C34a84](https://explorer-studio.genlayer.com/address/0x36826D004e4B7949670f935CaDfE921a02C34a84) on GenLayer Studio, gen-fights-cancer v0.3 (rules v0.1, 14 Dec 2026), code sha256 `4dc3b5ceebec03c5`. Run 2026-12-14 12:05:00 to 2026-12-14 14:22:50 UTC. Read back from the contract by tools/readback.py.

Held-out set: the official CBIS-DDSM test split, 412 findings (164 cancers), frozen before any validator run (data/heldout-manifest.json). 25 findings at category 0 or 6 are not checked.

| Measure | Rules alone | Full network |
| --- | --- | --- |
| Cancers filed at category 1 to 3 that were flagged | 10 of 13 | 10 of 13 |
| Benign findings flagged as under-called or unclear (false alarms) | 20 of 248 | 29 of 248 |
| Category 4 or 5 reports flagged as too high (over-call) | 0 of 272 | 30 of 272 |
| ... of which biopsy was benign (biopsy possibly avoidable) | 0 | 19 |
| ... of which biopsy found cancer (wrong flag) | 0 | 11 |
| Cases closed without a human | 0 | 316 of 387 |

Validator-decided cases: 357 by full agreement, 0 escalated after no agreement. Batches that did not reach agreement and were retried one case at a time: 16.

Outcomes: CANNOT_JUDGE 11, CONSISTENT 316, NOT_CHECKED 25, OVER_CALL 30, UNDER_CALL 30.

## Every cancer filed at category 1 to 3

| Case | Category | Findings | Rules | Final |
| --- | --- | --- | --- | --- |
| GFC-000059 | 3 | pleomorphic, punctate, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000066 | 3 | fine linear branching, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000081 | 2 | irregular, ill defined | UNDER_CALL | UNDER_CALL |
| GFC-000131 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL |
| GFC-000159 | 3 | amorphous, segmental | UNDER_CALL | UNDER_CALL |
| GFC-000201 | 3 | punctate, clustered | NONE | CONSISTENT |
| GFC-000238 | 3 | fine linear branching, linear | UNDER_CALL | UNDER_CALL |
| GFC-000256 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000264 | 3 | lobulated, circumscribed, ill defined, obscured | UNDER_CALL | UNDER_CALL |
| GFC-000276 | 3 | irregular, ill defined, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000316 | 1 | irregular, ill defined, obscured | UNDER_CALL | UNDER_CALL |
| GFC-000346 | 3 | punctate, clustered | NONE | CONSISTENT |
| GFC-000378 | 3 | punctate, clustered | NONE | CONSISTENT |

## Every benign finding sent to a human

| Case | Category | Findings | Rules | Final |
| --- | --- | --- | --- | --- |
| GFC-000002 | 2 | punctate | NONE | CANNOT_JUDGE |
| GFC-000031 | 4 | lobulated, obscured | NONE | CANNOT_JUDGE |
| GFC-000037 | 4 | oval, circumscribed | NONE | OVER_CALL |
| GFC-000069 | 4 | round, obscured | NONE | OVER_CALL |
| GFC-000074 | 3 | irregular, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000076 | 4 | oval, circumscribed | NONE | OVER_CALL |
| GFC-000083 | 4 | lobulated, obscured | NONE | OVER_CALL |
| GFC-000089 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000091 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000096 | 2 | punctate | NONE | CANNOT_JUDGE |
| GFC-000100 | 2 | amorphous, segmental | UNDER_CALL | UNDER_CALL |
| GFC-000103 | 4 | oval, circumscribed | NONE | OVER_CALL |
| GFC-000118 | 3 | oval, circumscribed, microlobulated | UNDER_CALL | UNDER_CALL |
| GFC-000119 | 2 | coarse, pleomorphic, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000127 | 4 | round, circumscribed | NONE | OVER_CALL |
| GFC-000156 | 3 | lobulated, ill defined | UNDER_CALL | UNDER_CALL |
| GFC-000174 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000175 | 3 | oval, ill defined | UNDER_CALL | UNDER_CALL |
| GFC-000180 | 4 | oval, circumscribed, obscured | NONE | OVER_CALL |
| GFC-000190 | 4 | punctate, clustered | NONE | OVER_CALL |
| GFC-000192 | 2 | punctate, segmental | UNDER_CALL | UNDER_CALL |
| GFC-000194 | 2 | punctate | NONE | CANNOT_JUDGE |
| GFC-000204 | 2 | punctate | NONE | CANNOT_JUDGE |
| GFC-000219 | 4 | lobulated, circumscribed, obscured | NONE | OVER_CALL |
| GFC-000220 | 3 | asymmetric breast tissue | NONE | CANNOT_JUDGE |
| GFC-000222 | 3 | round, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000243 | 2 | architectural distortion, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000248 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000249 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000257 | 3 | oval, microlobulated | UNDER_CALL | UNDER_CALL |
| GFC-000262 | 4 | oval, circumscribed, ill defined, obscured | NONE | CANNOT_JUDGE |
| GFC-000267 | 3 | architectural distortion | UNDER_CALL | UNDER_CALL |
| GFC-000280 | 4 | oval, circumscribed | NONE | OVER_CALL |
| GFC-000299 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000323 | 4 | oval, circumscribed, ill defined, obscured | NONE | CANNOT_JUDGE |
| GFC-000325 | 3 | pleomorphic, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000338 | 2 | architectural distortion | UNDER_CALL | UNDER_CALL |
| GFC-000341 | 2 | punctate | NONE | CANNOT_JUDGE |
| GFC-000354 | 3 | irregular, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000356 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000361 | 4 | round, circumscribed | NONE | OVER_CALL |
| GFC-000364 | 3 | oval, microlobulated | UNDER_CALL | UNDER_CALL |
| GFC-000375 | 3 | amorphous, clustered | UNDER_CALL | UNDER_CALL |
| GFC-000389 | 4 | oval, obscured | NONE | OVER_CALL |
| GFC-000396 | 4 | lobulated, circumscribed | NONE | OVER_CALL |
| GFC-000397 | 3 | architectural distortion, irregular, spiculated | UNDER_CALL | UNDER_CALL |
| GFC-000405 | 4 | lobulated, obscured | NONE | OVER_CALL |
| GFC-000411 | 2 | linear | UNDER_CALL | UNDER_CALL |
