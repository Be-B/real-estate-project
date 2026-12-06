import { useEffect, useMemo } from "react";
import { Link, useLocation, useParams as useRouteParams } from "react-router";
import { TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, DownloadCsv, DownloadJson, KeyValueList, Panel } from "@/components/common";
import { TopBar } from "@/components/Shell";
import { Select } from "@/components/ui/select";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { FEATURE_LABELS } from "@/lib/data";
import { fmt, monthLabel } from "@/lib/format";
import { useFilters } from "@/lib/state";
import { cn } from "@/lib/utils";
import { MapExplorer } from "@/sections/MapExplorer";
import { PriceAndJeonse, QualityTable, RatesAndVolume, SelectedDownload, SelectedSummary, useSelectedRows } from "@/sections/Market";
import { PredictionPanel } from "@/steps/Step6Models";

const TABS = [
  { id: "market", label: "지도·시장" },
  { id: "news", label: "뉴스·댓글" },
  { id: "models", label: "모델 결과" },
  { id: "research", label: "연구 진단" },
  { id: "data", label: "실행·출처" },
] as const;

type TabId = (typeof TABS)[number]["id"];

/** Q&A mode: explorer screens with shared 구·기간 filters and CSV downloads. */
export function Explore() {
  const { tab } = useRouteParams();
  const { search } = useLocation();
  const active: TabId = TABS.some((t) => t.id === tab) ? (tab as TabId) : "market";
  useEffect(() => {
    document.title = `탐색 모드 · ${TABS.find((t) => t.id === active)?.label} · 서울 주거 의사결정 워크벤치`;
  }, [active]);

  return (
    <div className="min-h-dvh">
      <TopBar mode="explore" />
      <main className="mx-auto w-full max-w-[1180px] px-4 pb-16 pt-6 sm:px-6 sm:pt-8 lg:px-10">
        <header className="mb-5">
          <h1 className="text-2xl font-bold tracking-[-0.02em] text-ink sm:text-3xl">탐색 모드</h1>
          <p className="mt-1 max-w-[68ch] text-sm text-ink-2">
            질의응답용 화면입니다. 관심 구와 기간을 바꾸면 모든 탭이 함께 바뀌고 주소에 저장됩니다. 내려받는 CSV에는 실행 ID·예시 여부·단위가 열로 함께 들어갑니다.
          </p>
          <a href="#/label" className="mt-1 inline-block text-xs text-muted underline underline-offset-4 hover:text-ink">
            평가자용 라벨링 화면(개인 링크 필요)
          </a>
        </header>
        <FilterBar />
        <nav aria-label="탐색 화면" className="scrollbar-none -mx-1 mt-5 flex gap-1 overflow-x-auto border-b border-line px-1">
          {TABS.map((t) => (
            <Link
              key={t.id}
              to={`/explore/${t.id}${search}`}
              aria-current={active === t.id ? "page" : undefined}
              className={cn(
                "-mb-px shrink-0 whitespace-nowrap border-b-2 px-3 py-2.5 text-sm font-medium",
                active === t.id ? "border-accent text-ink" : "border-transparent text-muted hover:text-ink",
              )}
            >
              {t.label}
            </Link>
          ))}
        </nav>
        <div className="space-y-6 pt-6">
          {active === "market" && <MarketTab />}
          {active === "news" && <NewsTab />}
          {active === "models" && <ModelsTab />}
          {active === "research" && <ResearchTab />}
          {active === "data" && <DataTab />}
        </div>
      </main>
    </div>
  );
}

function FilterBar() {
  const { names, months, gu, start, end, setGu, setRange } = useFilters();
  const monthOptions = useMemo(() => [...months].reverse().map((m) => ({ value: m, label: monthLabel(m) })), [months]);
  return (
    <div className="grid gap-3 rounded-2xl border border-line bg-surface p-4 sm:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
      <Select id="f-gu" label="관심 구" value={gu} onValueChange={setGu} options={names.map((n) => ({ value: n, label: n }))} />
      <Select id="f-start" label="시작 월" value={start} onValueChange={(v) => setRange(v, end)} options={monthOptions} />
      <Select id="f-end" label="끝 월" value={end} onValueChange={(v) => setRange(start, v)} options={monthOptions} />
      <SelectedDownload label="선택 구·기간 CSV" />
    </div>
  );
}

function MarketTab() {
  return (
    <>
      <Panel title="서울 25개 구 비교">
        <MapExplorer />
      </Panel>
      <Panel title="선택 구 요약">
        <SelectedSummary />
      </Panel>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel>
          <PriceAndJeonse />
        </Panel>
        <Panel>
          <RatesAndVolume />
        </Panel>
      </div>
      <Panel title="선택 구 품질">
        <QualityTable />
      </Panel>
    </>
  );
}

