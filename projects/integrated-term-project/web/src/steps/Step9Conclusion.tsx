import { Link, useLocation } from "react-router";
import { Caveat, DataTable, Panel, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { Disclosure } from "@/components/ui/disclosure";
import { useWorkbench } from "@/lib/context";
import { appendixJSummary, districtEffectsSummary, ciIncludesZero, directionSummary, eventStudySummary, formalTestsSummary, seoulTimeSeriesSummary, dongMatchingSummary, effectBoundsSummary, locationMatchingSummary, sopmiSummary, findClassifierHorizon, findHorizon, featureGroupSummary, historyExtensionSummary, horizonSummary, kpiSummary, MEASURE_LABELS, opinionOnlySummary, pick, rq3Summary, seasonalitySummary, shapSummary, youtubeSummary } from "@/lib/derived";
import { fmt } from "@/lib/format";
import { SS_TARGETS, signalSearchSummary } from "@/lib/signalSearch";

export function Step9Conclusion() {
  const { bundle } = useWorkbench();
  const { search } = useLocation();
  const h = bundle.research.news_hypothesis;
  const gain = bundle.research.news_model_gain.comparisons;
  const c = bundle.research.clustering;
  const h6run = findHorizon(bundle, 6);
  const h12run = findHorizon(bundle, 12);
  const s6 = h6run ? horizonSummary(h6run) : null;
  const s12 = h12run ? horizonSummary(h12run) : null;
  const rq1Horizons = [h6run, h12run].filter((r) => r !== undefined);
  const rq1AllZero = rq1Horizons.every((r) => ciIncludesZero(r.rq1.block_ci_95));
  const hx = bundle.history_extension ? historyExtensionSummary(bundle.history_extension) : null;
  const s0Fragile = !!hx?.holdoutNoModelExcludesZero;
  const nc = bundle.news_classifier;
  const c6 = findClassifierHorizon(bundle, 6);
  const cRuns = [...(nc?.horizons ?? [])].sort((a, b) => a.horizon_months - b.horizon_months);
  const c6Reverse = !!c6?.rq1.block_ci_95 && !ciIncludesZero(c6.rq1.block_ci_95);
  const c6NewsZero = !!c6 && c6.classifier_vs_b0.filter((c) => c.feature_group === "B1").every((c) => ciIncludesZero(c.ci_95));
  const yt = youtubeSummary(bundle.youtube_aux);
  const exps = bundle.youtube_aux?.experiments ?? [];
  const h6 = exps.find((e) => e.horizon_months === 6)?.comparison?.models ?? [];
  const h12 = exps.find((e) => e.horizon_months === 12)?.comparison?.models ?? [];
  const h6AllZero = h6.length > 0 && h6.every((m) => ciIncludesZero(m.ci_95));
  const h12Pending = h12.length > 0 && h12.every((m) => !m.ci_95);

  const rq3 = rq3Summary(bundle.plan_tests);
  const kpi = kpiSummary(bundle.plan_tests);
  const fg6 = featureGroupSummary(bundle.feature_groups, 6);
  const shap = shapSummary(bundle.eda_extras);
  const stl = seasonalitySummary(bundle.eda_extras);
  const eb = effectBoundsSummary(bundle.effect_bounds, bundle);
  const dg = dongMatchingSummary(bundle.dong_matching, bundle);
  const oo = opinionOnlySummary(bundle.opinion_only);
  const lc = locationMatchingSummary(bundle.location_matching, bundle);
  const sm = sopmiSummary(bundle.sopmi);
  const jj = appendixJSummary(bundle.appendix_j);
  const ds = districtEffectsSummary(bundle.district_effects);
  const ft = formalTestsSummary(bundle.appendix_h_core);
  const dr = directionSummary(bundle.appendix_h_core);
  const ts = seoulTimeSeriesSummary(bundle.appendix_h_ts);
  const ev = eventStudySummary(bundle.appendix_h_ts);
  const treesWorseThanMean =
    !!fg6 && fg6.meanMae !== null && fg6.b0pTreeMae.xgb !== null && fg6.b0pTreeMae.rf !== null && Math.min(fg6.b0pTreeMae.xgb, fg6.b0pTreeMae.rf) > fg6.meanMae;

  const stored = [...bundle.research.limitations, ...bundle.research.diagnostics.limitations, ...(bundle.experiment.limitations ?? [])].filter(
    (l) => !/유튜브|YouTube/i.test(l),
  );
  const currentLimitations = [
    ...stored,
    ...(bundle.youtube_aux
      ? [
          `유튜브 댓글 보조 분석(Y1 = B1 + 댓글 지수, 6·12개월)은 완료했습니다. 측정은 미검증 교차 언어 감성 대리 지표이며 주택가격 낙관을 뜻하지 않습니다.`,
          `댓글 지수의 사람 라벨 검증은 ${fmt.int(yt?.sampleRows)}건 표본만 준비했고 라벨링은 아직입니다.`,
        ]
      : []),
    ...(nc
      ? [
          `뉴스 제목 ${fmt.int(nc.human_validation.sample_rows)}건(블라인드 시트 2부)의 사람 라벨링 표본을 준비했지만 라벨링은 아직입니다. 사전·분류 모델 두 뉴스 지수 모두 미검증입니다.`,
          `구별 기사 부족으로 뉴스 방향 지수의 서울 대체 비율 ${fmt.share2(nc.seoul_fallback_share)}는 측정 방식을 바꿔도 줄지 않았습니다.${dg ? ` 법정동 이름으로 구를 더 찾는 탐색적 확장에서만 ${fmt.share1(dg.fallbackBefore)}에서 ${fmt.share1(dg.fallbackAfter)}로 줄었습니다.` : ""}${lc ? ` 이후 빅카인즈 위치 개체명으로 구를 배정하자 ${fmt.share1(lc.fallbackBefore)}에서 ${fmt.share1(lc.fallbackAfter)}로 줄어 이 한계는 사실상 해소됐고(구가 배정된 기사 ${fmt.int(lc.articlesBefore)}건 → ${fmt.int(lc.articlesAfter)}건), 그래도 예측 이득은 없었습니다.` : ""}`,
        ]
      : []),
  ];

  const ss = signalSearchSummary(bundle.signal_search);
  const verdicts = [
    {
      RQ: "RQ1",
      기준: "α = 0.05, d ≥ 0.2, 95% 구간",
      결과: `24개월 차이 ${fmt.pp2(h.difference_pp)}, d ${fmt.d2(h.cohens_d)}, Welch p ${fmt.d3(h.welch_p_naive)}, 블록 구간 ${fmt.ci(h.block_ci_95)}${rq1Horizons.length ? ` · 사전 지수 탐색: ${rq1Horizons.map((r) => `${r.horizon_months}개월 ${fmt.pp2(r.rq1.difference_pp)} ${fmt.ci(r.rq1.block_ci_95)}`).join(", ")}` : ""}${cRuns.length ? ` · 분류 모델 지수: ${cRuns.map((r) => `${r.horizon_months}개월 ${fmt.pp2(r.rq1.difference_pp)} ${fmt.ci(r.rq1.block_ci_95)}`).join(", ")}` : ""}${lc?.rq1 ? ` · 위치 개체명 분류 모델 지수 6개월 ${fmt.pp2(lc.rq1.difference_pp)} ${fmt.ci(lc.rq1.block_ci_95, 2)}` : ""}${dg?.rq1 ? ` · 동 이름 지수 6개월 ${fmt.pp2(dg.rq1.difference_pp)} ${fmt.ci(dg.rq1.block_ci_95, 2)}` : ""}${jj ? ` · 넓힌 검색어: ${jj.per.map((x) => `${x.key} 6개월 ${fmt.pp2(x.h6?.rq1.difference_pp)} ${fmt.ci(x.h6?.rq1.block_ci_95, 2)}`).join(", ")}` : ""}${sm ? ` · 자동 사전: 서울 월 지수 ${sm.seoulPositiveMonths}/${sm.seoulMonths}개월이 모두 양수라 계산 불가` : ""}`,
      판정: (c6Reverse ? "사전 지수는 유의하지 않음 · 분류 모델 계열 6개월 역방향 탐색 신호(제목 점수를 공유해 독립 아님, 본문 발췌 지수에서는 구간이 0 포함 여부가 측정마다 달라 재검증 전)" : "지지 근거 없음") + (lc ? ` · 구 배정을 거의 완성한 위치 지수(서울 대체 ${fmt.share1(lc.fallbackAfter)})로도 H1 지지 근거 없음` : "") + (sm ? " · 자동 사전은 서울 월 지수가 모두 양수라 계산 불가" : ""),
      tone: "caution" as const,
    },
    {
      RQ: "RQ2 (뉴스)",
      기준: "MAE 차이 95% 구간 상한 < 0",
      결과: `XGBoost B1·B2 − B0 = ${gain
        .filter((g) => g.model === "XGBoost")
        .map((g) => fmt.pp3(g.mean_error_difference_pp))
        .join(" / ")}, 유효 블록 ${gain[0]?.effective_nonoverlap_blocks ?? "?"}개로 구간 보류${s6 ? ` · 6개월 탐색: ${s6.newsComparisons}개 비교 중 ${s6.newsIncludingZero}개 구간이 0 포함` : ""}${c6 ? ` · 분류 지수 6개월 새 B1 − B0: ${["선형회귀", "랜덤포레스트", "XGBoost"].map((m) => `${m} ${fmt.pp3(pick(c6.classifier_vs_b0, m, "B1")?.mean_error_difference_pp)} ${fmt.ci(pick(c6.classifier_vs_b0, m, "B1")?.ci_95, 3)}`).join(", ")}` : ""}${eb ? ` · 효과 상한(6개월 ${eb.news.comparisons}개 비교): 개선 확인 ${eb.news.ci_excluding_zero_below}개, 효과가 있더라도 최대 ${fmt.d2(eb.news.largest_compatible_improvement_pp)}%p(${eb.news.at.measure} ${eb.news.at.model} ${eb.news.at.feature_group}, B0 MAE의 ${fmt.int(eb.news.largest_compatible_improvement_share * 100)}%), 그만큼 좋아져도 MAE ${fmt.d1(eb.maxCaseMae)}로 과거 평균 ${fmt.d2(eb.meanMae)}보다 나쁨` : ""}${dg ? ` · 동 이름 확장 분류 모델 지수(서울 대체 ${fmt.share1(dg.fallbackBefore)} → ${fmt.share1(dg.fallbackAfter)}, 6개월 B1·B2 − B0 ${dg.vsB0.length}개): ${dg.includingZero}개가 구간에 0 포함${dg.first ? `, ${dg.first.model} ${dg.first.feature_group} ${fmt.pp3(dg.first.mean_error_difference_pp)} ${fmt.ci(dg.first.ci_95, 2)}만 0을 벗어났고 그 모델 MAE ${fmt.d2(dg.firstMae)}는 과거 평균 ${fmt.d2(dg.meanMae)}보다 크게 나쁨` : ""}` : ""}${oo?.news.length ? ` · 뉴스만 모델(G0 + 뉴스, 6개월 ${oo.news.reduce((n, r) => n + r.vsG0.length + r.vsMean.length, 0)}개 비교): 구만 아는 G0·과거 평균보다 나은 비교 없음, MAE ${fmt.d2(oo.newsMaeRange?.[0])}–${fmt.d2(oo.newsMaeRange?.[1])}로 과거 평균 ${fmt.d2(oo.newsMeanMae)}과 비슷, 트리 B0보다 낮은 건 트리 B0의 2022년 이후 실패 때문(B0 MAE ${fmt.d1(oo.treeB0MaeRange?.[0])}~${fmt.d1(oo.treeB0MaeRange?.[1])})` : ""}${lc ? ` · 위치 개체명 분류 모델 지수(서울 대체 ${fmt.share1(lc.fallbackBefore)} → ${fmt.share1(lc.fallbackAfter)}, 6개월 B1·B2 − B0 ${lc.vsB0.length}개): ${lc.includingZeroB0}개가 구간에 0 포함${lc.worseVsTitle.length ? `, 제목만 쓴 지수 대비로는 ${lc.worseVsTitle.map((c) => `${c.model} ${c.feature_group} ${fmt.pp3(c.mean_error_difference_pp)} ${fmt.ci(c.ci_95, 3)}`).join(", ")}가 유의하게 나쁨` : ""}` : ""}${jj ? ` · 넓힌 검색어(부록 J, 6개월 랜덤포레스트 B1 − B0): ${jj.per.map((x) => `${x.key} ${fmt.pp3(x.rfB1?.mean_error_difference_pp)} ${fmt.ci(x.rfB1?.ci_95, 3)}`).join(", ")}, 섞은 뉴스 ${jj.per[0].rfPlacebo.seeds}번 모두보다 컸지만 같은 모델이 과거 평균보다 ${jj.per.map((x) => fmt.pp2(x.rfVsMean?.mean_error_difference_pp)).join(" / ")} 나쁨, XGBoost 개선은 섞은 뉴스 범위 안` : ""}${ds ? ` · 구별 효과(부록 L): 주 측정치 랜덤포레스트 안정성 ρ ${fmt.d2(ds.primaryRf.rho)}, 섞은 뉴스 ρ ${fmt.d2(ds.primaryRf.placeboRho)}로 비슷` : ""}${sm ? ` · 자동 사전(6개월 B1·B2 − B0 ${sm.vsB0.length}개): ${sm.improves.map((c) => `${c.model} ${c.feature_group} ${fmt.pp3(c.mean_error_difference_pp)} ${fmt.ci(c.ci_95, 3)}`).join(", ") || "개선 없음"}는 개선이지만 ${sm.worsens.map((c) => `${c.model} ${c.feature_group} ${fmt.pp3(c.mean_error_difference_pp)} ${fmt.ci(c.ci_95, 3)}`).join(", ") || "악화 없음"}는 악화로 방향이 엇갈렸고 나머지 ${sm.includingZero}개는 0 포함` : ""}`,
      판정: (s6 && s6.newsIncludingZero === s6.newsComparisons && (!c6 || c6NewsZero) ? (c6 ? "두 측정 모두 이득 확인 안 됨" : "이득 확인 안 됨") + (eb ? ` · 효과가 있더라도 최대 ~${fmt.d1(eb.news.largest_compatible_improvement_pp)}%p${eb.maxCaseStillWorse ? ", 과거 평균을 못 이김" : ""}` : "") + (oo?.news.length && oo.news.every((r) => [...r.vsG0, ...r.vsMean].every((c) => !c.ci_95 || c.ci_95[1] >= 0)) ? " · 뉴스만 모델도 구만 아는 모델을 못 이김" : "") : "판정 불가") + (lc ? " · 구 배정을 거의 완성해도(위치 개체명) 이득 없음 → 측정이 서울 값에 묻힌 탓이 아님" : "") + (jj ? " · 넓힌 검색어·본문 발췌: 랜덤포레스트의 작은 개선은 과거 평균보다 여전히 크게 나빠 실질 이득 없음, XGBoost 개선은 섞은 뉴스로도 나옴" : "") + (sm ? " · 자동 사전은 측정 자체가 작동하지 않음" : ""),
      tone: "caution" as const,
    },
    ...(s6
      ? [
          {
            RQ: "6개월 탐색 (S0)",
            기준: "모델 − 과거 평균 95% 구간 < 0",
            결과: `S0 랜덤포레스트 ${fmt.pp3(s6.s0Rf?.mean_error_difference_pp)} ${fmt.ci(s6.s0Rf?.ci_95, 3)}, S0 XGBoost ${fmt.pp3(s6.s0Xgb?.mean_error_difference_pp)} ${fmt.ci(s6.s0Xgb?.ci_95, 3)} · 보정 없는 ${s6.comparisons}개 비교 중${s12 ? ` · 12개월은 블록 ${s12.blocks}개로 보류` : ""}${hx ? ` · 2011년부터 학습하면 2022+ 시험에서 S0 랜덤포레스트 ${fmt.pp3(hx.holdoutS0Rf?.mean_error_difference_pp)} ${fmt.ci(hx.holdoutS0Rf?.ci_95, 3)}, XGBoost ${fmt.pp3(hx.holdoutS0Xgb?.mean_error_difference_pp)} ${fmt.ci(hx.holdoutS0Xgb?.ci_95, 3)}로 구간이 0 포함 · 2022년 이전 반복 검증(${hx.folds}회)에서는 B0 랜덤포레스트 ${fmt.pp2(hx.primaryB0Rf?.mean_error_difference_pp)} ${fmt.ci(hx.primaryB0Rf?.ci_95)}, XGBoost ${fmt.pp2(hx.primaryB0Xgb?.mean_error_difference_pp)} ${fmt.ci(hx.primaryB0Xgb?.ci_95)}로 과거 평균보다 나았지만 2022+ 시험에서는 어느 모델도 아님` : ""}`,
            판정: s0Fragile ? "견고하지 않음 · 학습 이력에 따라 사라짐" : "탐색적 신호 · 재검증 필요",
            tone: "info" as const,
          },
        ]
      : []),
    {
      RQ: "RQ2 (댓글, 보조)",
      기준: "Y1 − B1 95% 구간 상한 < 0",
      결과: `6개월: ${h6AllZero ? "세 모델 모두 구간이 0 포함" : "확인 필요"} · 12개월: ${h12Pending ? `유효 블록 ${h12[0]?.effective_nonoverlap_blocks}개로 구간 보류` : "확인 필요"}${oo?.yt.length ? ` · 유튜브만 모델(G0 + 댓글, 6개월): ${oo.ytWorse.map((w) => `${w.label.replace("YouTube ", "")} ${w.c.model} ${fmt.pp2(w.c.mean_error_difference_pp)} ${fmt.ci(w.c.ci_95)}`).join(", ")}로 G0보다 유의하게 나쁨, 나은 비교 없음` : ""}`,
      판정: "개선 근거 없음" + (oo?.ytWorse.length ? ` · 유튜브만 모델은 ${oo.ytWorse.length}곳에서 G0보다 유의하게 악화` : ""),
      tone: "caution" as const,
    },
    ...(ft
      ? [
          {
            RQ: "RQ2 (정식 검정, 탐색)",
            기준: "DM(HLN) 양측 5%: 뉴스가 B0보다 유의하게 낮은 오차",
            결과: `6개월 제곱오차 ${ft.h6.dmSqNews}/${ft.h6.tests}, 절대오차 ${ft.h6.dmAbsNews}/${ft.h6.tests}(유일한 기각 ${ft.h6.dmAbsRef}건은 뉴스가 나쁜 쪽) · Clark–West ${ft.h6.cw}/${ft.h6.tests}(전체 ${ft.all.cw}/${ft.all.tests}, 그중 ${ft.h24.cw}건이 24개월)${dr ? ` · 방향 적중률 6개월 뉴스 ${dr.h6.newsHit?.[0].toFixed(2)}~${dr.h6.newsHit?.[1].toFixed(2)} vs B0 ${dr.h6.b0?.[0].toFixed(2)}~${dr.h6.b0?.[1].toFixed(2)}` : ""}`,
            판정: "DM으로도 뉴스의 오차 감소 없음 · Clark–West 기각은 ‘0이 아닌 예측 정보’일 뿐",
            tone: "caution" as const,
          },
        ]
      : []),
    ...(ss
      ? [
          {
            RQ: "신호 탐색(가설)",
            기준: `${ss.family}개 검정 한 묶음, 거짓 발견률(BH) ${ss.fdrPct}%`,
            결과: `원래 p<0.05 ${ss.rawP}개 → 보정 후 ${ss.survive}개(뉴스 쪽 ${ss.survivorsOnNews}, B0 쪽 ${ss.survivorsOnB0}) · 1개월은 B0 ${ss.m1B0Mae ? `${fmt.d2(ss.m1B0Mae[0])}~${fmt.d2(ss.m1B0Mae[1])}` : "—"}, B1 ${ss.m1B1Mae ? `${fmt.d2(ss.m1B1Mae[0])}~${fmt.d2(ss.m1B1Mae[1])}` : "—"} · 뉴스 쪽이 낫다고 나온 ${ss.placeboChecked.length}개 중 뉴스를 섞은 가짜 변수 ${ss.seeds}번을 모두 이긴 것은 ${ss.placeboPassed.length}개(${ss.placeboPassed.map((t) => `${SS_TARGETS[t.target] ?? t.target} ${t.horizon_months}개월 ${t.model} ${fmt.signed2(t.diff)}`).join(", ") || "없음"}), 나머지는 섞어도 재현됨`,
            판정: "집값 신호는 가짜 변수로도 재현되어 뉴스 정보로 볼 수 없음 · 남은 한 가지는 가설일 뿐",
            tone: "info" as const,
          },
        ]
      : []),
    ...(fg6
      ? [
          {
            RQ: "피처 추가 (탐색)",
            기준: "같은 모델 B0 대비 오차 차이 95% 구간 < 0",
            결과: `6개월 holdout B0c XGBoost ${fmt.pp3(fg6.c.xgb?.mean_error_difference_pp)} ${fmt.ci(fg6.c.xgb?.ci_95, 3)} · B0p XGBoost ${fmt.pp3(fg6.p.xgb?.mean_error_difference_pp)} ${fmt.ci(fg6.p.xgb?.ci_95, 3)}, 랜덤포레스트 ${fmt.pp3(fg6.p.rf?.mean_error_difference_pp)} ${fmt.ci(fg6.p.rf?.ci_95, 3)} · B0p 트리 MAE ${fmt.d2(fg6.b0pTreeMae.xgb)}·${fmt.d2(fg6.b0pTreeMae.rf)}%p, 과거 평균 ${fmt.d2(fg6.meanMae)}%p`,
            판정: treesWorseThanMean ? "B0c 효과 없음 · B0p는 B0 트리 오차를 줄였지만 과거 평균보다 여전히 나쁨" : "탐색적 신호 · 재검증 필요",
            tone: "caution" as const,
          },
        ]
      : []),
    rq3
      ? {
          RQ: "RQ3",
          기준: "유형 × 뉴스 상호작용 결합 Wald 검정, α = 0.05",
          결과: `주 분석(${rq3.primary.horizon_months}개월·${MEASURE_LABELS[rq3.primary.measure]}) χ²(${rq3.primary.joint_wald.df}) = ${fmt.d2(rq3.primary.joint_wald.statistic)}, p = ${fmt.d3(rq3.primary.joint_wald.p_value)} · 6개월 민감도 ${rq3.sens.filter((x) => x.horizon_months === 6).map((x) => `${MEASURE_LABELS[x.measure]} p = ${fmt.d3(x.joint_wald.p_value)}`).join(", ")}${rq3.h6AllReject ? "(모두 기각)" : ""} · 표본의 ${fmt.share1(rq3.fallbackShare)}가 서울 공통 뉴스, ${rq3.tests}개 검정 미보정${dg?.rq3 ? ` · 동 이름 확장 분류 모델 지수 민감도(${dg.rq3.horizon_months}개월) p = ${fmt.d3(dg.rq3.joint_wald.p_value)}, 서울 대체 ${fmt.share1(dg.fallbackAfter)}` : ""}${lc?.rq3 ? ` · 위치 개체명 분류 모델 지수 민감도(${lc.rq3.horizon_months}개월, 서울 대체 ${fmt.share1(lc.fallbackAfter)}) p = ${fmt.d3(lc.rq3.joint_wald.p_value)}` : ""}`,
          판정: rq3.primary.joint_wald.reject_null ? "주 분석에서 유형별 차이 확인 (탐색적)" : "유형별 차이 근거 없음 · 6개월 기각은 서울 공통 뉴스·미보정이라 약함",
          tone: "caution" as const,
        }
      : {
          RQ: "RQ3",
          기준: "유형별 계수 비교·상호작용 검정",
          결과: `K = ${c.selected_k} 유형 기술(ARI ${fmt.d3(c.selected_mean_pairwise_ari)}), 유형별 오차 비교만 수행`,
          판정: "검정 미수행",
          tone: "neutral" as const,
        },
    ...(kpi
      ? [
          {
            RQ: "비즈니스 KPI",
            기준: "모델 판단의 2년 뒤 결과가 전세가율 통념보다 좋다",
            결과: `holdout ${fmt.int(kpi.scope.district_months)}행: 학습 모델 ${kpi.trainedCount}개 중 ${kpi.nearAllBuy}개가 거의 전부 ‘매수’ → 정밀도 ${fmt.d3(kpi.primary?.precision)} = 기저 비율 ${fmt.d3(kpi.baseRate)} · 통념 규칙은 매수 ${kpi.conventional.buy_signals}행, 정밀도 ${fmt.d3(kpi.conventional.precision)} · 평균 실현 이익 차이 ${fmt.pp2(kpi.scope.primary_comparison.mean_advantage_difference_pp)}(합산 ${fmt.pp2(kpi.pooled.primary_comparison.mean_advantage_difference_pp)}), 신뢰구간 보류(블록 ${kpi.blocks}개)`,
            판정: "미충족 · ‘항상 매수’ 대 ‘거의 안 함’의 차이일 뿐",
            tone: "caution" as const,
          },
        ]
      : []),
  ];

  return (
    <>
      <StepHeader n={9} />
      <Takeaways
        items={[
          {
            figure: "RQ1 · 차이 확인 안 됨",
            text: `사전 지수는 24개월 ${fmt.pp2(h.difference_pp)} ${fmt.ci(h.block_ci_95)}로 0을 포함했고${rq1Horizons.length && rq1AllZero ? " 6·12개월도 마찬가지였습니다" : ""}.${c6Reverse && c6 ? ` 분류 모델 지수의 6개월에서는 ${fmt.pp2(c6.rq1.difference_pp)} ${fmt.ci(c6.rq1.block_ci_95)}의 역방향 탐색 신호가 있었습니다(낙관적 제목이 많던 달 뒤 오히려 상승률이 낮음).${jj ? ` 검색어를 넓힌 6개월에서는 ${jj.per.map((x) => `${x.key} ${fmt.ci(x.h6?.rq1.block_ci_95)}`).join(", ")}로 ${jj.per.every((x) => !ciIncludesZero(x.h6?.rq1.block_ci_95)) ? "둘 다 이어졌습니다" : jj.per.some((x) => !ciIncludesZero(x.h6?.rq1.block_ci_95)) ? "한 측정에서만 이어졌습니다" : "이어지지 않았습니다"}. 같은 제목 점수를 쓰는 지수끼리는 독립이 아니고, 측정에 따라 달라지는 신호는 견고하지 않습니다.` : " 재검증이 필요합니다."}` : ""}`,
            source: "5단계 · RQ1 검정",
          },
          {
            figure: "RQ2 · 이득 확인 안 됨",
            text: `24개월은 구간을 만들 블록이 부족했고 반복 검증에서 토픽은 오히려 악화시켰습니다.${s6 ? ` 블록 ${s6.blocks}개인 6개월 탐색에서도 뉴스 추가 ${s6.newsComparisons}개 비교의 구간이 모두 0을 포함했습니다.` : ""}${c6 && c6NewsZero ? " 한국어 분류 모델로 측정을 바꿔도 같았습니다." : ""}${eb ? ` 효과가 있더라도 6개월 최대 ${fmt.d2(eb.news.largest_compatible_improvement_pp)}%p이고 ${eb.maxCaseStillWorse ? "그만큼 좋아져도 과거 평균(" + fmt.d2(eb.meanMae) + ")을 못 이깁니다." : "과거 평균과 비슷한 수준입니다."}` : ""}${lc ? ` 빅카인즈 위치 개체명으로 구 배정을 거의 완성한 지수(서울 대체 ${fmt.share1(lc.fallbackBefore)} → ${fmt.share1(lc.fallbackAfter)})로도 6개 비교가 ${lc.includingZeroB0 === lc.vsB0.length ? "모두 0을 포함해, 이득이 없다는 결론은 측정이 서울 값에 묻혀서 생긴 것이 아닙니다" : "대부분 0을 포함했습니다"}.` : ""}${dg ? ` 동 이름으로 구를 더 찾은 지수는 6개 비교 중 ${dg.includingZero}개가 0을 포함했습니다.` : ""}${jj ? ` 검색어를 넓히고 본문 앞부분까지 읽은 지수에서는 6개월 랜덤포레스트 B1의 개선(J1 ${fmt.pp2(jj.per[0].rfB1?.mean_error_difference_pp)}, J2 ${fmt.pp2(jj.per[1].rfB1?.mean_error_difference_pp)})이 섞은 뉴스 ${jj.per[0].rfPlacebo.seeds}번보다 컸지만 그 모델이 과거 평균보다 약 ${fmt.d1(jj.per[0].rfVsMean?.mean_error_difference_pp)}%p 나빠 실질 이득은 아니었고, XGBoost의 개선은 섞은 뉴스 범위 안이었습니다.` : ""}${sm ? " 자동으로 만든 사전은 점수가 긍정으로 쏠려 쓸 만한 측정이 아니었습니다." : ""}`,
            source: "6단계 · holdout·반복 검증·효과 상한·위치 개체명·넓힌 검색어·자동 사전",
          },
          ...(ft
            ? [
                {
                  figure: `정식 검정(DM) · ${ft.h6.dmSqNews}/${ft.h6.tests}`,
                  text: (
                    <>
                      <Term id="dieboldMariano">Diebold–Mariano</Term>으로도 뉴스의 오차 감소는 없었습니다(6개월 제곱오차 {ft.h6.dmSqNews}/{ft.h6.tests}). <Term id="clarkWest">Clark–West</Term>는 {ft.h6.cw}/{ft.h6.tests}(전체 {ft.all.cw}/{ft.all.tests})를 기각했지만 ‘0이 아닌 예측 정보’일 뿐 오차가 줄었다는 뜻이 아니며, 대부분({ft.h24.cw}건)이 불안정한 24개월에서 나왔습니다.
                      {dr ? <> <Term id="directionHit">방향 적중률</Term>은 6개월 뉴스 모델이 ‘항상 상승’보다 조금 높았지만 B0도 같았습니다.</> : null}
                    </>
                  ),
                  source: "6단계 · 정식 예측력 검정·방향 예측",
                },
              ]
            : []),
          ...(ts && ev
            ? [
                {
                  figure: "문헌과의 비교",
                  text: (
                    <>
                      해외 문헌처럼 뉴스가 집값을 앞선다는 표본 내 관계를 찾아봤지만, 2022년 이전에도 뉴스 논조의 <Term id="granger">그레인저 인과</Term>는 p = {fmt.d3(ts.get("pre_test_2014_2021", "location").toneToPrice.p_value)}로 5% 수준에 못 미쳤고 전체 기간은 p {ts.fullToneCountPRange?.[0].toFixed(2)}~{ts.fullToneCountPRange?.[1].toFixed(2)}로 유의하지 않았습니다. <Term id="localProjection" />의 3개월 반응은 2022년 이전에는 {ts.preAt3Significant ? "구간이 0을 벗어났지만" : "유의하지 않았고"} 전체 기간에서는 {ts.fullAt3Zero ? "유의하지 않았습니다" : "일부 유의했습니다"}. <Term id="eventStudy">정책 사건 연구</Term>의 전후 차이는 모두 구간이 0을 포함했습니다.
                    </>
                  ),
                  source: "5단계 · 서울 월 시계열·사건 연구, 문헌 조사",
                },
              ]
            : []),
          {
            figure: "댓글 지수 · 개선 없음",
            text: `6개월은 세 모델 모두 Y1 − B1 구간이 0을 포함했고, 12개월은 구간을 보류했습니다. 사람 라벨 검증도 ${yt?.labeled ? "완료" : "아직"}입니다.`,
            source: "6단계 · 유튜브 보조 실험",
          },
          ...(rq3
            ? [
                {
                  figure: `RQ3 · p = ${fmt.d3(rq3.primary.joint_wald.p_value)}`,
                  text: `주 분석(${rq3.primary.horizon_months}개월·${MEASURE_LABELS[rq3.primary.measure]})에서 구 유형별로 뉴스와 가격의 관계가 다르다는 근거가 없었습니다. 6개월 민감도는 ${rq3.h6AllReject ? "모든 지수에서 기각했지만" : "일부 기각했지만"} 표본의 ${fmt.share1(rq3.fallbackShare)}가 서울 공통 뉴스이고 ${rq3.tests}개 검정을 보정하지 않았습니다.${dg?.rq3 ? ` 동 이름으로 구를 더 찾은 지수로 같은 주 분석을 다시 돌리면 p = ${fmt.d3(dg.rq3.joint_wald.p_value)}입니다.` : ""}`,
                  source: "7단계 · 유형 × 뉴스 상호작용",
                },
              ]
            : []),
          ...(kpi
            ? [
                {
                  figure: "KPI · 미충족",
                  text: `모델 ${kpi.trainedCount}개 중 ${kpi.nearAllBuy}개가 거의 모든 행에 ‘매수’를 내 정밀도(${fmt.d3(kpi.primary?.precision)})가 기저 비율과 같았습니다. 통념 대비 우위(${fmt.pp2(kpi.scope.primary_comparison.mean_advantage_difference_pp)})는 ‘항상 매수’ 대 ‘거의 안 함’의 차이이고 신뢰구간은 보류했습니다.`,
                  source: "8단계 · KPI 사후 검증",
                },
              ]
            : []),
          ...(s6
            ? [
                {
                  figure: s0Fragile ? "6개월 S0 · 견고하지 않음" : `6개월 S0 · ${fmt.pp3(s6.s0Rf?.mean_error_difference_pp)}`,
                  text: s0Fragile && hx
                    ? `가격·전세가율·금리만 쓴 S0 트리 모델이 6개월 예측에서 과거 평균보다 나아 보였지만(랜덤포레스트 ${fmt.ci(s6.s0Rf?.ci_95, 3)}), 학습 이력을 2011년부터로 늘리자 2022+ 시험에서 사라졌습니다(${fmt.pp2(hx.holdoutS0Rf?.mean_error_difference_pp)} ${fmt.ci(hx.holdoutS0Rf?.ci_95)}). 과거 평균 기준선 자체가 학습 창에 따라 달라졌습니다. 2022년 이전 반복 검증에서는 B0 트리가 과거 평균을 이겼지만 2022년 이후에는 어느 모델도 이기지 못했습니다.`
                    : `가격·전세가율·금리만 쓴 S0 트리 모델이 6개월 예측에서 과거 평균보다 나았고 구간이 0 미만이었습니다(랜덤포레스트 ${fmt.ci(s6.s0Rf?.ci_95, 3)}). 사후 추가 변수군·보정 없는 ${s6.comparisons}개 비교 중 하나라 다음 독립 검증의 가설로 둡니다.`,
                  source: "연구 결과 문서 · 예측 기간 재분석",
                },
              ]
            : []),
        ]}
      />

      <Caveat tone="info" className="mt-8" title="이 결론 다음 이야기">
        v1의 영(0) 결과 뒤에 설계의 약점을 고쳐 다시 시험한 <Link to={`/step/10${search}`} className="font-semibold underline underline-offset-2">10단계 연구 v2</Link>가 있습니다. 1개월 앞의 이득은 정보 시점 때문이었고, 3개월 앞의 설문 이득은 겹치지 않는 새 기간에서 재현됐으며 뉴스 이득은 약했습니다.
      </Caveat>

      <Panel className="mt-8" title="사전 기준으로 본 연구 질문별 판정">
        <ReadingGuide
          className="mb-4"
          title="이 표 읽는 법"
          items={[
            <>
              한 줄 = 연구 질문(또는 기준) 하나입니다. ‘사전 판단 기준’은 결과를 보기 전에 정해 둔 문턱이고(<Term id="preregistration" />), ‘판정’은 실제 결과가 그 문턱을 넘었는지입니다.
            </>,
            <>
              ‘근거 없음’은 ‘효과가 0’이라는 뜻이 아닙니다. <Term id="ci">95% 신뢰구간</Term>이 0을 포함해 차이를 0과 구별할 수 없었다는 뜻이고, 크기는 <Term id="effectBound" />으로 따로 말합니다.
            </>,
          ]}
        />
        <DataTable
          caption="연구 질문별 판정"
          rows={verdicts}
          columns={[
            { key: "RQ", label: "질문", className: "whitespace-nowrap font-semibold" },
            { key: "기준", label: "사전 판단 기준" },
            { key: "결과", label: "실제 결과", className: "tnum" },
            { key: "판정", label: "판정", className: "min-w-[11rem]", render: (r) => <span className="seal-inline">{r.판정}</span> },
          ]}
        />
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Panel title="이번 결과의 한계">
          <ul className="list-disc space-y-2 pl-5 text-sm text-ink-2 marker:text-muted">
            <li>
              2026년 <Term id="snapshot">현재 snapshot</Term>의 회고 분석입니다. 과거 신고·해제·정정 이력을 복원한 point-in-time 검증이 아닙니다.
            </li>
            <li>
              뉴스 방향 지수(주 결과)는 소형 사전의 <Term id="proxy">미검증 대리값</Term>이며, 기사 {fmt.share2(bundle.news.scored_article_share)}만 점수가 있고 구·월의 대부분이 <Term id="seoulFallback">서울 값으로 대체</Term>됐습니다.{lc && ` 이 한계는 위치 개체명 확장(탐색적)에서 ${fmt.share1(lc.fallbackBefore)}에서 ${fmt.share1(lc.fallbackAfter)}로 해소됐습니다.`}
            </li>
            {nc && (
              <li>
                한국어 분류 모델 지수는 모든 제목을 점수화했지만 기업 뉴스 감성 모델을 옮겨 쓴 미검증 대리 지표입니다. 구를 언급한 기사가 7,952건(1.9%)뿐이라 서울 대체 비율은{" "}
                {fmt.share2(nc.seoul_fallback_share)}로 그대로이고, 가중치가 시험 기간 이후 공개됐으며 라이선스 표기가 업로더 선언에 의존합니다.
              </li>
            )}
            <li>시험 기간이 짧아 24개월 비중첩 블록이 1개뿐이었고, 모델 비교 신뢰구간을 만들지 못했습니다.</li>
            <li>
              <Term id="s0" />는 holdout을 본 뒤 추가한 변수군이며, 최종 holdout은 이미 열람했기 때문에 독립 미열람 시험이 남아 있지 않습니다.
            </li>
            {s6 && (
              <li>
                6·12개월 재분석은 시험 기간을 이미 본 뒤 예측 기간만 바꾼 <Term id="exploratory">탐색적</Term> 분석이며 <Term id="multipleComparisons">다중 비교</Term>를 보정하지 않았습니다. 6개월 결과의 B0 트리 모델은 과거 평균보다
                유의하게 나빴고(+{fmt.d1(s6.derivedTreeRange?.[0])}~{fmt.d1(s6.derivedTreeRange?.[1])}%p), 12개월은 블록 {s12?.blocks ?? "?"}개라 구간을 보류했습니다.
              </li>
            )}
            <li>
              LLM 기반 라벨링은 시도했으나 팀 결정(부록 K)에 따라 모든 분석에서 제외했고, 이 결과는 사전·분류 모델·자동 사전 지수만으로 다시 계산한 것입니다.
            </li>
            {jj && (
              <li>
                부록 J의 넓힌 검색어({fmt.int(jj.queryOriginal)}건에서 {fmt.int(jj.queryWide)}건)에는 주택가격과 무관한 기사가 섞이고, 본문 발췌 점수는 기업 뉴스로 학습한 모델의 미검증 값입니다. 6개월 랜덤포레스트 B1의 개선은 섞은 뉴스보다 컸지만 그 모델이 과거 평균보다 약 {fmt.d1(jj.per[0].rfVsMean?.mean_error_difference_pp)}%p 나빴고, XGBoost의 개선은 섞은 뉴스 범위 안이었습니다.
              </li>
            )}
            {ds && (
              <li>
                부록 L의 구별 차이는 구 25곳, 구마다 시험 달이 다른 짧은 시험으로 계산했고 구 특성끼리 강하게 얽혀 있습니다. 주 측정치 랜덤포레스트의 전·후반기 안정성(ρ {fmt.d2(ds.primaryRf.rho)})은 섞은 뉴스(ρ {fmt.d2(ds.primaryRf.placeboRho)})와 비슷해 구별 차이는 대부분 모델 구조의 산물로 읽습니다. 넓힌 제목 지수 XGBoost만 섞은 뉴스에서는 사라지는 안정성(ρ {fmt.d2(ds.wideXgb.rho)})을 보였고 사전 지수 XGBoost는 반대 방향이어서 가설로만 둡니다.
              </li>
            )}
            {dg && (
              <li>
                동 이름 매칭은 사후 탐색적 분석입니다. 서울 값 대체 비율은 {fmt.share1(dg.fallbackBefore)}에서 {fmt.share1(dg.fallbackAfter)}로 줄었지만 여전히 대부분이고, {dg.droppedNames.join("·")} 약 {fmt.int(dg.droppedArticles)}건(대부분 오매칭)을 규칙대로 남겼습니다. 오매칭 점검은 사람이 하지 못했습니다. 방향 점수는 사람 검증 전의 분류 모델 값입니다.
              </li>
            )}
            {lc && (
              <li>
                “구별 뉴스 부족”은 한계였지만 <Term id="locationEntity">위치 개체명</Term>으로 구를 배정하자 서울 값 대체 비율이 {fmt.share1(lc.fallbackBefore)}에서 {fmt.share1(lc.fallbackAfter)}({fmt.int(lc.rows)}행 중 {fmt.int(lc.fallbackRowsAfter)}행)로 사실상 해소됐고, 구가 배정된 기사는 {fmt.int(lc.articlesBefore)}건에서 {fmt.int(lc.articlesAfter)}건이 됐습니다(앞선 단계의 한계는 이력으로 남깁니다). 다만 위치 개체명은 본문에서 자동 추출한 값이라 기자회견 장소·비교 지역도 잡히고 중구·강서구·중동·목동 이름 기사도 포함되며, 배정 정확도는 사람이 점검하지 못했습니다(AI가 한 점검은 제외). 6개월 비교는 모두 B0와 구별되지 않았고{lc.worseVsTitle.length ? `, 제목만 쓴 지수 대비 ${lc.worseVsTitle.map((c) => `${c.model} ${c.feature_group}`).join("·")}는 오히려 유의하게 나빴습니다` : ""}(사후 탐색적, 보정 없음).
              </li>
            )}
            {sm && (
              <li>
                <Term id="sopmi" />로 자동 구축한 감성 사전은 측정이 작동하지 않았습니다. 점수가 긍정 {fmt.int(sm.positiveArticles)}건 대 부정 {fmt.int(sm.negativeArticles)}건으로 쏠리고 서울 월 지수가 {sm.seoulMonths}개월 모두 양수라 RQ1을 계산할 수 없었습니다. 결과를 본 뒤 사전을 고치지 않았고, 6개월 비교의 방향이 엇갈린 것(개선 {sm.improves.map((c) => `${c.model} ${c.feature_group}`).join("·") || "없음"}, 악화 {sm.worsens.map((c) => `${c.model} ${c.feature_group}`).join("·") || "없음"})도 뉴스 효과로 읽지 않습니다.
              </li>
            )}
            {eb && (
              <li>
                효과 상한은 95% 블록 구간 하한을 읽은 서술이며 동등성 검정이 아니고, 블록 {eb.newsRow?.blocks ?? "8"}개의 6개월 비교를 보정 없이 나열했습니다.
              </li>
            )}
            {ft && (
              <li>
                문헌 기반 추가 방법(DM·Clark–West·방향 예측·B0v/B0g/B0t·시계열·사건 연구)은 시험 기간을 본 뒤의 탐색적 분석이며 다중 비교를 보정하지 않았습니다. Clark–West는 제곱오차에만 정의되고 24개월 HAC 추정은 불안정하며, Pesaran–Timmermann은 구·월 행의 독립을 가정해 p값이 작게 나옵니다. VAR·국소 투영은 서울 월 합계의 표본 내 분석이고 사건 연구는 대책 {ev?.totalEvents}건 중 {ev?.overlapped}건의 창이 겹쳐 개별 효과를 분리하지 못했습니다.
              </li>
            )}
            {hx && (
              <li>
                학습 이력을 2011년부터로 늘린 재계산은 탐색적이며 뉴스 자료가 없어 기준선·S0·B0만 평가했습니다. 과거 평균 기준선이 학습 창에 따라 달라졌고({fmt.pp2(hx.holdoutMeanShift?.mean_error_difference_pp)} {fmt.ci(hx.holdoutMeanShift?.ci_95)}, 2022+ 시험), 2022년 금리 충격 이후 국면이 달라 이전 기간의 B0 트리 이득이 이어지지 않았습니다.
              </li>
            )}
            {(rq3 || fg6 || stl || shap || yt) && (
              <li>
                RQ3 상호작용·KPI·B0c/B0p·계절성·SHAP·댓글 보조 분석은 2022-01 이후 시험 기간을 이미 본 뒤의 탐색적 분석이며, 비교를 보정하지 않았습니다.
              </li>
            )}
            {rq3 && (
              <li>
                RQ3는 구 뉴스가 거의 없어({fmt.share1(rq3.fallbackShare)}가 서울 공통 값) 유형 간 차이를 구별 뉴스 효과로 읽을 수 없고, 6개월 민감도의 기각도 같은 이유로 약합니다.{lc?.rq3 && ` 구 배정을 거의 완성한 위치 개체명 지수로 주 분석을 다시 돌려도 p = ${fmt.d3(lc.rq3.joint_wald.p_value)}로 유형별 차이의 근거가 없었습니다.`}
              </li>
            )}
            {kpi && (
              <li>
                KPI 사후 검증에서 모델이 거의 항상 ‘매수’를 냈고(상승기 학습), {kpi.k.assumptions.area_m2}㎡·자기자본 {fmt.share1(kpi.k.assumptions.equity_share)}·단순 이자만 반영해 세금·거래비용·보유비용이 없으며, 비중첩 블록 {kpi.blocks}개라 신뢰구간이 없습니다.
              </li>
            )}
            {shap && (
              <li>
                <Term id="shap" />은 모델이 무엇에 기댔는지의 설명이지 인과가 아닙니다. 뉴스 논조({shap.news?.rank}위)는 논조가 낮을수록 예측을 올리는 역방향 관계를 학습했습니다. 가격 계절성은 약하고(KW p = {fmt.d3(stl?.kwP)}) 달 효과도 유의하지 않았습니다.
              </li>
            )}
            <li>학습 표본과 시험 표본의 목표 분포가 크게 달랐습니다(평균 변동률 {fmt.pct1(bundle.experiment.target_distribution?.train.mean_return_pct)} → {fmt.pct1(bundle.experiment.target_distribution?.evaluation.mean_return_pct)}).</li>
          </ul>
          <h3 className="mt-5 flex items-center gap-2 text-sm font-semibold text-ink">
            유튜브 댓글 보조 분석의 한계 <Badge tone="caution">미검증</Badge>
          </h3>
          <ul className="mt-2 list-disc space-y-2 pl-5 text-sm text-ink-2 marker:text-muted">
            <li>{bundle.youtube_aux?.notice ?? "보조 분석이 패키지에 없습니다."}</li>
            <li>관련도 순 검색으로 고른 20개 채널의 상위 댓글이며 확률 표본이나 전체 여론이 아닙니다.</li>
            <li>사람 라벨 검증용 {fmt.int(yt?.sampleRows)}건 표본은 준비만 했고 라벨링하지 않았습니다. rolling 검증도 하지 않았습니다.</li>
            <li>12개월 선형회귀의 큰 악화(Y1 − B1 {fmt.pp3(h12.find((m) => m.model === "선형회귀")?.mean_error_difference_pp)})는 짧은 학습 기간의 외삽 불안정일 수 있으나 원인을 진단하지 않았습니다.</li>
          </ul>
        </Panel>
        <Panel title="다음 단계">
          <ol className="space-y-3 text-sm">
            {[
              ["측정 검증", `준비한 뉴스 제목·댓글 각 300건 블라인드 표본에 사람 라벨을 붙여 사전·분류 모델·댓글 지수의 정확도를 확인하고, 그 전까지는 ‘감정’이라 부르지 않는다.${rq3 && kpi ? " 사람 300건 라벨링이 기획안에서 남은 마지막 항목이다." : ""} 라벨링은 tools/labeling/index.html 도구로 할 수 있다.`],
              ...(c6Reverse ? [["역방향 신호 재검증", "분류 모델 계열 지수의 6개월 역방향 연관은 사전 지수와 본문 발췌 지수에서는 이어지지 않았고, 같은 제목 점수를 쓰는 지수끼리는 독립이 아니다. 사람 라벨로 측정 타당도를 가린 뒤, 새 기간과 사전 등록한 기준으로만 다시 검정한다."]] : []),
              s0Fragile
                ? ["독립 시험", "새로 쌓이는 월로 미열람 시험 구간을 만들어, 2022년 이후에도 어떤 모델이 과거 평균을 이기는지(예: B0 트리)를 학습 시작 시점과 기준선 정의를 사전 등록해 확인한다. 6개월 S0 신호는 학습 이력에 따라 사라졌으므로 가설로도 약하다."]
                : ["독립 시험", "새로 쌓이는 월로 미열람 시험 구간을 만들어, 6개월 S0 트리 모델이 과거 평균보다 낫다는 탐색적 신호를 사전 등록한 기준으로 다시 확인한다."],
              ...(ss ? [["신호 탐색 결과를 새 자료로 확인", "신호 탐색에서 보정을 통과한 비교 가운데 가짜 변수 검사까지 통과한 것은 거래량 한 가지뿐이다. 이 신호를 새로 쌓이는 월과 사전 등록한 기준으로만 다시 확인하고, 가짜 변수 검사와 1개월 지연 검사를 함께 한다."]] : []),
              ["블록 수 확보", "예측 기간을 줄이거나 시험 기간을 늘려 비중첩 블록 5개 이상을 확보한 뒤 신뢰구간을 계산한다."],
              rq3
                ? ["RQ3 재검정", lc?.rq3
                  ? `위치 개체명으로 서울 공통 값 비율을 ${fmt.share1(lc.fallbackAfter)}까지 낮춘 재검정(p = ${fmt.d3(lc.rq3.joint_wald.p_value)})은 사후 탐색적이다. 위치 배정의 정확도를 사람이 검증한 뒤, 사전 등록한 기준으로 유형 × 뉴스 상호작용을 새 기간에서 다시 검정한다.`
                  : "구별 뉴스를 충분히 확보해 서울 공통 값 비율을 낮춘 뒤, 사전 등록한 기준으로 유형 × 뉴스 상호작용을 다시 검정한다. 지금은 구별 뉴스 효과를 식별할 수 없다."]
                : ["RQ3 검정", "구 유형 × 뉴스 상호작용을 사전 정의 실험으로 넣어 기획안의 RQ3를 검정한다."],
              kpi
                ? ["의사결정 연결", "KPI는 모델이 항상 ‘매수’를 내 성립하지 않았다. 하락기를 학습에 포함하고 미열람 시험 구간에서 매수·전세를 가려내는지 확인한 뒤, 비용 계산기의 손익분기율과 비교하는 판정을 확률과 범위로 제시한다."]
                : ["의사결정 연결", "예측 구간이 검증되면 비용 계산기의 손익분기율과 비교하는 판정을 추가하되, 확률과 범위로 제시한다."],
            ].map(([k, v], i) => (
              <li key={k} className="flex gap-3">
                <span className="tnum grid size-6 shrink-0 place-items-center rounded-sm border border-accent font-serif text-xs font-bold text-accent">{i + 1}</span>
                <span>
                  <strong className="text-ink">{k}</strong> <span className="text-ink-2">— {v}</span>
                </span>
              </li>
            ))}
          </ol>
        </Panel>
      </div>

      <Disclosure title="실행 기록에 남은 한계 문장 보기" className="mt-6">
        <div className="space-y-3 text-sm text-ink-2">
          <p className="text-xs text-muted">
            주 연구 실행({bundle.run.run_id})과 실험 기록에 저장된 한계입니다. 유튜브 댓글은 이 실행 뒤 별도 사전 설정(docs/youtube-aux-protocol.md)으로 보조 분석을
            마쳤으므로, 당시의 ‘유튜브 제외’ 문장 대신 현재 상태를 적었습니다.
          </p>
          <ul className="list-disc space-y-1 pl-5">
            {currentLimitations.map((l) => (
              <li key={l}>{l}</li>
            ))}
          </ul>
        </div>
      </Disclosure>

      <Caveat className="mt-6" title="이 발표의 결론을 쓰는 법">
        이 결과는 데이터과학 수업의 재현 가능한 회고 워크벤치입니다. 미래 가격 보장이나 투자 판단의 근거가 아니며, 어느 구도 ‘지금 사야 할 곳’으로 제시하지 않습니다.
      </Caveat>
    </>
  );
}
