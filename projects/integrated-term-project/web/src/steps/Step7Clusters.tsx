import { useMemo } from "react";
import { HBarChart, ScatterPlot } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, Legend, Panel, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { MapLegend, SeoulMap, type MapDatum } from "@/components/SeoulMap";
import { Select } from "@/components/ui/select";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { rq3Summary } from "@/lib/derived";
import { fmt } from "@/lib/format";
import { useFilters, useParam } from "@/lib/state";
import { MapAttribution } from "@/sections/MapExplorer";
import { Rq3Panel } from "@/sections/PlanExtras";

const DIMENSION_LABEL: Record<string, string> = { cluster_name: "구 유형", origin_year: "예측 기준 연도", realized_regime: "실현 국면" };

export function Step7Clusters() {
  const { bundle, geo } = useWorkbench();
  const t = useChartTheme();
  const { gu, setGu } = useFilters();
  const c = bundle.research.clustering;
  const seg = bundle.research.segment_errors;
  const colorOf = (cluster: number) => t.series[(cluster - 1) % t.series.length];
  const profiles = [...c.profiles].sort((a, b) => a.cluster - b.cluster);
  const byType = (name: string) => c.assignments.filter((a) => a.cluster_name === name).map((a) => a.gu);
  const premium = [...profiles].sort((a, b) => b.mean_price_per_m2 - a.mean_price_per_m2)[0];
  const others = profiles.filter((p) => p.cluster !== premium.cluster);
  const selected = c.assignments.find((a) => a.gu === gu);
  const rq3 = rq3Summary(bundle.plan_tests);

  const mapData: MapDatum[] = c.assignments.map((a) => ({
    gu_code: a.gu_code,
    gu: a.gu,
    value: null,
    trade: null,
    status: "available",
    category: { name: a.cluster_name, color: colorOf(a.cluster) },
  }));

  const segModels = useMemo(() => {
    const seen = new Map<string, string>();
    for (const s of seg) seen.set(`${s.model}|${s.feature_group}`, s.feature_group === "baseline" ? s.model : `${s.feature_group} · ${s.model}`);
    return [...seen.entries()].map(([value, label]) => ({ value, label }));
  }, [seg]);
  const [rawModel, setModel] = useParam("sm");
  const segKey = segModels.some((m) => m.value === rawModel) ? (rawModel as string) : "XGBoost|B1";
  const [model, group] = segKey.split("|");
  const segRows = seg
    .filter((s) => s.dimension === "cluster_name" && s.model === model && s.feature_group === group)
    .sort((a, b) => a.segment.localeCompare(b.segment, "ko"))
    .map((s) => ({ ...s, label: `${s.segment} (${s.rows}행)` }));
  const xgb = seg.filter((s) => s.dimension === "cluster_name" && s.model === "XGBoost" && s.feature_group === "B1");
  const xgbPremium = xgb.find((s) => s.segment === premium.cluster_name);
  const xgbOthers = xgb.filter((s) => s.segment !== premium.cluster_name);

  return (
    <>
      <StepHeader n={7} />
      <Takeaways
        items={[
          {
            figure: `K = ${c.selected_k}`,
            text: (
              <>
                <Term id="kmeans" />, seed {c.stability_repeats}회 평균 <Term id="ari">ARI</Term> {fmt.d3(c.selected_mean_pairwise_ari)}, silhouette {fmt.d3(c.selected_silhouette)}. ARI 0.7 이상 후보 중 silhouette이 가장 큰 K입니다.
              </>
            ),
            source: "연구 진단 · 군집 안정성",
          },
          {
            figure: `${premium.cluster_name} · ${premium.district_count}개 구`,
            text: `면적당 가격 평균 ${fmt.int(premium.mean_price_per_m2)}만원/㎡, 전세가율 ${fmt.share1(premium.mean_jeonse_ratio)}, 변동성 ${fmt.d1(premium.return_volatility)}%. 다른 유형(${others.map((o) => `${fmt.int(o.mean_price_per_m2)}`).join(", ")}만원/㎡)과 뚜렷이 갈립니다.`,
            source: "연구 진단 · 유형 프로파일",
          },
          {
            figure: `PC1 ${fmt.share1(c.pca_explained_variance_ratio[0])} · PC2 ${fmt.share1(c.pca_explained_variance_ratio[1])}`,
            text: "네 특성을 두 축으로 줄였을 때의 설명분산. 두 축이 전체 변동의 대부분을 담습니다.",
            source: "연구 진단 · 주성분 분석",
          },
          {
            figure: `${fmt.d1(xgbPremium?.mae_pp)} vs ${xgbOthers.map((s) => fmt.d1(s.mae_pp)).join("·")}%p`,
            text: `XGBoost B1의 유형별 holdout MAE. ${premium.cluster_name}의 오차가 가장 작았습니다.${rq3 ? ` 유형 × 뉴스 상호작용 검정은 아래 RQ3 절에서 다룹니다(주 분석 p = ${fmt.d3(rq3.primary.joint_wald.p_value)}).` : " 유형 × 뉴스 상호작용 검정은 이번 결과 범위에 없습니다."}`,
            source: "연구 진단 · 유형별 오차",
          },
        ]}
      />

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <Panel title="구 유형 지도" description="구를 누르면 오른쪽 PCA 그림과 다른 단계의 선택 구가 함께 바뀝니다.">
          <ReadingGuide className="mb-3" items={["색 = 구 유형입니다. 같은 색 구끼리 학습 기간의 가격·전세가율·거래량·변동성이 비슷했습니다.", "색의 순서나 진하기는 순위가 아닙니다. ‘좋은 구·나쁜 구’ 구분이 아닙니다."]} />
          <SeoulMap geo={geo} data={mapData} selectedGu={gu} onSelect={setGu} unit="" compact ariaLabel="학습 기간 특성으로 나눈 서울 25개 구 유형 지도" />
          <div className="mt-3 space-y-2">
            <MapLegend data={mapData} unit="" categorical={profiles.map((p) => ({ name: `${p.cluster_name} (${p.district_count}개 구)`, color: colorOf(p.cluster) }))} />
            <MapAttribution />
          </div>
        </Panel>
        <Panel>
          <ChartBlock
            title={
              <>
                <Term id="pca" /> 두 축 위의 25개 구
              </>
            }
            howToRead={[
              "점 하나 = 구 하나입니다. 가까이 있는 점일수록 학습 기간 특성이 비슷합니다. 색은 지도와 같은 유형입니다.",
              "두 축은 네 가지 특성을 정보가 많은 두 방향으로 줄인 것이고, 괄호 안 비율은 그 축이 담은 정보의 몫입니다. 축 자체의 단위는 해석하지 않습니다.",
            ]}
            description={selected ? `선택한 ${gu}는 ${selected.cluster_name}입니다.` : undefined}
            legend={<Legend items={profiles.map((p) => ({ label: p.cluster_name, color: colorOf(p.cluster), kind: "dot" }))} />}
          >
            <ScatterPlot
              groups={profiles.map((p) => ({
                name: p.cluster_name,
                color: colorOf(p.cluster),
                points: c.assignments.filter((a) => a.cluster === p.cluster).map((a) => ({ x: a.pc1, y: a.pc2, label: a.gu, emphasis: a.gu === gu })),
              }))}
              xLabel={`PC1 (${fmt.share1(c.pca_explained_variance_ratio[0])})`}
              yLabel={`PC2 (${fmt.share1(c.pca_explained_variance_ratio[1])})`}
              height={330}
              ariaLabel="구 유형별 PCA 산점도"
            />
          </ChartBlock>
        </Panel>
      </div>

      <Panel className="mt-6" title="유형 프로파일" description={`학습 기간 ${c.training_start}~${c.training_end_actual}의 구별 특성 평균. ${c.model_use}.`}>
        <DataTable
          caption="유형 프로파일"
          rows={profiles.map((p) => ({
            유형: p.cluster_name,
            구수: p.district_count,
            가격: p.mean_price_per_m2,
            전세가율: fmt.share1(p.mean_jeonse_ratio),
            거래: p.mean_trade_cnt,
            변동성: p.return_volatility,
            구: byType(p.cluster_name).join(", "),
          }))}
          columns={[
            {
              key: "유형",
              label: "유형",
              className: "whitespace-nowrap font-medium",
              render: (r) => {
                const p = profiles.find((x) => x.cluster_name === r["유형"]);
                return (
                  <span className="flex items-center gap-1.5">
                    <span className="inline-block size-2.5 rounded-[3px]" style={{ background: colorOf(p?.cluster ?? 1) }} aria-hidden />
                    {String(r["유형"])}
                  </span>
                );
              },
            },
            { key: "구수", label: "구 수", align: "right" },
            { key: "가격", label: "가격(만원/㎡)", align: "right", render: (r) => fmt.int(r["가격"] as number) },
            { key: "전세가율", label: "전세가율", align: "right" },
            { key: "거래", label: "월 거래(건)", align: "right", render: (r) => fmt.d1(r["거래"] as number) },
            { key: "변동성", label: "변동성(%)", align: "right", render: (r) => fmt.d2(r["변동성"] as number) },
            { key: "구", label: "포함 구" },
          ]}
        />
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <Panel
          title="유형별 holdout 오차"
          actions={<Select id="seg-model" label="모델·변수군" value={segKey} onValueChange={(v) => setModel(v === "XGBoost|B1" ? null : v)} options={segModels} className="w-52" />}
        >
          <ChartBlock
            title={`${group === "baseline" ? model : `${group} ${model}`}의 구 유형별 MAE (%p)`}
            footnote="유형은 기술 통계와 세그먼트 오차에만 쓰고 예측 피처나 지역 순위로 쓰지 않았습니다."
            howToRead={["막대 = 그 유형에 속한 구·월에서의 평균 오차(MAE, %p)입니다. 짧을수록 그 유형에서 덜 틀렸습니다. 괄호 안은 평가한 행 수입니다."]}
            table={
              <DataTable
                caption="세그먼트 오차 전체"
                rows={seg.map((s) => ({ 기준: DIMENSION_LABEL[s.dimension] ?? s.dimension, 구간: s.segment, 설정: s.feature_group === "baseline" ? s.model : `${s.feature_group} ${s.model}`, 행: s.rows, MAE: s.mae_pp, RMSE: s.rmse_pp }))}
                columns={[
                  { key: "기준", label: "나눈 기준" },
                  { key: "구간", label: "구간" },
                  { key: "설정", label: "설정" },
                  { key: "행", label: "행", align: "right" },
                  { key: "MAE", label: "MAE", align: "right" },
                  { key: "RMSE", label: "RMSE", align: "right" },
                ]}
                maxHeight={320}
              />
            }
            tableLabel="연도·실현 국면별 오차까지 보기"
          >
            <HBarChart
              data={segRows}
              categoryKey="label"
              valueKey="mae_pp"
              colorFor={(r) => colorOf(profiles.find((p) => p.cluster_name === r.segment)?.cluster ?? 1)}
              valueFormatter={(v) => v.toFixed(1)}
              domain={[0, "auto"]}
              categoryWidth={110}
              ariaLabel="구 유형별 holdout MAE"
            />
          </ChartBlock>
        </Panel>
        <Panel
          title="K 선택 근거"
          description={
            <>
              안정성(<Term id="ari">ARI</Term> ≥ 0.7)을 먼저 요구하고, 그중 silhouette이 큰 K를 골랐습니다.
            </>
          }
        >
          <DataTable
            caption="K 후보"
            rows={c.candidates.map((k) => ({ K: k.k, silhouette: k.silhouette, ARI: k.mean_pairwise_ari, 안정: k.stable ? "통과" : "미달" }))}
            columns={[
              { key: "K", label: "K", align: "right" },
              { key: "silhouette", label: "silhouette", align: "right", render: (r) => fmt.d3(r.silhouette as number) },
              { key: "ARI", label: "평균 ARI", align: "right", render: (r) => fmt.d3(r.ARI as number) },
              { key: "안정", label: "안정성" },
            ]}
            highlight={(r) => r.K === c.selected_k}
          />
          <p className="mt-3 text-sm text-ink-2">K = 4는 silhouette이 더 높았지만 seed에 따라 구 배정이 흔들려(ARI {fmt.d3(c.candidates.find((k) => k.k === 4)?.mean_pairwise_ari)}) 제외했습니다.</p>
        </Panel>
      </div>

      <Rq3Panel />

      <Caveat className="mt-6" title="RQ3 범위">
        {rq3
          ? "유형별 뉴스 계수와 유형 × 뉴스 상호작용 검정은 위 탐색적 분석으로 수행했지만, 구별 뉴스가 거의 없어 유형 간 차이를 구별 뉴스 효과로 읽을 수 없습니다. 특정 유형을 매수 유불리로 해석하지 않습니다."
          : "기획안의 ‘유형별 뉴스 계수 비교와 유형 × 뉴스 상호작용 검정’은 수행하지 않았습니다. 여기서는 유형을 기술하고 유형별 오차를 비교했을 뿐이며, 특정 유형을 매수 유불리로 해석하지 않습니다."}
      </Caveat>
    </>
  );
}
