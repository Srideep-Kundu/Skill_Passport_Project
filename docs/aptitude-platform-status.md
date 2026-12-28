# Lumina Intel — Intelligent Aptitude Preparation & Assessment Platform Audit & Status

Last Updated: 2026-12-27  
Branch: `fix/playwright-ci-compatibility` (changes intentionally **uncommitted** pending review of this audit)

## 1. Scope & Non-Negotiable Constraints

- Location: `Upskill → Aptitude` with **six internal horizontal tabs**: `Dashboard`, `Practice`, `Mock Tests`, `Arena`, `Analytics`, `Revision` (default: `Dashboard`).
- **Five aptitude categories (90 topics total):** Quantitative Aptitude (27), Logical Reasoning (22), Verbal Ability (15), Data Interpretation (10), Technical Aptitude (16).
- **Explicitly excluded:** Psychometric Practice and personality assessments (actively blocked by `FORBIDDEN_PSYCHOMETRIC_TERMS` in `backend/app/services/aptitude_validator.py`).
- **Frozen invariants preserved:** Matching formula (`0.65 * D + 0.25 * S + 0.10 * V`), `matching_view` isolation, RBAC, REST compatibility, and zero-LLM match explanations are untouched. Additive migration `0034_aptitude_platform` creates 32 `aptitude_*` tables without modifying existing records.
- **API surface:** 43 REST + WebSocket endpoints in [aptitude.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/api/aptitude.py).
- **Optional libraries not installed (kept minimal per `AGENTS.md`):** `sympy=False`, `openpyxl=False`, `pandas=False` (CSV import/preview is implemented without binary `.xlsx` parsing or SymPy CAS).

## 2. Verified Live Question Bank Snapshot (PostgreSQL)

| Metric | Value |
| --- | --- |
| Total questions / Approved questions | **821 / 821** (`by_status: {"approved": 821}`) |
| Initial target | **5,000** (`1,000` per category; **16.4% reached**) |
| Topics covered | **68 / 90** (`22` uncovered topics listed below) |
| Marked `verified_for_proctored` | **655 / 821** |
| IRT-calibrated rows (`irt_difficulty` / `irt_discrimination`) | **0** (all remain `NULL`) |
| Seeded tournaments | **1** |
| Alembic revision | **`0034_aptitude_platform (head)`** |

### Category Coverage

| Category | Approved | Target | Remaining |
| --- | ---: | ---: | ---: |
| Quantitative Aptitude | 452 | 1,000 | 548 |
| Logical Reasoning | 161 | 1,000 | 839 |
| Technical Aptitude | 139 | 1,000 | 861 |
| Verbal Ability | 53 | 1,000 | 947 |
| Data Interpretation | 16 | 1,000 | 984 |

### Difficulty Distribution

| Level | Count |
| --- | ---: |
| 1 — Beginner | 79 |
| 2 — Easy | 200 |
| 3 — Medium | 296 |
| 4 — Hard | 128 |
| 5 — Expert | 118 |

### Source Distribution & Provider Activation

| Source Slug | Type | License | Enabled | Approved Count | Verification Notes |
| --- | --- | --- | :---: | ---: | --- |
| `python-generator` | `python_generator` | Internal / MIT-compatible | Yes | 579 | Offline deterministic generators (`aptitude_generators.py` + `aptitude_generators_extended.py`), zero `eval`. |
| `huggingface-gsm8k` | `dataset` | MIT | Yes | 158 | Live HTTP 200 verified against `datasets-server.huggingface.co` (`7,473` rows); paginated imports persisted (`8` replenishment + `150` extra). |
| `deepmind-math-local` | `python_generator` | Apache-2.0 | Yes | 44 | Local self-hosted arithmetic/algebra adapter. |
| `curated-internal` | `curated` | Internal | Yes | 32 | Hand-verified baseline seed questions. |
| `open-trivia-db` | `external_api` | CC BY-SA 4.0 | Yes | 8 | Live HTTP 200 (`response_code=0`) verified with HTML decoding, attribution metadata, and rate limits. |
| `faculty-author` | `faculty` | Institutional Internal | Yes | 0 | Faculty/Admin creation & CSV import workflow mounted in Faculty Portal. |
| `llm-generator` | `llm_generator` | Internal Generated | No | 0 | Code implemented (`GEMINI_API_KEY` / `GROQ_API_KEY` present in backend container), but source row remains disabled by default; live batch generation has not been executed in this audit. |
| `aptitude-api` | `external_api` | Unverified Community | No | 0 | Live probe returned HTTP 200 on 9 endpoints, **but** `/SimpleInterest` returned a speed/distance question and licensing is unverified. Kept disabled. |
| `quizapi` | `external_api` | QuizAPI Free-Tier Terms | No | 0 | No `APTITUDE_QUIZAPI_KEY` configured. Kept disabled. |

