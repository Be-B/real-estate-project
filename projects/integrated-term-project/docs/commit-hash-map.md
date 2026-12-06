# 커밋 해시 대응표 (2026-12-06 개인정보 정리)

2026-12-06에 개인정보를 지우려고 커밋 이력 전체를 다시 썼습니다(`git filter-repo`). 바꾼 것은 세 가지입니다.

1. 커밋 작성자를 GitHub 비공개 주소(`Be-B`)로 바꿨습니다.
2. 팀원 실명을 팀원A–C로, 직무를 [비공개]로 바꿨습니다(`docs/proposal.txt`, `docs/presentation-guide.md`, `.omx/plans/workbench-plan.md`).
3. 원본 기획안 PDF를 모든 커밋에서 지웠습니다.

코드, 자료, 분석 결과, 계획서 본문과 각 커밋의 날짜는 바뀌지 않았습니다. 그래서 커밋 해시만 모두 바뀌었습니다. 계획서·보고서에 적힌 해시(예: 사전 등록 `3a004b3`, 동결 `22f5ccb`)는 옛 해시입니다. 아래 표에서 새 해시를 찾으면 되고, 날짜로 사전 등록 순서를 확인할 수 있습니다.

| 옛 해시 | 새 해시 | 커밋 제목 |
|---|---|---|
| `4061003` | `86cc50c` | Build Seoul housing research workbench with verified market panel and news pipeline |
| `b54d76b` | `a14c66f` | Keep news volumes in district units and record direction scoring coverage |
| `9fcbdd4` | `6c9e52e` | Resume authenticated exports and collect disjoint news periods in three tabs |
| `b4227ab` | `16538c8` | Limit rolling topic transforms to their validation window |
| `40f80c6` | `b391900` | Carry verified news acquisition provenance into research bundles |
| `b8e587c` | `5ef4c8a` | Validate news identity and date ranges before full-corpus import |
| `0b86ded` | `b406a35` | Record complete news acquisition and normalized corpus inventory |
| `0905ceb` | `901c77e` | Separate completed uncertainty diagnostics from pending model features |
| `dda99cd` | `58bd7fa` | Publish complete news research results and verified interactive workbench |
| `43000ed` | `0189630` | Collect public YouTube research corpus with key-only access and retention controls |
| `f1aa7e4` | `124cc95` | Add pre-registered YouTube, horizon and Korean news-classifier analyses |
| `1ead312` | `dda9b99` | Add presentation-first React web for the analysis steps |
| `cc96b21` | `65308b2` | Extend training history to 2011 via MOLIT CSV export and report non-robust S0 result |
| `73264e0` | `3be93a3` | Pre-register LLM title-labeling protocol (appendix B) |
| `1954f02` | `504c823` | Add LLM news-tone index and report null news gain across three measures |
| `71b6a44` | `d7370cc` | Pre-register remaining proposal analyses (appendix C) |
| `6d1ab40` | `41109ba` | Complete remaining proposal analyses (appendix C) with verification |
| `1b6655e` | `aab3240` | Pre-register weakness follow-up analyses (appendix D) |
| `b5c83bd` | `3c1eb23` | Add weakness follow-ups: effect bounds, dong matching, labeling tool, talk prep |
| `c95d260` | `c56c804` | Pre-register news-only and YouTube-only models (appendix E) |
| `333dc2c` | `cd7d2ee` | Pre-register BigKinds location-entity district assignment (appendix F) |
| `77af474` | `4de81de` | Pre-register LLM-free auto-built sentiment lexicon (appendix G) |
| `a2f78a5` | `0eb3325` | Add LLM-free and location-entity analyses, in-web labeling, beginner layer and redesign |
| `d3fcc2f` | `f7f07f8` | Add literature review and pre-register literature-based methods (appendix H) |
| `8769b36` | `4e7800e` | Pre-register signal-search analyses with FDR control (appendix I) |
| `b9b4ff0` | `7b6cf85` | Add literature-based methods (appendix H): DM/CW tests, direction, VAR, events |
| `9352a24` | `8fab8ee` | Add signal search (appendix I) and appendix H feature options |
| `4db69c0` | `61308b7` | Show signal-search results with placebo caveats on web steps 6 and 9 |
| `5f53c37` | `8fdfca8` | Pre-register broadened query and body-excerpt tone (appendix J) |
| `cc96292` | `2bcb769` | Amend appendix J1: local classifier title tone instead of LLM labels |
| `6f76c9d` | `ec588ce` | Pre-register appendix K: exclude all LLM-based measures |
| `88a1e73` | `becc728` | Pre-register appendix L: per-district effects and district traits |
| `e241c80` | `935ed73` | Add appendix J (broadened query, local classifier tone), K (LLM exclusion reruns) and L (per-district effects) |
| `4d71da7` | `1a4bf3e` | Remove LLM content from web and show appendices J and L with district map |
| `da2b4dc` | `ba3f49e` | Rewrite results, presentation and Q&A docs without LLM measures; add J, K, L |
| `2c7380f` | `fd58388` | Pre-register study v2: KB index target, survey-sentiment ceiling, trained news classifier |
| `7dc0574` | `f364a86` | Add study v2 timing robustness checks (post-hoc, exploratory) |
| `12d82f5` | `fd7c875` | Add study v2: KB index panel, TF-IDF news direction classifier, ridge FE experiments and timing robustness |
| `b622907` | `816f33c` | Show study v2 on web step 10 and document results, presentation and Q&A |
| `dc8bd1b` | `37501db` | Pre-register study v2 replication: other regions, 2016-2019, strong placebo, DL classifier |
| `a4220ff` | `f31a264` | Limit study v2 replication to Seoul (drop C1/C3 before any result) |
| `2343122` | `414dd26` | Pre-register study v2 YouTube supplementary analysis (Q4) |
| `480b1f9` | `44a752b` | Pre-register YouTube description and transcript indicators (Q4 secondary) |
| `7180272` | `9a05085` | Correct §10.1 timing statement: Q4 results existed on disk but were unseen |
| `acb4bba` | `7716665` | Add study v2 §9–§10: Seoul 2016-2019 replication, AR(1) placebo, DL classifier, YouTube Q4 |
| `a86ba8f` | `4b3d2c3` | Apply §9–§10 verification: narrower claims, limitations, optional transcript dependency |
| `ac25bed` | `0000b37` | Show §9–§10 on web step 10 and document replication, DL classifier and YouTube Q4 |
| `9de3aad` | `77c608f` | Pre-register YouTube sample expansion (§10.2, exploratory) |
| `fb18197` | `390f67f` | Add YouTube sample expansion (§10.2): 7,549 videos via official API, no forecast gain |
| `1bd46c7` | `5aa72f6` | Show expanded YouTube result on web step 10 and update docs (verdict: no effect) |
| `5e885c3` | `087754d` | Pre-register §11: ARIMA/Prophet baselines (RQ4) and DBSCAN typology |
| `b80a6c9` | `4e1c115` | Add §11: ARIMA/Prophet baselines (RQ4) and DBSCAN typology |
| `53848ce` | `cbc0a32` | Pre-register §12: survey-item decomposition, turning points, combination, prospective forecast, human label kit |
| `525469a` | `aade608` | Add §12 code (freeze before results): RQ5-RQ8 stages, label kit and packager |
| `ecbae9e` | `52de3f2` | Fix §12 forecast table check: skip the appended origin month |
| `966f616` | `90a8bd0` | Add §12 results: survey items, turning points, combination, prospective forecast |
| `3a004b3` | `f5be124` | Pre-register Seoul housing NSI study (BOK 2026-21 replication) and scaffold |
| `4001cd2` | `4670f9e` | Pre-register §13: title+excerpt direction classifier as the news measure, re-analysis plan |
| `938f77e` | `3151cf0` | Add §13 code (freeze before results): excerpt-keeping projector, title+excerpt classifiers, rerun driver and packager |
| `3631c99` | `0ba8624` | Record full-corpus sample statistics in the cost estimate |
| `b7d6f3c` | `7159651` | Run the LLM annotator pilot (gold 300 x 4 prompt variants) and report agreement |
| `13ea7d0` | `6cd6ac0` | Add the resumable main LLM batch runner and report the 33,000-item batch |
| `d41a842` | `f6c945a` | Add §13 results: title+excerpt news measure re-analysis (exploratory) |
| `5cef2bb` | `becaa5d` | Amend protocol §13.6: AI labels (claude-opus-5-5) replace human labels for the v3 kit, before scoring |
| `6294f98` | `63c374d` | Amend protocol §12: AI gold labels (claude-opus-5-5) replace human gold, before scoring |
| `760a4f1` | `e8fc4da` | Clarify §13.6: appendix B annotator is Sonnet (same vendor as the AI labeler) |
| `e242541` | `379c5ee` | Record the labeler kind in every label score; AI labels go only into a marked workbook copy |
| `e51efdd` | `0212fcb` | Record the gold labeler kind in every gold score; AI gold goes only into a marked workbook copy |
| `fd30ef6` | `a9aded4` | Add §13.6 results: T and D scored against AI labels (claude-opus-5-5), not human labels |
| `11a9290` | `b3ab864` | Add gold score report against AI gold (claude-opus-5-5): agreement, gates, include shares |
| `d4084bb` | `32d6d27` | Amend protocol §13: P3/P4 execution decisions fixed before training, scoring and KB joins |
| `4e2f356` | `71f4c60` | Add local classifier training (KLUE-RoBERTa, MiLe/focal/CE losses, TF-IDF baseline helpers) |
| `b09197e` | `fafe25b` | Add OOT evaluation/freeze, chunked corpus scoring, district assignment and full index builder |
| `e2cdfe6` | `f2044f2` | Add §7 validation code (lead correlations, Granger, LP, expanding-window forecasts, AR(1) placebo) and deck figures |
| `063438c` | `afd0ad3` | Align KB weekly survey dates (incl. Tuesday releases) to the preceding news week |
| `73bc2eb` | `4ec3ebf` | Split corpus scoring into resumable per-task passes; add markdown table helpers |
| `31bea68` | `866d83c` | Check the time pass τ at merge; add τ preview for an early time pass |
| `22f5ccb` | `e3b7492` | Freeze classifiers before any KB join: weight hashes, tau=0.8, chosen losses, OOT evaluation (AI/LLM basis) |
| `2ade219` | `f29a86d` | Shorten figure axis labels so they fit |
| `5e1c355` | `d892223` | Stagger index end labels and move legends below panels |
| `0a91b44` | `0056afa` | Add results (index, RQ1–RQ6, exploratory) and record mid-run procedure changes (§14) |
| `3153fb2` | `4da3c4b` | Pre-register §14: bridge analysis with the housing-nsi news sentiment index (post hoc, exploratory) |
| `b1bc176` | `8c6affb` | Correct §14.3 fallback threshold to the original code's (monthly < 10, weekly < 5) before code freeze |
| `a6c818e` | `5f78484` | Freeze §14 bridge code before running: NSI/NSI-U/ENSI measures, workspace runner, packager |
| `831f1e3` | `07734d0` | Amend §14.10 before any forecast: keep the original article set; split the reproduction check |
| `6f4da5b` | `0c37e13` | Implement the §14.10 checks before running: own-set reproduction and article-set check |
| `ef1510a` | `0da4a3e` | Add §14 results: v2 news comparisons with the housing-nsi NSI, NSI-U and ENSI (post hoc, exploratory) |
| `5e4f2d5` | `3cb1f74` | Merge housing-nsi into housing-nsi/ (subtree, full history; original commit hashes kept) |
| `9fcebd6` | `4cd6690` | Point both parts at the merged layout: housing-nsi reads the parent repo, the §14 bridge reads housing-nsi/ |
| `27667ed` | `cc7f0fa` | housing-nsi figures: slide-legible type and legends below plots (cosmetic only) |
| `04b00e5` | `ab5b671` | Move housing_nsi into the root package: one pyproject, uv.lock, env and test run |
| `719e181` | `aacdc29` | Record that the merge left every housing-nsi and §14 result unchanged |
| `8b13a9d` | `c5bf466` | Drop housing-nsi's separate pyproject, uv.lock and .python-version; document one env |