function NewsTab() {
  const { bundle } = useWorkbench();
  const t = useChartTheme();
  const { gu } = useFilters();
  const rows = useSelectedRows();
  const aux = bundle.youtube_aux;
  return (
    <>
      <Caveat>{bundle.news.notice} 기사 수는 해당 구를 제목에서 언급한 기사만 셉니다.</Caveat>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel>
          <ChartBlock title={`${gu} 제목 언급 기사 수`}>
            <TimeSeriesChart data={rows} series={[{ key: "news_count", label: "기사 수(건)", kind: "bar", color: t.series[0] }]} height={220} yUnit="건" ariaLabel={`${gu} 월별 기사 수`} />
          </ChartBlock>
        </Panel>
        <Panel>
          <ChartBlock title={`${gu}에 쓰인 가격 방향 지수 (미검증)`} description="구 기사 10건 미만인 달은 서울 월 값입니다. 출처는 표에서 확인하세요.">
            <TimeSeriesChart data={rows} series={[{ key: "news_tone", label: "방향 지수", color: t.series[0] }]} height={220} refY={0} yDomain={[-1, 1]} ariaLabel={`${gu} 월별 방향 지수`} />
          </ChartBlock>
        </Panel>
      </div>
      <Panel
        title={`${gu} 뉴스 집계 표`}
        actions={<DownloadCsv rows={rows.map((r) => ({ gu, month: r.month, news_count: r.news_count, news_tone: r.news_tone, tone_source: r.tone_source, scored_share: r.scored_share }))} filename={`news_${gu}_${bundle.run.run_id}.csv`} />}
      >
        <DataTable
          caption="뉴스 집계"
          rows={rows.map((r) => ({ 월: r.month, "기사 수": r.news_count, "방향 지수": r.news_tone, 출처: String(r.tone_source ?? "").startsWith("seoul") ? "서울 대체" : r.tone_source === "missing" ? "없음" : "구", "점수 비율": r.scored_share }))}
          columns={[
            { key: "월", label: "월" },
            { key: "기사 수", label: "기사 수", align: "right" },
            { key: "방향 지수", label: "방향 지수", align: "right" },
            { key: "출처", label: "지수 출처" },
            { key: "점수 비율", label: "점수 확인 비율", align: "right" },
          ]}
          maxHeight={360}
        />
      </Panel>
      {aux?.monthly_index && (
        <Panel title="유튜브 댓글 월 지수 (보조, 미검증)" description={aux.notice} actions={<DownloadCsv rows={aux.monthly_index} filename={`youtube_monthly_index_${bundle.run.run_id}.csv`} />}>
          <DataTable
            caption="댓글 월 지수"
            rows={aux.monthly_index.map((r) => ({ 월: r.month, 지수: r.yt_tone, "사용 댓글": r.yt_comment_count ?? null }))}
            columns={[
              { key: "월", label: "월" },
              { key: "지수", label: "P(긍정) − P(부정)", align: "right" },
              { key: "사용 댓글", label: "사용 댓글 수", align: "right" },
            ]}
            maxHeight={320}
          />
        </Panel>
      )}
    </>
  );
}

