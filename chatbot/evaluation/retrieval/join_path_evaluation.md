# Join-Path Evaluation (15 documented cases)

Strict success: all required relationship chunks (from `expected_relationships`) retrieved within top-20 **and** their documented join predicates present in the retrieved chunk text. Candidate pool 160 for root-cause probes.

| Mode | Strict success | Rate |
|---|---:|---:|
| baseline | 2/15 | 13.3% |
| qi | 4/15 | 26.7% |

## Root causes

| Case | Mapped JP | Baseline | QI |
|---|---|---|---|
| Q-019 | JP-01, JP-04 | rank_failure: ['CHUNK-FK-07@pool90', 'CHUNK-IR-11@pool30', 'CHUNK-IR-14@pool56'] beyond top-20 | qi_gate: ambiguity clarification, no retrieval by design |
| Q-020 | - | rank_failure: ['CHUNK-IR-03@pool137'] beyond top-20 | candidate_missing: ['CHUNK-IR-11'] not in candidate pool (probed to depth 160) |
| Q-021 | JP-02 | rank_failure: ['CHUNK-FK-07@pool61'] beyond top-20 | rank_failure: ['CHUNK-FK-07@pool39'] beyond top-20 |
| Q-023 | JP-07 | candidate_missing: ['CHUNK-FK-04'] not in candidate pool (probed to depth 160) | candidate_missing: ['CHUNK-FK-04'] not in candidate pool (probed to depth 160) |
| Q-024 | JP-06 | rank_failure: ['CHUNK-FK-14@pool108', 'CHUNK-FK-15@pool141', 'CHUNK-FK-16@pool50'] beyond top-20 | rank_failure: ['CHUNK-FK-15@pool7'] beyond top-20 |
| Q-025 | - | rank_failure: ['CHUNK-IR-11@pool105', 'CHUNK-IR-12@pool97', 'CHUNK-IR-13@pool74'] beyond top-20 | rank_failure: ['CHUNK-IR-11@pool108', 'CHUNK-IR-12@pool100', 'CHUNK-IR-13@pool79'] beyond top-20 |
| Q-026 | - | rank_failure: ['CHUNK-IR-16@pool47', 'CHUNK-FK-08@pool75', 'CHUNK-FK-09@pool76'] beyond top-20 | rank_failure: ['CHUNK-IR-16@pool27', 'CHUNK-FK-08@pool81', 'CHUNK-FK-09@pool82'] beyond top-20 |
| Q-027 | JP-03 | rank_failure: ['CHUNK-FK-09@pool23', 'CHUNK-FK-10@pool55'] beyond top-20 | qi_gate: ambiguity clarification, no retrieval by design |
| Q-028 | JP-01 | rank_failure: ['CHUNK-FK-07@pool53'] beyond top-20 | rank_failure: ['CHUNK-FK-07@pool36'] beyond top-20 |
| Q-029 | JP-08 | OK | rank_failure: ['CHUNK-FK-11@pool55'] beyond top-20 |
| Q-030 | JP-04 | rank_failure: ['CHUNK-IR-14@pool23', 'CHUNK-IR-01@pool21'] beyond top-20 | OK |
| Q-031 | - | rank_failure: ['CHUNK-IR-07@pool22'] beyond top-20 | OK |
| Q-032 | JP-07 | OK | OK |
| Q-033 | - | rank_failure: ['CHUNK-FK-08@pool47', 'CHUNK-IR-11@pool49', 'CHUNK-IR-12@pool75'] beyond top-20 | rank_failure: ['CHUNK-FK-08@pool54', 'CHUNK-IR-11@pool29', 'CHUNK-IR-12@pool80'] beyond top-20 |
| Q-034 | JP-04 | rank_failure: ['CHUNK-IR-01@pool31', 'CHUNK-IR-14@pool79'] beyond top-20 | OK |

## Baseline root-cause counts

- candidate_missing: 1
- rank_failure: 12
- success: 2

## QI root-cause counts

- candidate_missing: 2
- qi_gate: 2
- rank_failure: 7
- success: 4
