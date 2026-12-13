# 평가자 지시문: KPI 후보 균일 평가

- 보낸 시각(UTC, 세션 기록): 2026-12-13T04:19:02.344Z

---

You are an independent methods referee for a graduate data-science term project (Seoul apartment prices vs news/YouTube sentiment). Three team members each ran their own analysis in their own folder, on their own data. Your job: for ONE question, look at all three folders with equal care and pick the single best piece of analysis to headline the final presentation. Do not favour any folder: judge only by the rubric below. Read-only work: do not modify, create, commit or run long jobs; do not open any `.env`; do not quote raw article text, video titles, channel names or personal names in your answer (aggregates and file paths only).

## The question you are judging: KPI (decision usefulness)
The decision-maker is a newly-wed couple in Seoul choosing between buying now and renting on jeonse for two years then buying. The proposal's KPI: "모델대로 정한 매수·전세 판단이 '전세가율이 높으면 매수'라는 통념 규칙보다 2년 뒤 결과가 좋은가" (buying is better when the realised 2-year price change exceeds the cost difference between buying and jeonse). Candidates include any analysis that evaluates buy-vs-wait decisions or rules against realised outcomes: model vs rule-of-thumb comparisons, comparisons of several buying rules, loss-pattern / warning-signal analyses, break-even cost calculations. Say clearly how far each is from the KPI as posed.

## Where to look (all three, evenly)
Root: `<저장소>/projects/`
- `integrated-term-project/` — code in `src/`, plans and results in `docs/` (e.g. `proposal-run-plan.md`, `research-results.md`), public aggregates in `public_artifacts/`. Its step-by-step result files are outside git at `<저장소>/results/source/integrated-term-project/proposal-run-v1/` (read `*/result.json`; folders like `12_decision`, `12b_rule_comparison`, `10e_expanding`).
- `apt-price-direction/` — notebooks `01`–`04` (read cell sources and stored outputs with a small Python/jq script, not by dumping whole notebooks), `README.md`, `outputs/` (e.g. `outputs/loss_pattern/`).
- `mskim-ongoing/` — `README.md`, `프로젝트_연구계획.md`, `poc/` (code and `poc/out/**` result CSVs/markdown), `deliverables/`.
Do NOT read or use: `final/`, anything under `artifacts/integrated-*`, or any file named FINAL_SPEC — those are a later merge by one member and must not influence you. Start from each folder's README and result files, then open the code that produced the candidate results to check how they were computed.

## Rubric (fixed before you look; score each candidate 1–5 per line with a one-line reason and a file path as evidence)
1. 질문 적합성 — does it compare decisions/rules on realised 2-year outcomes net of the buy-vs-jeonse cost, or how far is the reframing?
2. 독립 시험 수 — effective number of independent decision periods and market regimes covered (how many downturns; overlapping 2-year windows count less; districts within a month are not independent).
3. 타당성 — rules use only information available at purchase time; rules/thresholds not built from the same outcomes they are scored on (in-sample rule discovery); cost definition applied symmetrically to both options (taxes, fees, interest); sound price measure.
4. 사전 지정 — were rules, thresholds, cost assumptions and evaluation period fixed before seeing results, or chosen after?
5. 불확실성 — intervals/tests appropriate to dependence; sensitivity to cost assumptions reported.
6. 추적 가능성 — code and result files are in the folder and the reported numbers can be traced to a file (say which numbers you actually traced).
7. 전달력 — can be explained on one slide in under a minute, and yields something a couple could act on.
The rubric rewards method quality only. Whether a result favours buying or waiting, or agrees with anyone's expectation, must not affect scores.

## What to return (Korean, concise, under ~700 words plus tables)
1. 후보 목록: every distinct KPI-relevant analysis you found in each folder (aim to be complete; include ones with no stored output and say so), with the headline numbers and their source file.
2. 채점표: rubric scores per serious candidate.
3. 선정: the one best candidate, and at most one complement from a different folder only if it answers a part the best one cannot. Give the exact numbers to quote (with intervals) and the caveats that must accompany them.
4. 탈락 이유: one line per non-selected candidate.
5. 확인 못 한 것: anything you could not verify, and any defect you found (wrong number in a README vs its file, missing code, leakage suspicion) with file:line.
Mark clearly which statements you verified by opening the file versus inferred.
