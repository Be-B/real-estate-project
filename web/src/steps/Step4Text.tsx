import { useMemo } from "react";
import { TimeSeriesChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, KeyValueList, Legend, Panel, Stat, Takeaways } from "@/components/common";
import { ReadingGuide, Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { useChartTheme } from "@/lib/chartTheme";
import { useWorkbench } from "@/lib/context";
import { classifierVsLexicon, seoulNewsSeries, toneMeasures, youtubeSummary } from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";
import { DongMatchingMeasurePanel, LocationMatchingMeasurePanel, SopmiMeasurePanel, YoutubeLlmMeasurePanel } from "@/sections/PlanExtras";

/** Exploratory topic names from docs/research-results.md, in topic order. */
const TOPIC_NAMES = ["가격·전세·대출", "분양·공급·임대", "대책·시장·투자"];

export function Step4Text() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const news = bundle.news;
  const topics = bundle.research.news_topics;
  const aux = bundle.youtube_aux;
  const yt = youtubeSummary(aux);
  const seoul = useMemo(() => seoulNewsSeries(panel), [panel]);
  const topicSeries = topics.topics.map((tp, i) => ({
    key: `topic_${tp.topic}_share_pct`,
    label: `토픽 ${tp.topic} · ${TOPIC_NAMES[i] ?? tp.terms.slice(0, 3).join("·")}`,
    color: t.series[i],
    kind: "stackedArea" as const,
  }));
  const topicData = topics.monthly_topic_shares.map((row) => {
    const out: Record<string, unknown> = { month: row.month };
    for (const tp of topics.topics) {
      const v = row[`topic_${tp.topic}_share`];
      out[`topic_${tp.topic}_share_pct`] = typeof v === "number" ? v * 100 : null;
    }
    return out;
  });
  const ytRows = aux?.monthly_index ?? [];

  return (
    <>
      <StepHeader n={4} />
      <Takeaways
        items={[
          {
            figure: `${fmt.int(news.scored_articles)}건 (${fmt.share2(news.scored_article_share)})`,
            text: bundle.news_classifier
              ? `소형 사전이 방향 점수를 준 기사입니다. 탐색적으로 적용한 한국어 분류 모델은 ${fmt.int(bundle.news_classifier.articles.normalized_after_dedupe)}건 전부를 점수화했고${bundle.llm_tone ? `, LLM은 ${fmt.int(bundle.llm_tone.articles.labeled)}건에 낙관·중립·비관 라벨을 붙였습니다` : ""}.`
              : "소형 사전으로 가격 방향 표현이 확인된 기사입니다. 나머지 기사는 방향 점수 없이 기사 수에만 들어갑니다.",
            source: "뉴스 수집 검증 기록",
          },
          {
            figure: `토픽 ${topics.n_topics}개`,
            text: `학습 가능 기사 ${fmt.int(topics.eligible_training_articles)}건 중 월 층화 표본 ${fmt.int(topics.training_articles)}건으로 ${fmt.int(topics.vocabulary_size)}개 단어 vocabulary의 LDA를 적합했습니다.`,
            source: "연구 진단 · 토픽 모델",
          },
          ...(yt
            ? [
                {
                  figure: `${yt.monthsAvailable} / ${yt.monthsTotal}개월`,
                  text: `댓글 지수가 최소 ${aux?.coverage?.min_comments ?? 5}건 기준을 충족한 달입니다. 평균 ${fmt.d3(yt.mean)}, 범위 ${fmt.d3(yt.min)} ~ ${fmt.d3(yt.max)}.`,
                  source: "유튜브 보조 분석 · 월 지수",
                },
                {
                  figure: yt.labeled ? "사람 라벨 완료" : "사람 라벨 0건",
                  text: `검증용 ${fmt.int(yt.sampleRows)}건 표본을 비공개로 준비했지만 라벨링을 하지 않았습니다. 정확도를 주장하지 않습니다.`,
                  source: "유튜브 보조 분석 · 검증 상태",
                },
              ]
            : []),
        ]}
      />

      <Caveat className="mt-6" title="두 텍스트 지표 모두 ‘감정’이나 ‘여론’을 잰 것이 아닙니다">
        둘 다 사람 정답과 비교하지 않은 <Term id="proxy" />입니다. 뉴스 지수는 {news.notice} 댓글 지수는 다음 공지를 그대로 따릅니다: {aux?.notice ?? "보조 분석이 패키지에 없습니다."}
      </Caveat>

      <h2 className="mt-10 text-xl font-semibold tracking-[-0.015em] text-ink">뉴스 제목</h2>
      <div className="mt-4 grid gap-6 lg:grid-cols-2">
        <Panel>
          <ChartBlock
            title="서울 월별 기사 수"
            description={`제목·날짜·매체만 쓴 정규화 기사 ${fmt.int(news.articles)}건의 월별 합계.`}
            footnote="구 기사 수는 제목에 구 이름이 나온 기사만 세며, 서울 기사 수로 대체하지 않습니다."
            howToRead={["막대 하나 = 한 달, 높이 = 그 달 서울 부동산 기사 수입니다. 막대가 솟은 달은 부동산 뉴스가 많이 쏟아진 달입니다."]}
          >
            <TimeSeriesChart data={seoul} series={[{ key: "seoul_count", label: "기사 수(건)", kind: "bar", color: t.series[0] }]} height={220} yUnit="건" ariaLabel="서울 월별 부동산 기사 수" />
          </ChartBlock>
        </Panel>
        <Panel>
          <ChartBlock
            title="서울 월 가격 방향 지수 (미검증)"
            description={
              <>
                <Term id="lexicon" />으로 방향 점수가 붙은 제목의 평균(−1~1). 구별 기사가 부족한 구·월에 <Term id="seoulFallback">대신 쓰인 값</Term>입니다.
              </>
            }
            howToRead={[
              "선이 0보다 위면 그 달 제목에 ‘상승’ 쪽 표현이 ‘하락’ 쪽보다 많았고, 아래면 반대입니다.",
              "+1에 가까울수록 상승 표현 일색, −1에 가까울수록 하락 표현 일색입니다. 사람들의 기분을 잰 값은 아닙니다.",
            ]}
            footnote="0보다 크면 ‘상승’ 표현이 많았다는 뜻일 뿐, 낙관·비관 정서를 측정한 값이 아닙니다."
          >
            <TimeSeriesChart data={seoul} series={[{ key: "seoul_tone", label: "방향 지수", color: t.series[0] }]} height={220} refY={0} yDomain={[-1, 1]} yTicks={[-1, -0.5, 0, 0.5, 1]} ariaLabel="서울 월별 가격 방향 지수" />
          </ChartBlock>
        </Panel>
      </div>

      <ClassifierPanel />

      <LlmPanel />

      <DongMatchingMeasurePanel />

      <LocationMatchingMeasurePanel />

      <SopmiMeasurePanel />

      <Panel className="mt-6">
        <ChartBlock
          title={
            <>
              세 토픽의 월별 비중 · <Term id="lda">토픽 모델</Term>
            </>
          }
          howToRead={[
            "색 띠 하나 = 토픽(주제) 하나. 띠가 두꺼운 달일수록 그 주제 기사의 비중이 컸습니다. 세 띠를 합치면 늘 100%입니다.",
            "토픽 이름은 대표 단어를 보고 사람이 붙인 요약이라, 띠의 이름보다 ‘비중이 언제 바뀌었나’를 보세요.",
          ]}
          description={`2014-01~${topics.training_end_actual} 제목으로만 적합한 LDA를 전체 ${fmt.int(topics.total_articles_transformed)}건에 적용했습니다. 토픽 이름은 대표 단어를 보고 붙인 탐색적 요약입니다.`}
          legend={<Legend items={topicSeries.map((s) => ({ label: s.label, color: s.color, kind: "box" }))} />}
          footnote={topics.notice}
          table={
            <DataTable
              caption="토픽 대표 단어"
              rows={topics.topics.map((tp, i) => ({ 토픽: `토픽 ${tp.topic}`, 이름: TOPIC_NAMES[i] ?? "", 단어: tp.terms.join(", ") }))}
              columns={[
                { key: "토픽", label: "토픽" },
                { key: "이름", label: "탐색적 이름" },
                { key: "단어", label: "대표 단어 10개" },
              ]}
            />
          }
          tableLabel="토픽 대표 단어 보기"
        >
          <TimeSeriesChart data={topicData} series={topicSeries} height={260} yDomain={[0, 100]} yTicks={[0, 25, 50, 75, 100]} yUnit="%" ariaLabel="월별 토픽 비중" />
        </ChartBlock>
        <ul className="mt-4 grid gap-3 sm:grid-cols-3">
          {topics.topics.map((tp, i) => (
            <li key={tp.topic} className="rounded-xl border border-line bg-surface-2 p-3 text-sm">
              <p className="flex items-center gap-2 font-semibold text-ink">
                <span className="inline-block size-2.5 rounded-[3px]" style={{ background: t.series[i] }} aria-hidden />
                토픽 {tp.topic} · {TOPIC_NAMES[i]}
              </p>
              <p className="mt-1 text-ink-2">{tp.terms.slice(0, 6).join(" · ")}</p>
            </li>
          ))}
        </ul>
      </Panel>

      <h2 className="mt-10 flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink">
        유튜브 댓글 <Badge tone="caution">보조 분석 · 미검증 대리 지표</Badge>
        <span className="text-sm font-normal text-ink-2">
          · 모델 변수군 <Term id="y1" />
        </span>
      </h2>
      {yt && aux ? (
        <>
          <div role="note" className="mt-4 rounded-2xl border-2 border-caution-line bg-caution-bg p-5 text-caution">
            <p className="text-lg font-semibold leading-snug">{aux.notice}</p>
            <p className="mt-2 text-sm">
              측정 이름 <code className="font-semibold">{aux.measurement}</code> · 주택가격 낙관 검증 여부: {aux.validated_housing_optimism ? "예" : "아니오"} · 사람 라벨:{" "}
              {yt.labeled ? "완료" : `미실행 (${fmt.int(yt.sampleRows)}건 표본 준비)`}
            </p>
          </div>
          <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            <Panel>
              <ChartBlock
                title="월별 댓글 지수 P(긍정) − P(부정)"
                description={`댓글 ${aux.coverage?.min_comments ?? 5}건 미만인 달은 0이 아니라 빈칸입니다${yt.missingMonths.length ? ` (${yt.missingMonths.map((m) => `${monthLabel(m.month)} ${m.comments ?? "?"}건`).join(", ")})` : ""}.`}
                table={
                  <DataTable
                    caption="월별 댓글 지수"
                    rows={ytRows.map((r) => ({ 월: r.month, 지수: r.yt_tone, "사용 댓글": r.yt_comment_count ?? null, 사용가능: r.yt_available === 1 }))}
                    columns={[
                      { key: "월", label: "월" },
                      { key: "지수", label: "댓글 지수", align: "right" },
                      { key: "사용 댓글", label: "사용 댓글 수", align: "right" },
                      { key: "사용가능", label: "기준 충족" },
                    ]}
                    maxHeight={320}
                  />
                }
              >
                <ReadingGuide
                  className="mb-3"
                  items={[
                    "선이 0보다 위면 그 달 댓글이 ‘긍정’으로 분류될 확률이 ‘부정’보다 높았다는 뜻입니다.",
                    "선이 끊긴 곳은 댓글이 기준보다 적어 값을 만들지 않은 달입니다. 0이 아닙니다. 아래 막대는 그 달 쓴 댓글 수입니다.",
                  ]}
                />
                <TimeSeriesChart data={ytRows} series={[{ key: "yt_tone", label: "댓글 지수", color: t.series[1] }]} height={230} refY={0} ariaLabel="월별 유튜브 댓글 지수, 결측 달은 끊김" />
                <p className="mb-1 mt-4 text-xs font-medium text-ink-2">사용 댓글 수 · 건</p>
                <TimeSeriesChart data={ytRows} series={[{ key: "yt_comment_count", label: "사용 댓글 수(건)", kind: "bar", color: t.neutral }]} height={130} ariaLabel="월별 사용 댓글 수" />
              </ChartBlock>
            </Panel>
            <Panel title="측정 설정">
              <KeyValueList
                items={[
                  ["모델", <span className="break-all">{aux.model?.id}</span>],
                  ["고정 리비전", <code>{aux.model?.revision?.slice(0, 7)}</code>],
                  ["한국어 학습 여부", aux.model?.korean_in_training_languages ? "있음" : "없음 (교차 언어 적용)"],
                  ["월 규칙", "한국 시간 게시 월, 이후 달에 수정된 댓글 제외"],
                  ["사용 댓글", `${fmt.int(aux.coverage?.usable_comments)} / ${fmt.int(aux.coverage?.scored_comments)}건`],
                  ["기간 밖 제외", `${fmt.int(aux.coverage?.outside_requested_months)}건`],
                  ["수정 후 제외", `${fmt.int(aux.coverage?.excluded_edited_after_month)}건`],
                  ["사전 설정", "docs/youtube-aux-protocol.md (결과 계산 전 고정)"],
                ]}
              />
            </Panel>
          </div>
        </>
      ) : (
        <Caveat className="mt-4" tone="info">
          공개 패키지에 youtube_aux.json이 없어 댓글 지수를 표시하지 않습니다.
        </Caveat>
      )}

      <YoutubeLlmMeasurePanel />
    </>
  );
}

