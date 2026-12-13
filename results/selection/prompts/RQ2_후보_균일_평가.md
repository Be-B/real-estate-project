# 평가자 지시문: RQ2 후보 균일 평가

- 보낸 시각(UTC, 세션 기록): 2026-12-13T04:18:35.450Z

---

You are an independent methods referee for a graduate data-science term project (Seoul apartment prices vs news/YouTube sentiment). Three team members each ran their own analysis in their own folder, on their own data. Your job: for ONE research question, look at all three folders with equal care and pick the single best piece of analysis to headline the final presentation. Do not favour any folder: judge only by the rubric below. Read-only work: do not modify, create, commit or run long jobs; do not open any `.env`; do not quote raw article text, video titles, channel names or personal names in your answer (aggregates and file paths only).

## The question you are judging: RQ2
"가격·전세가율·금리에 뉴스·유튜브 여론을 더하면 표본 밖 예측 오차가 줄어드는가" (the proposal's target is the district-level 24-month-ahead change in price per m²; pre-set criterion: the 95% block-bootstrap interval of the MAE difference, with-sentiment minus without, has an upper bound below 0). A defensible reframing (shorter horizon, direction classification instead of regression, a different price index, survey sentiment instead of news, news-only models) is allowed as a candidate, but say clearly how far it is from the question as posed. Note the difference between "model beats a naive baseline" and "adding sentiment improves a model that already has price/jeonse/rate features" — only the second is RQ2 proper.

## Where to look (all three, evenly)
Root: `<저장소>/projects/`
- `integrated-term-project/` — code in `src/`, plans and results in `docs/` (e.g. `proposal-run-plan.md`, `research-results.md`, `study-v2-protocol.md`, `youtube-aux-protocol.md`, `docs/nsi/`), public aggregates in `public_artifacts/`. Its step-by-step result files are outside git at `<저장소>/results/source/integrated-term-project/proposal-run-v1/` (read `*/result.json`; folders like `10_rq2`, `10b_*`, `10e_expanding`).
- `apt-price-direction/` — notebooks `01`–`04` (read cell sources and stored outputs with a small Python/jq script, not by dumping whole notebooks), `README.md`, `outputs/`.
- `mskim-ongoing/` — `README.md`, `프로젝트_연구계획.md`, `poc/` (code and `poc/out/**` result CSVs/markdown), `deliverables/`.
Do NOT read or use: `final/`, anything under `artifacts/integrated-*`, or any file named FINAL_SPEC — those are a later merge by one member and must not influence you. Start from each folder's README and result files, then open the code that produced the candidate results to check how they were computed.

## Rubric (fixed before you look; score each candidate 1–5 per line with a one-line reason and a file path as evidence)
1. 질문 적합성 — does it measure the incremental value of sentiment over a non-sentiment model out of sample, or how far is the reframing?
2. 독립 시험 수 — effective number of independent test periods (non-overlapping horizons, number of refits/test origins, districts are not independent within a month).
3. 타당성 — no look-ahead or timing artefact (features built with information from the label's own month or later, labels not yet realised at training time, classifier/sentiment model trained on later data, tuning on test), sound target and price measure.
4. 사전 지정 — were horizon, features, models, metric fixed before seeing results (pre-registration, dated plan) or chosen after?
5. 불확실성 — intervals/tests appropriate to dependence, multiple comparisons handled.
6. 추적 가능성 — code and result files are in the folder and the reported numbers can be traced to a file (say which numbers you actually traced).
7. 전달력 — can be explained on one slide in under a minute.
The rubric rewards method quality only. Whether a result is significant, null, or agrees with anyone's expectation must not affect scores.

## What to return (Korean, concise, under ~700 words plus tables)
1. 후보 목록: every distinct RQ2-relevant analysis you found in each folder (aim to be complete; include ones with no stored output and say so), with the headline numbers and their source file.
2. 채점표: rubric scores per serious candidate.
3. 선정: the one best candidate, and at most one complement from a different folder only if it answers a part the best one cannot. Give the exact numbers to quote (with intervals) and the caveats that must accompany them.
4. 탈락 이유: one line per non-selected candidate.
5. 확인 못 한 것: anything you could not verify, and any defect you found (wrong number in a README vs its file, missing code, leakage suspicion) with file:line.
Mark clearly which statements you verified by opening the file versus inferred.