function ModelsTab() {
  const { bundle } = useWorkbench();
  const rolling = bundle.experiment.rolling_validation;
  const horizonRows = (bundle.horizons?.horizons ?? []).flatMap((h) =>
    [
      ...h.vs_mean_baseline.map((c) => ({ c, comparison: "과거 평균" })),
      ...h.news_vs_b0.map((c) => ({ c, comparison: `같은 모델 ${c.reference_group ?? "B0"}` })),
    ].map(({ c, comparison }) => ({
      horizon_months: h.horizon_months,
      comparison,
      model: c.model,
      feature_group: c.feature_group,
      mean_error_difference_pp: c.mean_error_difference_pp,
      ci_95_low: c.ci_95 ? c.ci_95[0] : null,
      ci_95_high: c.ci_95 ? c.ci_95[1] : null,
      effective_nonoverlap_blocks: c.effective_nonoverlap_blocks ?? null,
      status: c.status ?? null,
    })),
  );
  const auxMetrics = (bundle.youtube_aux?.experiments ?? []).flatMap((e) => (e.metrics ?? []).map((m) => ({ ...m, horizon_months: e.horizon_months })));
  return (
    <>
      <Panel
        title="holdout 지표 전체"
        description="저장된 실행의 전체 시험 표본 지표입니다. 관심 구·기간 필터는 종합 지표에 적용하지 않습니다."
        actions={<DownloadCsv rows={bundle.metrics as unknown as Record<string, unknown>[]} filename={`metrics_${bundle.run.run_id}.csv`} label="실험 지표 CSV" />}
      >
        <DataTable
          caption="holdout 지표"
          rows={bundle.metrics.map((m) => ({ 모델: m.model, 변수군: m.feature_group, MAE: m.mae_pp, RMSE: m.rmse_pp, R2: m.r2 ?? null, 학습: m.n_train ?? null, 시험: m.n_test }))}
          columns={[
            { key: "모델", label: "모델" },
            { key: "변수군", label: "변수군" },
            { key: "MAE", label: "MAE(%p)", align: "right" },
            { key: "RMSE", label: "RMSE(%p)", align: "right" },
            { key: "R2", label: "R²", align: "right" },
            { key: "학습", label: "학습 행", align: "right" },
            { key: "시험", label: "시험 행", align: "right" },
          ]}
        />
      </Panel>
      {rolling && (
        <Panel
          title="학습 구간 반복 검증"
          description="고정 설정의 탐색 진단입니다. fold의 목표 기간이 겹칠 수 있어 독립 표본이나 유의성 검정으로 해석하지 않습니다."
          actions={<DownloadCsv rows={rolling.summary as unknown as Record<string, unknown>[]} filename={`rolling_summary_${bundle.run.run_id}.csv`} label="반복 검증 CSV" />}
        >
          <DataTable
            caption="반복 검증 요약"
            rows={rolling.summary.map((r) => ({ 모델: r.model, 변수군: r.feature_group, MAE: r.mae_pp, RMSE: r.rmse_pp, 행: r.n_test, "기준선보다 낮은 회차": `${r.fold_wins_against_mean} / ${r.folds}` }))}
            columns={[
              { key: "모델", label: "모델" },
              { key: "변수군", label: "변수군" },
              { key: "MAE", label: "합산 MAE(%p)", align: "right" },
              { key: "RMSE", label: "합산 RMSE(%p)", align: "right" },
              { key: "행", label: "평가 행", align: "right" },
              { key: "기준선보다 낮은 회차", label: "과거 평균보다 낮은 회차", align: "right" },
            ]}
          />
        </Panel>
      )}
      <PredictionPanel />
      {horizonRows.length > 0 && (
        <Panel
          title="예측 기간 재분석 (6·12개월, 탐색적)"
          description={bundle.horizons?.notice}
          actions={<DownloadCsv rows={horizonRows} filename={`horizon_comparisons_${bundle.run.run_id}.csv`} label="재분석 비교 CSV" />}
        >
          <DataTable
            caption="예측 기간 재분석 비교"
            rows={horizonRows.map((r) => ({ 기간: `${r.horizon_months}개월`, 비교: r.comparison, 설정: `${r.feature_group} ${r.model}`, 차이: r.mean_error_difference_pp, 구간: r.ci_95_low === null ? `보류 (블록 ${r.effective_nonoverlap_blocks}개)` : `[${Number(r.ci_95_low).toFixed(3)}, ${Number(r.ci_95_high).toFixed(3)}]` }))}
            columns={[
              { key: "기간", label: "예측 기간" },
              { key: "비교", label: "비교 대상" },
              { key: "설정", label: "설정" },
              { key: "차이", label: "오차 차이(%p)", align: "right", render: (r) => fmt.pp3(r["차이"] as number) },
              { key: "구간", label: "95% 블록 구간" },
            ]}
            maxHeight={380}
          />
        </Panel>
      )}
      {auxMetrics.length > 0 && (
        <Panel title="보조 실험 Y1 지표 (6·12개월)" actions={<DownloadCsv rows={auxMetrics} filename={`youtube_aux_metrics_${bundle.run.run_id}.csv`} label="보조 지표 CSV" />}>
          <DataTable
            caption="보조 실험 지표"
            rows={auxMetrics.map((m) => ({ 기간: `${m.horizon_months}개월`, 모델: m.model, 변수군: m.feature_group, MAE: m.mae_pp, RMSE: m.rmse_pp, 시험: m.n_test }))}
            columns={[
              { key: "기간", label: "예측 기간" },
              { key: "모델", label: "모델" },
              { key: "변수군", label: "변수군" },
              { key: "MAE", label: "MAE(%p)", align: "right" },
              { key: "RMSE", label: "RMSE(%p)", align: "right" },
              { key: "시험", label: "시험 행", align: "right" },
            ]}
            maxHeight={360}
          />
        </Panel>
      )}
    </>
  );
}