### Uncovered Topics (22 / 90)

- **Data Interpretation (4):** Caselet-Based Interpretation, Mixed Graphical Datasets, Percentage Comparisons, Ratio Comparisons
- **Logical Reasoning (9):** Analytical Reasoning, Cause and Effect, Classification, Linear Seating Arrangements, Logical Deductions, Logical Puzzles, Non-Verbal Reasoning, Pattern Recognition, Statement and Assumption
- **Quantitative Aptitude (2):** Data Sufficiency, Fractions and Decimals
- **Technical Aptitude (2):** C and C++, Software Engineering
- **Verbal Ability (5):** Error Identification, Sentence Completion, Sentence Improvement, Verbal Analogies, Vocabulary

### Seed Idempotency Root Cause (172 vs. 32 Discrepancy)

Previously `seed_aptitude.py` gated generation behind `if existing_count < 160:` before generating a 140-item batch. Run 1 created `32 curated + 140 generated = 172`; Run 2 saw `existing_count >= 160`, skipped the batch, and only checked the 32 curated questions (`32` duplicates). Fixed by always invoking deterministic `generate_balanced_batch(per_category=120, seed=20261227)`:
- Run 1: `created=380, duplicates=66, rejected=0`
- Run 2: `created=0, duplicates=446, rejected=0`

## 3. Company-Style Mock Test Registry

All 10 seeded entries (`Accenture`, `Capgemini`, `Cognizant`, `Deloitte`, `HCLTech`, `IBM`, `Infosys`, `TCS`, `Tech Mahindra`, `Wipro`) remain **`is_verified=false`, `is_enabled=false`** (`pattern_source=null`, `last_verified_at=null`). No speculative exam blueprints were fabricated. Generic company-oriented preparation tests remain available and labeled without claiming equivalence to official recruitment exams.

## 4. Requirement-by-Requirement Completion Matrix

Allowed statuses: `Implemented and tested`, `Implemented but not tested`, `Partially implemented`, `Disabled pending activation`, `Blocked`, `Deferred for legitimate calibration or authorization requirements`.

