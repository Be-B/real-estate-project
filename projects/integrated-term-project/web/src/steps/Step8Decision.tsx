import { useEffect, useId, useState } from "react";
import { TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, Panel, Stat, Takeaways } from "@/components/common";
import { Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { Button } from "@/components/ui/button";
import { Disclosure } from "@/components/ui/disclosure";
import { useChartTheme } from "@/lib/chartTheme";
import { compareInterest, compareScenarios, DecisionInputError, sensitivityCurve } from "@/lib/decision";
import { kpiSummary } from "@/lib/derived";
import { useWorkbench } from "@/lib/context";
import { fmt } from "@/lib/format";
import { KpiPanel } from "@/sections/PlanExtras";
import { numberParam, useParams } from "@/lib/state";

const MONEY_MAX = 1_000_000;

interface FieldSpec {
  key: string;
  label: string;
  unit: "만원" | "%";
  fallback: number;
  min?: number;
  max?: number;
  step: number;
}

const BASE_FIELDS: FieldSpec[] = [
  { key: "pp", label: "매수가", unit: "만원", fallback: 80_000, step: 1_000 },
  { key: "dep", label: "전세보증금", unit: "만원", fallback: 60_000, step: 1_000 },
  { key: "eq", label: "자기자본", unit: "만원", fallback: 40_000, step: 1_000 },
  { key: "pr", label: "매수대출 연이율", unit: "%", fallback: 4.0, max: 100, step: 0.1 },
  { key: "rr", label: "전세대출 연이율", unit: "%", fallback: 4.0, max: 100, step: 0.1 },
];

const EXTRA_FIELDS: FieldSpec[] = [
  { key: "buyfee", label: "지금 매수의 취득·거래 비용", unit: "만원", fallback: 0, step: 100 },
  { key: "rentfee", label: "전세 계약·이사 비용", unit: "만원", fallback: 0, step: 100 },
  { key: "holding", label: "매수 후 연간 보유 비용", unit: "만원", fallback: 0, step: 100 },
  { key: "futurefee", label: "24개월 뒤 매수의 거래 비용", unit: "만원", fallback: 0, step: 100 },
  { key: "opportunity", label: "남는 자기자본의 연 단리 수익률 가정", unit: "%", fallback: 0, max: 100, step: 0.1 },
  { key: "safety", label: "참고 안전 여유", unit: "%", fallback: 2, max: 30, step: 0.5 },
];

const ASSUMED: FieldSpec = { key: "assumed", label: "24개월 가격 변동률 가정", unit: "%", fallback: 0, min: -90, max: 100, step: 1 };

function fieldValue(spec: FieldSpec, params: URLSearchParams) {
  return numberParam(params.get(spec.key), spec.fallback, spec.min ?? 0, spec.max ?? MONEY_MAX);
}

function NumberField({ spec, value, onCommit }: { spec: FieldSpec; value: number; onCommit: (v: number | null) => void }) {
  const id = useId();
  const [text, setText] = useState(String(value));
  const [invalid, setInvalid] = useState(false);
  useEffect(() => {
    setText(String(value));
    setInvalid(false);
  }, [value]);
  const min = spec.min ?? 0;
  const max = spec.max ?? MONEY_MAX;
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-xs font-medium text-ink-2">
        {spec.label}
      </label>
      <div className="flex h-11 items-center rounded-lg border border-line-strong bg-surface focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-ring">
        <input
          id={id}
          type="number"
          inputMode="decimal"
          className="tnum h-full min-w-0 flex-1 bg-transparent px-3 text-right text-base text-ink outline-none"
          value={text}
          min={min}
          max={max}
          step={spec.step}
          aria-invalid={invalid}
          aria-describedby={invalid ? `${id}-err` : undefined}
          onChange={(e) => {
            setText(e.target.value);
            const n = Number(e.target.value);
            const ok = e.target.value.trim() !== "" && Number.isFinite(n) && n >= min && n <= max;
            setInvalid(!ok);
            if (ok) onCommit(n === spec.fallback ? null : n);
          }}
        />
        <span className="pr-3 text-sm text-muted">{spec.unit}</span>
      </div>
      {invalid && (
        <p id={`${id}-err`} className="text-2xs text-danger">
          {min.toLocaleString("ko-KR")}~{max.toLocaleString("ko-KR")} 사이 숫자를 넣으세요.
        </p>
      )}
    </div>
  );
}

const man = (won: number) => `${fmt.int(won / 10_000)}만원`;