function ResearchTab() {
  const { bundle } = useWorkbench();
  const r = bundle.research;
  const perm = r.diagnostics.permutation_importance;
  return (
    <>
      <Panel
        title="순열 중요도"
        description={`이미 확인한 시험 표본에서 피처를 ${perm.repeats}회 섞었을 때의 MAE 증가. ${perm.note}`}
        actions={<DownloadCsv rows={perm.rows as unknown as Record<string, unknown>[]} filename={`permutation_importance_${bundle.run.run_id}.csv`} />}
      >
        <DataTable
          caption="순열 중요도"
          rows={perm.rows.map((p) => ({ 모델: p.model, 변수군: p.feature_group, 피처: FEATURE_LABELS[p.feature] ?? p.feature, "MAE 증가": p.mae_increase_pp, 표준편차: p.repeat_std_pp }))}
          columns={[
            { key: "모델", label: "모델" },
            { key: "변수군", label: "변수군" },
            { key: "피처", label: "피처" },
            { key: "MAE 증가", label: "MAE 증가(%p)", align: "right" },
            { key: "표준편차", label: "반복 표준편차", align: "right" },
          ]}
          maxHeight={380}
        />
      </Panel>
      <Panel title="세그먼트 오차" actions={<DownloadCsv rows={r.segment_errors as unknown as Record<string, unknown>[]} filename={`segment_errors_${bundle.run.run_id}.csv`} />}>
        <DataTable caption="세그먼트 오차" rows={r.segment_errors as unknown as Record<string, unknown>[]} columns={[
          { key: "dimension", label: "기준" },
          { key: "segment", label: "구간" },
          { key: "model", label: "모델" },
          { key: "feature_group", label: "변수군" },
          { key: "rows", label: "행", align: "right" },
          { key: "mae_pp", label: "MAE", align: "right" },
        ]} maxHeight={360} />
      </Panel>
      <Panel title="구 유형 배정" actions={<DownloadCsv rows={r.clustering.assignments as unknown as Record<string, unknown>[]} filename={`cluster_assignments_${bundle.run.run_id}.csv`} />}>
        <DataTable caption="구 유형 배정" rows={r.clustering.assignments as unknown as Record<string, unknown>[]} columns={[
          { key: "gu", label: "구" },
          { key: "cluster_name", label: "유형" },
          { key: "pc1", label: "PC1", align: "right" },
          { key: "pc2", label: "PC2", align: "right" },
        ]} maxHeight={360} />
      </Panel>
      <Panel title="RQ1 탐색 검정 원자료" actions={<DownloadJson value={r.news_hypothesis} filename={`rq1_news_hypothesis_${bundle.run.run_id}.json`} label="JSON" />}>
        <KeyValueList
          items={[
            ["양(+) / 음(−) 월", `${r.news_hypothesis.positive_months} / ${r.news_hypothesis.negative_months}`],
            ["평균 차이", fmt.pp2(r.news_hypothesis.difference_pp)],
            ["Welch 단순 구간", fmt.ci(r.news_hypothesis.welch_ci_95_naive)],
            ["블록 구간", fmt.ci(r.news_hypothesis.block_ci_95)],
            ["상태", r.news_hypothesis.status],
          ]}
        />
      </Panel>
    </>
  );
}

function DataTab() {
  const { bundle } = useWorkbench();
  const run = bundle.run;
  return (
    <>
      <Panel title="현재 실행" actions={<DownloadJson value={bundle.run} filename={`run_${run.run_id}.json`} label="실행 정보 JSON" />}>
        <KeyValueList
          items={[
            ["실행 ID", run.run_id],
            ["설명", run.label ?? "—"],
            ["예시 모드", run.is_demo ? "예 (합성 자료)" : "아니오"],
            ["자료 기준", String(run.data_as_of ?? "").slice(0, 19)],
            ["생성", String(run.created_at ?? "").slice(0, 19)],
            ["정보 모드", run.information_mode ?? "—"],
            ["패널 행", fmt.int(run.row_count)],
            ["미구현", (run.not_implemented ?? []).join(", ")],
          ]}
        />
        <p className="mt-3 text-sm text-ink-2">{run.notice}</p>
      </Panel>
      <Panel title="자료 출처와 접근 상태">
        <DataTable
          caption="자료 출처"
          rows={bundle.sources.map((s) => ({ ...s, 상태: s.implemented ? "연결 구현" : "회원 export 사용" }))}
          columns={[
            { key: "name", label: "자료" },
            { key: "access", label: "접근" },
            { key: "coverage", label: "범위" },
            { key: "상태", label: "상태" },
            { key: "note", label: "참고" },
            {
              key: "url",
              label: "공식 링크",
              render: (r) => (
                <a href={String(r.url)} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2">
                  열기
                </a>
              ),
            },
          ]}
        />
      </Panel>
      <Panel title="공개 파일 SHA-256">
        <DataTable
          caption="파일 해시"
          rows={Object.entries(run.files_sha256 ?? {}).map(([file, sha]) => ({ 파일: file, SHA256: sha }))}
          columns={[
            { key: "파일", label: "파일" },
            { key: "SHA256", label: "SHA-256", className: "font-mono text-xs break-all" },
          ]}
        />
      </Panel>
    </>
  );
}