/* ---------------- exploratory Korean news classifier ---------------- */

const LABEL_ORDER = [
  { key: "positive", label: "긍정(호재)" },
  { key: "neutral", label: "중립" },
  { key: "negative", label: "부정(악재)" },
] as const;

function ClassifierPanel() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const nc = bundle.news_classifier;
  const compare = useMemo(() => classifierVsLexicon(bundle, panel), [bundle, panel]);
  if (!nc) return null;
  const counts = nc.articles.model_label_counts;
  const total = counts.positive + counts.neutral + counts.negative;
  const colors = { positive: t.series[0], neutral: t.neutral, negative: t.series[1] };
  return (
    <section className="mt-10" aria-labelledby="nc-title">
      <h2 id="nc-title" className="flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink">
        측정 개선: <Term id="classifier" /> <Badge tone="caution">탐색적 · 미검증</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        사전 설정(docs/improvement-protocol.md)에 따라 제목 사전 대신 공개 한국어 금융뉴스 감성 모델로 모든 제목을 점수화했습니다. 제목은 로컬에서만 처리했습니다.
      </p>
      <div role="note" className="mt-4 rounded-2xl border-2 border-caution-line bg-caution-bg p-5 text-caution">
        <p className="text-lg font-semibold leading-snug">{nc.notice}</p>
        <p className="mt-2 text-sm">
          측정 이름 <code className="font-semibold">{nc.measurement}</code> · 주택가격 방향 검증 여부: {nc.validated_direction_measure ? "예" : "아니오"} · 사람 라벨:{" "}
          {nc.human_validation.labeled ? "완료" : `미실행 (${fmt.int(nc.human_validation.sample_rows)}건 표본, 블라인드 시트 2부 준비)`}
        </p>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <Stat label="점수화한 제목" value={`${fmt.int(nc.articles.normalized_after_dedupe)}건`} note={`전체의 100% · 사전 방식은 ${fmt.share2(bundle.news.scored_article_share)}`} />
        <Stat label="사전 지수와의 상관" value="0.53" note={`구·월 3,850행 기준 · 연구 결과 문서 · 서울 월 지수끼리는 r = ${fmt.d2(compare.seoulMonthlyR)}`} />
        <Stat label="서울 대체 구·월 비율" value={fmt.share2(nc.seoul_fallback_share)} note="사전 방식과 같음 (아래 한계 참고)" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="서울 월 지수: 분류 모델 vs 기존 사전"
            description="두 지수 모두 −1~1 범위의 제목 평균입니다. 같은 축에 그렸습니다."
            howToRead={[
              "실선 = 분류 모델 지수, 점선 = 기존 사전 지수입니다. 둘이 함께 오르내리면 두 방법이 비슷한 흐름을 잡았다는 뜻입니다.",
              "두 선의 높이가 달라도 괜찮습니다. 측정 방식이 달라 기준점이 다르고, 여기서는 ‘같이 움직이나’를 봅니다.",
            ]}
            legend={
              <Legend
                items={[
                  { label: "분류 모델 지수", color: t.series[0] },
                  { label: "기존 사전 지수", color: t.neutral, kind: "dash" },
                ]}
              />
            }
            table={
              <DataTable
                caption="서울 월 지수 비교"
                rows={compare.rows.map((r) => ({ 월: r.month, 분류: r.classifier, 사전: r.lexicon }))}
                columns={[
                  { key: "월", label: "월" },
                  { key: "분류", label: "분류 모델", align: "right" },
                  { key: "사전", label: "기존 사전", align: "right" },
                ]}
                maxHeight={320}
              />
            }
          >
            <TimeSeriesChart
              data={compare.rows}
              series={[
                { key: "lexicon", label: "기존 사전", color: t.neutral, dash: true },
                { key: "classifier", label: "분류 모델", color: t.series[0] },
              ]}
              height={240}
              refY={0}
              yDomain={[-1, 1]}
              yTicks={[-1, -0.5, 0, 0.5, 1]}
              ariaLabel="서울 월별 분류 모델 지수와 기존 사전 지수"
            />
          </ChartBlock>
        </Panel>
        <Panel title="모델이 붙인 라벨" description={`${fmt.int(total)}개 제목. 라벨은 기업 뉴스의 호재·악재·중립이지 주택가격 방향이 아닙니다.`}>
          <div className="flex h-8 w-full gap-[2px] overflow-hidden rounded-md" aria-hidden>
            {LABEL_ORDER.map((l) => (
              <span key={l.key} className="block h-full" style={{ width: `${(100 * counts[l.key]) / total}%`, background: colors[l.key] }} />
            ))}
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {LABEL_ORDER.map((l) => (
              <li key={l.key} className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-ink-2">
                  <span className="inline-block size-2.5 rounded-[3px]" style={{ background: colors[l.key] }} aria-hidden />
                  {l.label}
                </span>
                <span className="tnum text-ink">
                  <strong>{fmt.int(counts[l.key])}</strong> <span className="text-muted">({fmt.share1(counts[l.key] / total)})</span>
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-line pt-4">
          <KeyValueList
            items={[
              ["모델", <span className="break-all">{nc.model.id}</span>],
              ["고정 리비전", <code>{nc.model.revision.slice(0, 7)}</code>],
              ["가중치 공개", "2025-12 (시험 시작 2022-01 이후)"],
            ]}
          />
          </div>
        </Panel>
      </div>

      <div className="mt-6 grid gap-3 md:grid-cols-2">
        <Caveat title="구별 측정은 나아지지 않았습니다">
          제목에 구 이름이 나오는 기사는 7,952건(1.9%)뿐이라, 기사 10건 기준의 서울 대체 비율은 {fmt.share2(nc.seoul_fallback_share)}로 그대로입니다. 개선된 것은 제목 점수화
          범위뿐입니다.
        </Caveat>
        <Caveat title="라이선스와 시점">
          업로더가 모델 카드에 Apache-2.0으로 표기했지만 별도 LICENSE 파일이 없고, 학습 자료의 라이선스가 섞여 있습니다(번역 Financial PhraseBank, CC-BY-SA-4.0 등). 가중치가
          시험 기간 이후에 공개돼 시험 기간 자료로 학습됐을 수 있습니다.
        </Caveat>
      </div>
    </section>
  );
}

/* ---------------- exploratory LLM tone labels ---------------- */

const LLM_LABELS = ["낙관", "중립", "비관"] as const;

function LlmPanel() {
  const { bundle, panel } = useWorkbench();
  const t = useChartTheme();
  const llm = bundle.llm_tone;
  const m = useMemo(() => toneMeasures(bundle, panel), [bundle, panel]);
  if (!llm) return null;
  const counts = llm.articles.model_label_counts;
  const total = LLM_LABELS.reduce((a, k) => a + counts[k], 0);
  const colors = { 낙관: t.series[0], 중립: t.neutral, 비관: t.series[1] };
  const ag = llm.llm_agreement;
  const cm = ag.confusion;
  const opposite = (cm["낙관"]?.["비관"] ?? 0) + (cm["비관"]?.["낙관"] ?? 0);
  return (
    <section className="mt-10" aria-labelledby="llm-title">
      <h2 id="llm-title" className="flex flex-wrap items-center gap-2 text-xl font-semibold tracking-[-0.015em] text-ink">
        측정 개선: <Term id="llm" /> 논조 라벨 <Badge tone="caution">탐색적 · 사람 검증 전</Badge>
      </h2>
      <p className="mt-1 max-w-[70ch] text-sm text-ink-2">
        기획안이 계획했던 방식입니다. {llm.model.id}가 뉴스 제목만 보고 주택가격 방향을 낙관·중립·비관으로 분류했고, 이후 가격을 아는 것처럼 판단하지 말라고 지시했습니다. 월 지수는 낙관 − 비관 비율의 평균입니다.
      </p>
      <div role="note" className="mt-4 rounded-2xl border-2 border-caution-line bg-caution-bg p-5 text-caution">
        <p className="text-lg font-semibold leading-snug">{llm.notice}</p>
        <p className="mt-2 text-sm">
          측정 이름 <code className="font-semibold">{llm.measurement}</code> · 주택가격 방향 검증 여부: {llm.validated_direction_measure ? "예" : "아니오"} · 사람 라벨:{" "}
          {llm.human_validation.labeled ? "완료" : `미실행 (${fmt.int(llm.human_validation.sample_rows)}건 표본 준비)`}
        </p>
      </div>

      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <Stat label="라벨을 붙인 제목" value={`${fmt.int(llm.articles.labeled)}건`} note={`분석 구간 ${fmt.int(llm.articles.in_coverage_months)}건 중 · 라벨 없음 ${fmt.int(llm.articles.unlabeled)}건`} />
        <Stat label={<>LLM 간 일치도 (<Term id="kappa">κ</Term>)</>} value={fmt.d2(ag.cohen_kappa)} note={`일치율 ${fmt.share1(ag.agreement)} · ${ag.n_pairs}건 · LLM 간 일치도이며 사람 검증 아님`} />
        <Stat label="서울 대체 구·월 비율" value={fmt.share2(llm.seoul_fallback_share)} note="다른 두 지수와 같음 (구별 기사 부족)" />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title="서울 월 지수: 세 가지 뉴스 측정"
            description={`모두 −1~1 범위의 제목 평균입니다. LLM 지수는 사전과 r = ${fmt.d2(m.rVsLexicon)}, 분류 모델과 r = ${fmt.d2(m.rVsClassifier)}.`}
            howToRead={[
              "선 세 개 = 같은 뉴스 제목을 세 가지 방법으로 잰 결과입니다. 0보다 위면 그 달 제목이 집값 상승(낙관) 쪽이었다는 뜻입니다.",
              "r은 두 선이 함께 움직이는 정도(1이면 완전히 같이 움직임)입니다. 세 선이 비슷하게 움직이면 측정 방법이 달라도 큰 흐름은 같다는 뜻입니다.",
            ]}
            legend={
              <Legend
                items={[
                  { label: "LLM 지수", color: t.series[0] },
                  { label: "한국어 분류 모델", color: t.series[1] },
                  { label: "기존 사전", color: t.neutral, kind: "dash" },
                ]}
              />
            }
            table={
              <DataTable
                caption="서울 월 지수 비교"
                rows={m.rows.map((r) => ({ 월: r.month, LLM: r.llm, 분류: r.classifier, 사전: r.lexicon }))}
                columns={[
                  { key: "월", label: "월" },
                  { key: "LLM", label: "LLM", align: "right" },
                  { key: "분류", label: "분류 모델", align: "right" },
                  { key: "사전", label: "기존 사전", align: "right" },
                ]}
                maxHeight={320}
              />
            }
          >
            <TimeSeriesChart
              data={m.rows}
              series={[
                { key: "lexicon", label: "기존 사전", color: t.neutral, dash: true },
                { key: "classifier", label: "분류 모델", color: t.series[1] },
                { key: "llm", label: "LLM", color: t.series[0] },
              ]}
              height={240}
              refY={0}
              yDomain={[-1, 1]}
              yTicks={[-1, -0.5, 0, 0.5, 1]}
              ariaLabel="서울 월별 LLM 지수, 분류 모델 지수, 기존 사전 지수"
            />
          </ChartBlock>
        </Panel>
        <Panel title="LLM이 붙인 라벨" description={`${fmt.int(total)}개 제목. 주택가격 방향 기준의 낙관·중립·비관입니다.`}>
          <div className="flex h-8 w-full gap-[2px] overflow-hidden rounded-md" aria-hidden>
            {LLM_LABELS.map((k) => (
              <span key={k} className="block h-full" style={{ width: `${(100 * counts[k]) / total}%`, background: colors[k] }} />
            ))}
          </div>
          <ul className="mt-4 space-y-2 text-sm">
            {LLM_LABELS.map((k) => (
              <li key={k} className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-ink-2">
                  <span className="inline-block size-2.5 rounded-[3px]" style={{ background: colors[k] }} aria-hidden />
                  {k}
                </span>
                <span className="tnum text-ink">
                  <strong>{fmt.int(counts[k])}</strong> <span className="text-muted">({fmt.share1(counts[k] / total)})</span>
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-5 border-t border-line pt-4">
            <KeyValueList
              items={[
                ["모델", <span className="break-all">{llm.model.id}</span>],
                ["버전", llm.model.revision],
              ]}
            />
          </div>
        </Panel>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Panel
          title="LLM 간 일치도: Sonnet 5.5 vs Opus 5.5"
          description={`블라인드 ${ag.n_pairs}건 표본. 일치율 ${fmt.share1(ag.agreement)}, Cohen's κ ${fmt.d2(ag.cohen_kappa)} (사전 기준 ${fmt.d1(ag.threshold)} 이상). 낙관↔비관이 정반대로 갈린 것은 ${opposite}건입니다.`}
        >
          <ReadingGuide
            className="mb-3"
            title="이 표 읽는 법"
            items={["왼쪽 위에서 오른쪽 아래로 내려가는 대각선 칸이 두 LLM이 같은 라벨을 붙인 건수입니다.", "‘낙관’ 줄의 ‘비관’ 칸처럼 모서리 칸은 정반대로 갈린 경우입니다. 이 칸이 작을수록 크게 흔들리지 않은 것입니다."]}
          />
          <DataTable
            caption="Sonnet 라벨(행) 대 Opus 라벨(열) 건수"
            rows={LLM_LABELS.map((r) => ({ Sonnet: r, 낙관: cm[r]?.["낙관"] ?? 0, 중립: cm[r]?.["중립"] ?? 0, 비관: cm[r]?.["비관"] ?? 0 }))}
            columns={[
              { key: "Sonnet", label: "Sonnet ↓ / Opus →" },
              { key: "낙관", label: "낙관", align: "right" },
              { key: "중립", label: "중립", align: "right" },
              { key: "비관", label: "비관", align: "right" },
            ]}
          />
          <p className="mt-3 text-xs text-muted">같은 회사의 두 모델이 서로 일치한다는 뜻이지 라벨이 맞다는 증거가 아닙니다. 사람 라벨과의 비교가 필요합니다.</p>
        </Panel>
        <div className="space-y-3">
          <Caveat title={<><Term id="hindsight" /> 가능성</>}>
            LLM은 학습 시점 이후의 가격 흐름을 알고 있을 수 있습니다. 제목만 주고 사후 판단을 금지했지만 이를 확인할 수는 없어, 시험 기간 결과에 낙관 편향이 섞였을 수 있습니다.
          </Caveat>
          <Caveat title="구별 측정은 그대로입니다">
            서울 대체 구·월 비율은 {fmt.share2(llm.seoul_fallback_share)}로 다른 두 지수와 같습니다. 개선된 것은 방향 판단 방식뿐입니다.{bundle.dong_matching && " 구 찾기 개선은 아래 동 이름·위치 개체명 분석에서 따로 다룹니다."}
          </Caveat>
        </div>
      </div>
    </section>
  );
}