export function Step8Decision() {
  const t = useChartTheme();
  const { bundle } = useWorkbench();
  const kpi = kpiSummary(bundle.plan_tests);
  const [params, patch] = useParams();
  const v = Object.fromEntries([...BASE_FIELDS, ...EXTRA_FIELDS, ASSUMED].map((s) => [s.key, fieldValue(s, params)])) as Record<string, number>;
  const commit = (key: string) => (value: number | null) => patch({ [key]: value === null ? null : String(value) });

  const example = compareInterest({ purchase_price: 800_000_000, deposit: 600_000_000, equity: 400_000_000, purchase_rate: 4, rent_rate: 4, months: 24 });

  let error: string | null = null;
  let interest: ReturnType<typeof compareInterest> | null = null;
  let scenario: ReturnType<typeof compareScenarios> | null = null;
  try {
    const base = { purchase_price: v.pp * 10_000, deposit: v.dep * 10_000, equity: v.eq * 10_000, purchase_rate: v.pr, rent_rate: v.rr, months: 24 };
    interest = compareInterest(base);
    scenario = compareScenarios({
      ...base,
      buy_entry_cost: v.buyfee * 10_000,
      rent_entry_cost: v.rentfee * 10_000,
      buy_annual_holding_cost: v.holding * 10_000,
      rent_terminal_purchase_cost: v.futurefee * 10_000,
      opportunity_rate: v.opportunity,
      assumed_price_change_pct: v.assumed,
    });
  } catch (e) {
    error = e instanceof DecisionInputError ? e.message : String(e);
  }
  const curve = scenario ? sensitivityCurve(v.pp * 10_000, scenario.extra_buy_cost) : [];
  const allKeys = [...BASE_FIELDS, ...EXTRA_FIELDS, ASSUMED].map((s) => s.key);

  return (
    <>
      <StepHeader n={8} />
      <Takeaways
        items={[
          {
            figure: man(example.extra_cost),
            text: "기본 예시(매수가 8억, 보증금 6억, 자기자본 4억, 두 금리 4%)에서 24개월 동안 매수가 전세보다 더 내는 단순 이자입니다.",
            source: "비용 계산 모듈 검증",
          },
          {
            figure: `${fmt.d2(example.break_even_pct)}%`,
            text: (
              <>
                그 이자 차이를 매수가로 나눈 값(<Term id="breakEven" />). 24개월 가격이 이보다 더 올라야 이자 기준으로 매수 쪽이 메워집니다.
              </>
            ),
            source: "비용 계산 모듈",
          },
          {
            figure: "자동 판정 보류",
            text: "모델의 독립 최종 검증과 예측 구간 검증이 끝나지 않아 매수·전세 판정을 자동으로 내리지 않습니다.",
            source: "기존 워크벤치 안내",
          },
          ...(kpi
            ? [
                {
                  figure: "KPI 미충족",
                  text: (
                    <>
                      사후 검증에서 학습한 모델 {kpi.trainedCount}개 중 {kpi.nearAllBuy}개가 거의 모든 행에 ‘매수’를 내 <Term id="precision" /> {fmt.d3(kpi.primary?.precision)}가 <Term id="baseRate" />{" "}
                      {fmt.d3(kpi.baseRate)}과 같았습니다.
                    </>
                  ),
                  source: "기획안 KPI 사후 검증 · holdout",
                },
              ]
            : []),
        ]}
      />

      <Caveat className="mt-6" title="계산 범위">
        두 경우 모두 24개월 끝에 같은 집을 보유한다고 놓습니다. 대출은 만기 일시상환 단리, 원금과 보증금은 소멸 비용이 아닙니다. 법정 세율·대출 한도·현재가치 할인을 적용하지
        않으며 매수 권고가 아닙니다.
      </Caveat>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
        <Panel
          title="입력"
          description="값을 바꾸면 주소에 저장돼 같은 계산을 공유할 수 있습니다."
          actions={
            <Button variant="ghost" size="sm" onClick={() => patch(Object.fromEntries(allKeys.map((k) => [k, null])))}>
              기본값으로
            </Button>
          }
        >
          <div className="grid gap-4 sm:grid-cols-2">
            {BASE_FIELDS.map((s) => (
              <NumberField key={s.key} spec={s} value={v[s.key]} onCommit={commit(s.key)} />
            ))}
            <div className="flex flex-col gap-1">
              <span className="text-xs font-medium text-ink-2">비교 기간</span>
              <p className="flex h-11 items-center rounded-lg border border-line bg-surface-2 px-3 text-base text-ink-2">24개월 (전세 계약 기간)</p>
            </div>
          </div>
          <div className="mt-5 border-t border-line pt-5">
            <NumberField spec={ASSUMED} value={v.assumed} onCommit={commit("assumed")} />
          </div>
          <Disclosure title="거래·보유 비용과 기회수익률 입력" className="mt-5">
            <div className="grid gap-4 sm:grid-cols-2">
              {EXTRA_FIELDS.map((s) => (
                <NumberField key={s.key} spec={s} value={v[s.key]} onCommit={commit(s.key)} />
              ))}
            </div>
            <p className="mt-3 text-xs text-muted">
              비용의 기본값 0은 실제 세금·비용이 없다는 뜻이 아닙니다. 모두 사용자가 확인해 넣는 가정이며, 이자 외 비용은 할인 없이 명목 합산합니다.
            </p>
          </Disclosure>
        </Panel>

        <Panel title="결과">
          {error || !interest || !scenario ? (
            <p role="alert" className="rounded-xl border border-caution-line bg-caution-bg px-4 py-3 text-sm text-caution">
              입력값을 확인해 주세요: {error}
            </p>
          ) : (
            <div className="space-y-5" aria-live="polite">
              <div className="grid gap-3 sm:grid-cols-3">
                <Stat label="매수대출 이자" value={man(interest.purchase_interest)} note={`원금 ${man(interest.purchase_loan)}`} />
                <Stat label="전세대출 이자" value={man(interest.rent_interest)} note={`원금 ${man(interest.rent_loan)}`} />
                <Stat label="이자 차이" value={man(interest.extra_cost)} note={`매수가의 ${fmt.d2(interest.break_even_pct)}%`} />
              </div>
              <div className="rounded-2xl bg-surface-2 p-4">
                <p className="text-sm text-ink-2">
                  입력 가정의 비용 <Term id="breakEven">손익분기율</Term>
                </p>
                <p className="mt-1 text-3xl font-bold tracking-[-0.02em] text-ink tnum">{fmt.d2(scenario.break_even_pct)}%</p>
                <p className="mt-1 text-sm text-ink-2">
                  24개월 가격 변동률 가정 {fmt.d1(v.assumed)}%에서 지금 매수의 금액 차이는{" "}
                  <strong className="tnum text-ink">{man(scenario.buy_now_advantage)}</strong>입니다. 양수면 이 가정에서 지금 매수 쪽 명목 비용 차이가 작습니다. 참고 안전 여유를 더한 기준은{" "}
                  {fmt.d2(scenario.break_even_pct + v.safety)}%입니다.
                </p>
              </div>
              <DataTable
                caption="지금 매수 추가 비용 내역"
                rows={[
                  { 항목: "대출 이자 차이", 금액: scenario.interest_difference / 10_000 },
                  { 항목: "거래·보유 비용 차이", 금액: scenario.transaction_and_holding_difference / 10_000 },
                  { 항목: "남는 자기자본 수익 차이", 금액: scenario.unused_equity_return_difference / 10_000 },
                  { 항목: "합계", 금액: scenario.extra_buy_cost / 10_000 },
                ]}
                columns={[
                  { key: "항목", label: "항목" },
                  { key: "금액", label: "지금 매수 추가 비용(만원)", align: "right", render: (r) => fmt.int(r["금액"] as number) },
                ]}
                highlight={(r) => r["항목"] === "합계"}
              />
            </div>
          )}
        </Panel>
      </div>

      {scenario && (
        <Panel className="mt-6">
          <ChartBlock
            title="가격 변동 가정에 따른 지금 매수의 금액 차이"
            description="가로축은 24개월 가격 변동률 가정, 0선 위쪽이면 그 가정에서 지금 매수의 명목 비용 차이가 작습니다. 가격 예측이 아닙니다."
            howToRead={[
              "가로 = ‘2년 동안 집값이 이만큼 변한다면’이라는 가정, 세로 = 그때 지금 매수가 전세보다 아끼는 금액(억원)입니다.",
              "선이 0선 위에 있으면 그 가정에서는 지금 매수 쪽이 명목상 덜 들고, 아래면 전세 쪽이 덜 듭니다.",
              "선이 0선과 만나는 지점이 위 결과의 손익분기율입니다(그림의 가로 범위 안에 있을 때). 집값이 실제로 얼마나 오를지는 이 그림이 알려 주지 않습니다.",
            ]}
            table={
              <DataTable
                caption="민감도"
                rows={curve.map((r) => ({ "가격 변동률(%)": r.change, "금액 차이(만원)": r.advantage }))}
                columns={[
                  { key: "가격 변동률(%)", label: "가격 변동률 가정(%)", align: "right" },
                  { key: "금액 차이(만원)", label: "지금 매수 금액 차이(만원)", align: "right", render: (r) => fmt.int(r["금액 차이(만원)"] as number) },
                ]}
                maxHeight={300}
              />
            }
          >
            <TimeSeriesChart
              data={curve.map((r) => ({ ...r, x: String(r.change) }))}
              xKey="x"
              xFormatter={(s) => `${s}%`}
              series={[{ key: "advantage", label: "금액 차이(만원)", color: t.series[0] }]}
              refY={0}
              yUnit="억원"
              yTickFormatter={(n) => (n / 10_000).toLocaleString("ko-KR", { maximumFractionDigits: 1 })}
              height={260}
              ariaLabel="가격 변동률 가정별 지금 매수 금액 차이"
            />
          </ChartBlock>
        </Panel>
      )}

      <KpiPanel />
    </>
  );
}
