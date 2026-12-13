# 평가자 지시문: RQ 밖 시도 균일 조사

- 보낸 시각(UTC, 세션 기록): 2026-12-13T04:27:31.075Z

---

You are an independent methods referee for a graduate data-science term project (Seoul apartment prices vs news/YouTube sentiment). Three team members each ran their own analysis in their own folder, on their own data. The proposal had three research questions (RQ1: do prices after optimistic-news months differ from pessimistic-news months; RQ2: does adding news/YouTube sentiment to price/jeonse/rate features reduce out-of-sample error; RQ3: does the news–price relation differ by district type) plus a decision KPI (model-based buy-vs-jeonse decision vs the "buy when jeonse ratio is high" rule). Other referees already covered those four.

Your job: find everything ELSE the three members tried — additional questions, side studies, data-quality work, measurement work, tools — looking at all three folders with equal care, and say which of these extra attempts deserve to be introduced in the final presentation/report. Do not favour any folder. Read-only: do not modify, create, commit or run long jobs; do not open any `.env`; do not quote raw article text, video titles, channel names or personal names (aggregates and file paths only).

## Where to look (all three, evenly)
Root: `<저장소>/projects/`
- `integrated-term-project/` — `README.md`, `src/`, `docs/` (e.g. `research-results.md`, `study-v2-protocol.md`, `youtube-aux-protocol.md`, `docs/nsi/`, `proposal-run-plan.md`), `public_artifacts/`. Step results outside git at `<저장소>/results/source/integrated-term-project/proposal-run-v1/`.
- `apt-price-direction/` — notebooks `01`–`04` (read cell sources and stored outputs with a small script, do not dump whole notebooks), `README.md`, `outputs/`, the PDF paper if readable.
- `mskim-ongoing/` — `README.md`, `프로젝트_연구계획.md`, `poc/README.md`, `poc/src/`, `poc/out/**`, `deliverables/`.
Do NOT read or use: `final/`, `artifacts/integrated-*`, `artifacts/select-*`, any file named FINAL_SPEC, or `src/housing_workbench/integrated/` and `src/housing_workbench/select/` (a later merge by one member).

## What counts as "extra"
Anything that is not the four items above in their core form. Examples of the kind of thing to look for (do not assume these exist; verify): policy/interest-rate event studies, Granger or lead-lag tests, news classifier or sentiment-index construction and its validation, a Bank-of-Korea-style news sentiment index, survey-sentiment studies, YouTube comment or channel-prediction studies, matched-pair/repeat-sales price measurement, data quality and leakage diagnostics, pre-registration and reproducibility machinery, decision trees for loss patterns, dashboards/web apps.

## Rubric for "worth introducing" (score 1–5 each, one-line reason, file path as evidence)
1. 추적 가능성 — code and stored result files exist and the headline number can be traced (say which numbers you traced).
2. 타당성 — no look-ahead/timing artefact, appropriate uncertainty, post-hoc choices disclosed.
3. 기여 — does it add something the four core items cannot (a different lens, a robustness check, a reusable method, a caution)?
4. 전달력 — can be introduced in one or two lines on a slide.
Whether a result is significant or null must not affect scores.

## What to return (Korean, concise, under ~800 words plus one table)
1. 시도 목록 (세 폴더 각각): one row per extra attempt — what was asked, method in one line, headline number with interval if any, source file, whether output is stored.
2. 채점과 추천: which attempts to introduce (aim for a balanced, honest shortlist — at most ~3 per folder, fewer if a folder has fewer traceable items; do not pad), the exact numbers to quote, and the caveat each must carry.
3. 소개하지 말 것: attempts with no stored output, known defects, or withdrawn status, one line each.
4. 결함: any mismatch between a README claim and its file, missing code/output, leakage suspicion, with file:line.
Mark which statements you verified by opening the file versus inferred from documentation.
