import { ColumnChart } from "@/components/charts";
import { Caveat, ChartBlock, DataTable, Panel, Takeaways } from "@/components/common";
import { Term } from "@/components/easy";
import { StepHeader } from "@/components/Shell";
import { Badge } from "@/components/ui/badge";
import { useWorkbench } from "@/lib/context";
import { historyExtensionSummary, panelQuality, youtubeSummary } from "@/lib/derived";
import { fmt, monthLabel } from "@/lib/format";

const ymd = (s: string) => (s.length === 8 ? `${s.slice(0, 4)}.${s.slice(4, 6)}` : s);

export function Step1Collection() {
  const { bundle, panel } = useWorkbench();
  const q = panelQuality(panel);
  const news = bundle.news;
  const yt = youtubeSummary(bundle.youtube_aux);
  const aux = bundle.youtube_aux;
  const channels = bundle.youtube_collection?.status === "ok" ? bundle.youtube_collection.channels : undefined;
  const hx = bundle.history_extension ? historyExtensionSummary(bundle.history_extension) : null;
  const exports = news.acquisition.exports.map((e) => ({ period: e.start, rows: e.rows }));

  const sourceRows = [
    {
      자료: "아파트 매매·전월세 실거래",
      제공: "국토교통부 공공데이터 API",
      기간: `${monthLabel(q.first)}–${monthLabel(q.last)}`,
      규모: `${fmt.int(q.saleQueries + q.rentQueries)}회 조회 → ${fmt.int(q.rows)} 구·월`,
      결합키: "구, 계약월",
      접근: "공공 공개 자료, 서비스별 활용신청",
    },
    {
      자료: "기준금리",
      제공: "한국은행 ECOS (722Y001)",
      기간: `${monthLabel(q.first)}–${monthLabel(q.last)}`,
      규모: `월별 1개 값 × ${q.months}개월`,
      결합키: "월",
      접근: "ECOS 인증키 REST",
    },
    {
      자료: "부동산 뉴스 제목",
      제공: "빅카인즈 회원 export",
      기간: `${ymd(news.acquisition.start)}–${ymd(news.acquisition.end)}`,
      규모: `${fmt.int(news.acquisition.verified_files)}개 파일, 원시 ${fmt.int(news.acquisition.raw_rows)}행 → ${fmt.int(news.articles)}건`,
      결합키: "월 (제목에 구 이름이 나오면 구·월)",
      접근: "본문 크롤링 없음, 제목·날짜·매체만",
    },
    {
      자료: "유튜브 상위 댓글",
      제공: "YouTube Data API (키 전용)",
      기간: aux?.corpus?.source_period ? `${monthLabel(aux.corpus.source_period.start)}–${monthLabel(aux.corpus.source_period.end)}` : "—",
      규모: yt ? `영상 ${fmt.int(yt.videos)}개${channels ? `·채널 ${channels}개` : ""}, 댓글 ${fmt.int(yt.uniqueComments)}건` : "보조 분석 미포함",
      결합키: "월 (한국 시간 게시 월)",
      접근: "작성자·채널 ID 미공개, 기한 내 삭제·갱신",
    },
  ];

  return (
    <>
      <StepHeader n={1} />
      <Takeaways
        items={[
          {
            figure: `${fmt.int(q.saleQueries + q.rentQueries)}회 조회`,
            text: `25개 구 × ${q.months}개월 매매·전월세 조회를 모두 완료해 ${fmt.int(q.rows)}개 구·월 행으로 집계했습니다.`,
            source: "구·월 패널 수집 기록",
          },
          {
            figure: `${fmt.int(news.articles)}건`,
            text: `빅카인즈 export ${news.acquisition.verified_files}개(원시 ${fmt.int(news.acquisition.raw_rows)}행)의 날짜 연속성·행 수·SHA-256을 검증하고 제공자 제외·중복 정리 뒤 남은 기사입니다.`,
            source: "뉴스 수집 검증 기록",
          },
          ...(yt
            ? [
                {
                  figure: `댓글 ${fmt.int(yt.uniqueComments)}건`,
                  text: `영상 ${fmt.int(yt.videos)}개 중 수집 가능 ${fmt.int(yt.collectedVideos)}개·이용 불가 ${fmt.int(yt.unavailableVideos)}개·실패 ${fmt.int(yt.failedVideos)}개에서 받은 상위 댓글입니다. 확률 표본이 아닙니다.`,
                  source: "유튜브 보조 분석 · 수집 현황",
                },
              ]
            : []),
          {
            figure: "원문 비공개",
            text: "공개 패키지와 이 웹에는 기사 제목·본문, 거래 원본 행, 댓글 원문·ID, API 키가 없습니다. 월 집계만 연결합니다.",
            source: "공개 패키지 구성 원칙",
          },
        ]}
      />

      <Panel title="자료 명세" description="네 자료 모두 ‘구 또는 서울 × 월’ 키로 결합합니다." className="mt-8">
        <DataTable
          caption="자료 명세"
          rows={sourceRows}
          columns={[
            { key: "자료", label: "자료", className: "font-medium whitespace-nowrap" },
            { key: "제공", label: "출처" },
            { key: "기간", label: "기간", className: "whitespace-nowrap tnum" },
            { key: "규모", label: "규모" },
            { key: "결합키", label: "결합 키" },
            { key: "접근", label: "이용 조건" },
          ]}
        />
      </Panel>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Panel>
          <ChartBlock
            title={`뉴스 export ${news.acquisition.export_files}개 파일의 행 수`}
            description={`검색식 “${news.acquisition.query}”. 제공자 기본 전체 필드 검색으로 받고 피처에는 제목만 썼습니다.`}
            footnote="막대 하나가 export 파일 하나(대개 3개월)입니다. 파일마다 기간 길이가 달라 행 수를 기사량 추세로 직접 비교하지 않습니다."
            howToRead={[
              "막대 하나 = 내려받은 뉴스 파일 하나, 높이 = 그 파일에 든 기사 행 수입니다.",
              "이 그림의 목적은 ‘빠진 기간 없이 이어졌나’ 확인입니다. 막대가 빈틈없이 이어지면 수집이 끊기지 않았다는 뜻입니다.",
              "파일마다 기간 길이가 달라, 막대 높이를 ‘기사가 늘었다·줄었다’로 읽지 않습니다.",
            ]}
            table={
              <DataTable
                caption="뉴스 export"
                rows={news.acquisition.exports.map((e) => ({ 시작: e.start, 끝: e.end, 행: e.rows }))}
                columns={[
                  { key: "시작", label: "시작" },
                  { key: "끝", label: "끝" },
                  { key: "행", label: "행 수", align: "right" },
                ]}
                maxHeight={300}
              />
            }
          >
            <ColumnChart data={exports} xKey="period" valueKey="rows" label="행 수" xFormatter={(s) => s.slice(0, 4)} ariaLabel="뉴스 export 파일별 행 수" height={220} gap={1} />
          </ChartBlock>
        </Panel>

        <Panel title="접근 방식과 윤리">
          <ul className="space-y-3 text-sm text-ink-2">
            <li className="flex gap-2">
              <Badge tone="accent">공식 경로</Badge>
              <span>네이버 뉴스·금융은 robots.txt가 수집을 금지해 쓰지 않고, 공공 API·빅카인즈 회원 export·YouTube 공식 API만 사용했습니다.</span>
            </li>
            <li className="flex gap-2">
              <Badge tone="accent">개인정보</Badge>
              <span>실거래가는 동·호수 없이 공개되고, 댓글은 작성자 이름·채널 ID를 공개 산출물에 남기지 않습니다.</span>
            </li>
            <li className="flex gap-2">
              <Badge tone="accent">재현성</Badge>
              <span>수집일·검색 조건·시드·파일 SHA-256을 manifest에 기록했습니다.</span>
            </li>
            {bundle.youtube_collection?.status === "ok" && bundle.youtube_collection.delete_or_refresh_by && (
              <li className="flex gap-2">
                <Badge tone="caution">보존 기한</Badge>
                <span>로컬 댓글 원본은 {bundle.youtube_collection.delete_or_refresh_by.slice(0, 10)}까지 삭제하거나 갱신해야 합니다.</span>
              </li>
            )}
          </ul>
        </Panel>
      </div>

      {hx && bundle.history_extension && (
        <Panel
          className="mt-6"
          title="2011~2013 이력 확장 (탐색적)"
          description="국토부 API 점검으로, 같은 국토부 자료를 실거래가 공개시스템 CSV로 받아 학습 이력을 늘렸습니다."
        >
          <div className="grid gap-4 md:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <p className="text-sm text-ink-2">
              매매·전월세 CSV {hx.csvFiles}개({fmt.int(hx.csvRows)}행)로 패널 시작을 {monthLabel(hx.panelStart)}까지 앞당겼습니다(전체 {fmt.int(hx.panelRows)}행). 전월세는
              {" "}{monthLabel(bundle.history_extension.data.rent_available_from)}부터 받을 수 있습니다. 같은 CSV 방식으로 {hx.crosscheck.period.split("~").map(monthLabel).join("–")}(2014년)을 다시 만들어 기존 API 패널과 비교했습니다.
            </p>
            <ul className="space-y-2 text-sm text-ink-2">
              <li className="flex gap-2">
                <Badge tone="accent">일치</Badge>
                <span>
                  {hx.crosscheck.districtMonths}개 구·월의 거래 수·㎡당 가격·전세 거래 수·전세가·전세가율·금리 {hx.crosscheck.exactColumns}개 열이 모두 정확히 같았습니다.
                </span>
              </li>
              <li className="flex gap-2">
                <Badge tone="caution">근사</Badge>
                <span>
                  건물 연식은 평균 절대 차이 {fmt.d3(hx.crosscheck.ageMean)}년, 최대 {fmt.d2(hx.crosscheck.ageMax)}년이었습니다.
                </span>
              </li>
              <li className="flex gap-2">
                <Badge tone="caution">한계</Badge>
                <span>2011~2013년 빅카인즈 기사가 없어 이 구간에는 뉴스 변수가 없습니다.</span>
              </li>
            </ul>
          </div>
        </Panel>
      )}

      <div className="mt-6 grid gap-3 md:grid-cols-2">
        <Caveat title="현재 snapshot의 한계">
          2026년에 받은 <Term id="snapshot">현재 자료</Term>입니다. 과거 당시의 신고·해제·정정 상태를 복원한 point-in-time 자료가 아니므로 ‘그때 알 수 있었던 정보’와 다를 수 있습니다.
        </Caveat>
        <Caveat title={<>유튜브 표본의 성격 · <Term id="y1">보조 분석</Term></>}>
          ‘부동산 전망’ 분기별 관련도 상위 검색에서 뉴스 방송사를 제외하고 고른 채널·영상입니다. 관련도 순 검색 결과는 편향된 snapshot이며, 삭제·비공개 댓글은 관측할 수
          없습니다. 전체 여론이 아닙니다.
        </Caveat>
      </div>
    </>
  );
}