| Requirement | Status | Evidence & Notes |
| --- | --- | --- |
| 6 internal Aptitude tabs (no sidebar, no Psychometric) | `Implemented and tested` | [AptitudeWorkspace.tsx](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/src/components/aptitude/AptitudeWorkspace.tsx), `AptitudeWorkspace.test.tsx`, [aptitude.spec.ts](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/e2e/aptitude.spec.ts). `FORBIDDEN_PSYCHOMETRIC_TERMS` actively rejects psychometric items. |
| Database schema & fresh/existing migrations (`0034_aptitude_platform`) | `Implemented and tested` | 32 normalized `aptitude_*` tables in [aptitude.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/models/aptitude.py) and [0034_aptitude_platform.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/alembic/versions/0034_aptitude_platform.py). Fresh temporary DB upgrade returned `0034_aptitude_platform (head)` with 32 `aptitude_*` / 126 total tables; existing DB upgraded cleanly with data preserved. |
| Seed idempotency | `Implemented and tested` | Fixed in `seed_aptitude.py` and verified by `test_two_student_arena_matchmaking_elo_incomplete_proctoring_and_seed_idempotency` plus live double-run (`created=0, duplicates=446`). |
| External provider activation — Hugging Face GSM8K & Open Trivia DB | `Implemented and tested` | Enabled in [config.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/core/config.py) and PostgreSQL; live imports verified (`158` GSM8K, `8` OpenTDB). Outage circuit breaker (`3` failures → `circuit_open`) verified via `httpx.ConnectError` mock in `test_external_provider_outage_circuit_breaker_and_source_toggle`. |
| External provider — `aptitude-api` | `Disabled pending activation` | Mis-categorized question detected on `/SimpleInterest` and license unverified. |
| External provider — `quizapi` | `Disabled pending activation` | Missing `APTITUDE_QUIZAPI_KEY` credential; optional supplementary source. |
| LLM question batch generator (`llm-generator`) | `Disabled pending activation` | Pydantic-validated async endpoint and service exist in [aptitude_question_bank_service.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/services/aptitude_question_bank_service.py), but source row is `is_enabled=false` (`0` LLM questions generated/audited live). |
| 5,000-question target bank (90 topics × 5 difficulties) | `Partially implemented` | Live approved count is **821 / 5,000** across **68 / 90** topics and all 5 difficulty tiers (16.4% of target). `Verbal Ability` (`53`) and `Data Interpretation` (`16`) remain sparse and 22 topics have zero approved questions. |
| 6-stage question validation pipeline | `Implemented and tested` | Schema, programmatic answer check (no SymPy installed), duplicate hashing/similarity, anti-psychometric screening, provenance/license check, approval lifecycle in [aptitude_validator.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/services/aptitude_validator.py). |
| Question types: MCQ, multi-select, numerical, true/false | `Implemented and tested` | Implemented across generators, validator, backend scoring, and `AptitudePracticeView.tsx`. |
| Practice module, bookmarks, question reports, keyboard nav, immediate explanations | `Implemented and tested` | Covered by `test_practice_dashboard_tutor_revision_and_analytics` and Playwright E2E `aptitude.spec.ts`. |
| Dashboard, daily challenge, streaks, personalized roadmap, Placement Readiness Index | `Implemented and tested` | Honest insufficient-data empty states; tested in backend pytest, Vitest, and Playwright E2E. |
| Rule-based adaptive difficulty engine | `Implemented and tested` | Proficiency updates and smooth difficulty stepping tested in `test_practice_dashboard_tutor_revision_and_analytics`. |
| IRT calibration (`irt_difficulty`, `irt_discrimination`, `irt_theta`) | `Deferred for legitimate calibration or authorization requirements` | Schema columns exist and remain `NULL` (`0` calibrated rows) pending sufficient empirical response data. |
| Intelligent mistake analysis & SM-2 smart revision | `Implemented and tested` | Deterministic rule classification with confidence labels and SM-2 interval updates verified in backend tests; Revision empty state verified in Playwright E2E. |
| AI Aptitude Tutor (blocked during scored/proctored/Arena) | `Implemented and tested` | Backend guard + deterministic fallback verified in [aptitude_tutor_service.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/services/aptitude_tutor_service.py) and pytest. |
| Mock tests (full-length, sectional, custom, negative marking, autosave, server timer, no pre-submit answer leak, idempotent submit) | `Implemented and tested` | Verified in `test_mock_test_no_leak_idempotency_company_gate_and_verified_score`; timeout/recovery UI not separately executed in Playwright browser E2E. |
| Company-specific mock patterns (10 companies) | `Disabled pending activation` | All 10 seeded rows are `is_verified=false, is_enabled=false`; server rejects attempts to start disabled patterns. |
| Real-time Arena (1v1, ranked Elo matchmaking, daily tournaments, private rooms, blocking, Redis Pub/Sub WS) | `Implemented and tested` | Backend tests cover blocking, rooms, 2-student ranked matchmaking + Elo updates, and tournament registration (`test_arena_blocking_elo_rooms_and_faculty_rbac`, `test_two_student_arena_matchmaking_elo_incomplete_proctoring_and_seed_idempotency`). Multi-browser live WebSocket reconnection E2E not yet automated in Playwright. |
| Verified proctored aptitude evidence hardening | `Implemented and tested` | [aptitude_assessment_service.py](file:///c:/Users/iamni/Desktop/final%20-%20Copy/backend/app/services/aptitude_assessment_service.py) requires `ProctoringSessionStatus.completed`, `ProctoringRiskLevel.low`, approved `verified_for_proctored` question set, idempotent `Evidence` creation; incomplete (`in_progress`) proctoring rejection tested in pytest. |
| Faculty/Admin Question Management UI | `Implemented but not tested` | Mounted in [AcademicianDashboard.tsx](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/src/pages/AcademicianDashboard.tsx) (`aptitude_bank` tab) with live stats, source toggles, LLM generator UI, CSV preview/import (no `.xlsx`/`openpyxl`), reports, version history, and company pattern toggle. RBAC API tested in pytest; Faculty UI tab not yet covered by a Playwright E2E spec. |
| Recruiter Portal verified aptitude integration | `Implemented and tested` | Consent-gated [RecruiterVerifiedAptitudePanel.tsx](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/src/components/recruiter/RecruiterVerifiedAptitudePanel.tsx) mounted across all 5 Insights views in [RecruiterDashboard.tsx](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/src/pages/RecruiterDashboard.tsx) without altering frozen matching weights. Student `403` and unauthenticated `401` tested in pytest; browser panel lookup tested in Playwright E2E. Note: existing underlying recruiter demo panels (`RecruiterEvidenceGraph`, `RecruiterTalentDiscovery`, etc.) still render their pre-existing static demo arrays; real aptitude data is served exclusively through the consent-gated lookup panel. |
| Notification integration | `Partially implemented` | Wired with deduplication for 4 events: Arena challenge invite (`aptitude_arena_service.py:136`), Arena challenge accept (`arena-accepted:{match.id}`), Arena match completion (`arena-done:{match.id}:{student_id}`), and verified assessment completion (`apt-verified:{id}`). Scheduled reminders for daily challenges, revision queue, mock tests, tournament schedules/results, and preparation milestones are **not** yet automated. |
| Security (JWT auth, RBAC, 401/403, pre-submit answer hiding, anti-blocking, no PII to LLM) | `Implemented and tested` | Verified via `test_aptitude_platform.py`, `test_token_purpose_security.py`, and full security regression suite. |
| Light/dark mode & mobile responsiveness (`390x844`) | `Implemented and tested` | Theme toggle and mobile viewport assertions verified in [aptitude.spec.ts](file:///c:/Users/iamni/Desktop/final%20-%20Copy/frontend/e2e/aptitude.spec.ts). |
| Comprehensive multi-account browser E2E suite | `Partially implemented` | Playwright runs **3 specs** (auth + student 6 tabs/practice/mock/arena/analytics/revision/theme/mobile + recruiter consent-gated lookup). Not yet automated in Playwright: Faculty tab interaction, live 2-browser WebSocket Arena match + reconnection, mock test timeout autosubmit/reload recovery. |

## 5. Verification Summary

| Check | Result |
| --- | --- |
| Backend Ruff (`ruff check backend`) | **0 errors** (`All checks passed!`) |
| Backend Mypy (`mypy app`) | **0 errors** (`119 source files`) |
| Backend Pytest (full suite) | **348 passed, 2 warnings** (`124.57s`) |
| Fresh-DB Alembic migration (`0034_aptitude_platform`) | **PASS** (`32` `aptitude_*` / `126` total tables; temp DB dropped) |
| Frontend ESLint | **0 errors, 0 warnings** |
| Frontend TypeScript (`tsc -b --noEmit`) | **0 errors** |
| Frontend Vitest | **35 files / 101 passed** (`13.96s`) |
| Frontend production build (`vite build`) | **PASS** (`3.46s`) |
| Playwright E2E | **3 passed** (`6.3s`) |
| Docker Compose rebuild & health | **PASS** (`backend` healthy `/ready` HTTP 200 `{"status":"ready"}`, `frontend` HTTP 200, `postgres` healthy, `redis` healthy, `migrate` Exited 0, `worker` running) |

## 6. Remaining Limitations & Open Follow-Ups

1. **Question bank volume (821 / 5,000):** Need continued generation/import (especially `Verbal Ability`, `Data Interpretation`, and the 22 uncovered topics) and faculty review to reach 5,000 approved items.
2. **External provider & company-pattern governance:** `aptitude-api` (mis-categorized `/SimpleInterest` item, unverified license), `quizapi` (no key), `llm-generator` (source row disabled), and all 10 company patterns remain disabled pending verification/authorization.
3. **Excel (`.xlsx`) import:** Only CSV preview/import is implemented; `openpyxl`/`pandas` are intentionally not installed.
4. **Notification triggers:** Daily challenge, revision queue, mock test, tournament schedule/result, and milestone reminders are not yet scheduled.
5. **Pre-existing recruiter Insights static demo views:** Existing recruiter demo components remain unchanged; live verified aptitude evidence is presented via the consent-gated `RecruiterVerifiedAptitudePanel` rather than blended into static demo arrays.
6. **Playwright browser coverage depth:** Multi-browser real-time Arena WebSocket match/reconnection, mock-test timeout autosubmit recovery, and Faculty `AptitudeQuestionManagement` browser flows are covered partially by backend tests or not yet automated in Playwright.
7. **Git status:** All Aptitude edits remain intentionally **uncommitted and unpushed** on branch `fix/playwright-ci-compatibility` pending user review of this audit.

## 7. Competitive Question Quality Upgrade (2026-12-27)

- **7-factor difficulty classifier (`aptitude_difficulty.py`):** Evaluates reasoning steps, distinct concepts, math/tech/verbal complexity, logical dependencies, distractor strength, interpretation load, and estimated solving time — never raw numerical magnitude alone. Empirical recalibration hook activates only after `>= 20` real student responses.
- **Competitive generators added:** `aptitude_generators_competitive.py` (multi-stage profit/markup/faulty-weight, variable work departure, delayed pipe leak, Bayes theorem, repeated dilution, gap/restricted P&C, 3-yr CI-SI reverse solve, staggered relative speed, recurring decimals, Vieta algebra, inscribed mensuration, modular cyclicity, logarithms, Data Sufficiency, constraint-solved linear/circular seating & scheduling puzzles verified by `itertools.permutations`, faulty clocks, 3-set Venn, multi-chart/caselet/CAGR DI), `aptitude_generators_expert.py` (FIFO/LRU page-fault traces, SJF/FCFS CPU scheduling, SQL `HAVING` traces, C pointer-stride loops, hash linear probing, two-urn Bayes, graph complexity, pie-share shift & incomplete-table DI), and `aptitude_verbal_tech_bank.py` (CAT/GRE/NQT-benchmark Verbal + code-output Technical items).
- **External provider screening (`aptitude_providers.py`):** Screens every imported external item for placement relevance, explanation quality, and license eligibility; rejects elementary trivia (`open-trivia-db` weak items archived) and caps `huggingface-gsm8k` strictly as supplementary foundational content.
- **LLM prompt upgraded (`v2-competitive`):** Demands multi-step reasoning, realistic mistake-based distractors, `alternative_methods`, `shortcut_methods`, `concept_tags`, and `difficulty_justification` (all routed to `pending_review`).
- **Assessment defaults:** Adaptive difficulty default raised from `2` (Easy) to **`3` (Medium)**; ranked Arena (`difficulty=None`) draws from competitive pool (`difficulty >= 3`); full-range Mock Tests sample toward `5% D1 / 10% D2 / 35% D3 / 35% D4 / 15% D5`.
- **Before → After Live PostgreSQL Bank:**
  - Approved: **`1,014` → `5,854`** (`373` archived; zero rows deleted, attempted history preserved)
  - Topics covered: **`68 / 90` → `90 / 90` (`100%`)**
  - Difficulty distribution: D1 `9.9% → 4.1%` (`241`), D2 `25.0% → 10.4%` (`609`), D3 `33.3% → 36.6%` (`2,145`), D4 `16.7% → 43.4%` (`2,538`), D5 `15.1% → 5.5%` (`321`); **Medium+Hard+Expert: `65.1% → 85.5%`**
  - Category approved counts: Quant `2,241` (`27/27`), Logic `1,425` (`22/22`), DI `1,173` (`10/10`, min `92`/topic), Technical `961` (`16/16`), Verbal `54` (`15/15`).
  - Remaining calibration/volume notes: **D5 Expert** (`5.5%` vs `15%` target) is currently concentrated in `Linear Seating Arrangements` (`320`) and `Logical Deductions` (`1`), while several hard multi-step Quant/DI/Tech items scored `70–83` (D4). **Verbal Ability** (`54`) remains sparse pending authorized `llm-generator` v2 batch execution (deliberately not padded with repetitive noun-swapped templates).
