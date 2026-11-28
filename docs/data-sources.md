# 데이터 수집 경로 확인

확인일: 2026-11-27. 이 문서는 기획안의 데이터 후보를 **공식 제공처 기준**으로 정리한다. API 제공 여부·로컬 키 설정·실제 수집 성공을 구별한다. 사용자 키는 Git에서 제외한 `.env`에만 두며 값은 문서·로그에 기록하지 않는다.

## 실제 연결 확인 기록

- 일반 매매 `RTMSDataSvcAptTrade`: 강남구 2024-10 **305행** 수집 성공.
- 상세 매매 `RTMSDataSvcAptTradeDev`: 서비스 활용신청 반영 후 같은 조건 **305행** 수집 성공. 일반·상세는 별도 서비스이며 각각 승인되어야 한다.
- 전월세 `RTMSDataSvcAptRent`: 강남구 2024-10 **1,728행** 전체 페이지 수집 성공.
- ECOS 사용자 키: 2014-01~2026-10 **154개월** 수집 성공. 공개 샘플만 확인한 상태에서 실제 사용자 키 수집으로 진행했다.
- YouTube: 사용자가 지정한 기존 프로젝트 `.env`의 `YOUTUBE_API_KEY`로 공식 `i18nLanguages.list`의 HTTP 200 응답을 확인한 뒤, 2020-01~2026-10의 20개 채널·70개 영상에서 상위 댓글 3,763건을 비공개 수집했다. 실패 영상은 0개, 접근 불가는 1개다. 공개 데이터 조회에는 Google 사용자 로그인이나 OAuth가 필요하지 않다. 파생 분석은 수행하지 않았다.
- 서울 25개 구 장기 수집은 재시도 후 **7,700개 snapshot 완료·잔여 오류 0**이다. 매매 953,307행·전월세 2,673,247행 원본 응답을 보존하고 3,850행 패널을 만들었다. 전체 성공·누락은 `data/raw/seoul-history-201401-202610/summary.json`, 공유용 집계 목록은 `docs/data-inventory.json`에서 확인한다.
- 2011~2013 이력(2026-11-28): 국토부 API가 점검 중(모든 엔드포인트 `returnReasonCode 04`, 잘못된 키는 403)이어서 [실거래가 공개시스템 조건별 자료제공](https://rt.molit.go.kr/pt/xls/xls.do?mobileAt=)의 CSV(로그인 불필요, 계약일자 최대 1년 단위)를 서울 아파트 매매 2006~2014·전월세 2011~2014로 받았다. 2010년 이전 전월세는 "데이터 없음"이다. 파일은 `data/raw/molit-excel/`(git 제외), API 형식 변환은 `scripts/import_molit_csv.py`, 2011-01~2026-10 결합 이력은 `data/raw/seoul-history-201101-202610/`(2014년 이후는 API snapshot 하드링크)이다. 2014년 CSV 패널은 API 패널과 가격·거래 수·전세가율·금리가 300개 구·월 전부 같았다. ECOS는 2011-01~2026-10 190개월을 새로 조회했다.
- Anthropic API(2026-11-28, 사용자 승인): 기사 제목 논조 라벨링에 `.env`의 `ANTHROPIC_API_KEY`(git 제외)로 Message Batches를 사용했다. 제목 원문은 요청과 비공개 `data/processed/llm-tone-v1/`에만 있고 공개 산출물에는 집계만 둔다.
- BigKinds: 회원 로그인 상태의 공식 검색·다운로드 흐름으로 2014-01~2026-10의 154개월을 수집했다. 54개 파일·원시 433,532행의 기간 연속성, UI 건수·파일 행 수·SHA-256을 검증했고 정규화 뒤 415,685건을 집계했다.

## 결론

핵심 패널은 API로 수집할 수 있다. 국토교통부의 아파트 매매·전월세 실거래가는 공공데이터포털 REST API가 있고, 한국은행 기준금리는 ECOS Open API가 있다. 두 경로 모두 인증키가 필요하다. 뉴스는 빅카인즈의 회원 다운로드로 먼저 확보하는 것이 공식 안내에서 확실히 확인된 경로다. 유튜브 공개 댓글 원문도 현재 API 키로 조회할 수 있다. 다만 원문 보존·공개와 별개로, 댓글 감성 같은 파생 지표는 추가 정책 절차가 필요하다.

| 데이터 | 현재 권장 수집 경로 | API/인증 상태 | 이번 단계의 판정 |
| --- | --- | --- | --- |
| 아파트 매매 | 국토교통부 일반·상세 매매 | 공공데이터포털 서비스별 활용신청 후 `serviceKey` | 구현·실제 응답 확인 |
| 아파트 전월세 | 국토교통부 `RTMSDataSvcAptRent` | 공공데이터포털 활용신청 후 `serviceKey` | 구현·실제 응답 확인 |
| 기준금리 | 한국은행 ECOS `StatisticSearch` | ECOS Open API 인증키 신청 | 구현·실제 수집 확인 |
| 기준금리 대조 | 한국은행 기준금리 변동표 | 키 없음, 웹 표 | API 장애/결측 대조용 |
| 뉴스 | 빅카인즈 검색 결과 다운로드 | 회원 로그인 필요, 공식 공개 REST endpoint는 이번 확인에서 찾지 못함 | 공식 UI export 2014-01~2026-10 수집·검증 완료 |
| 유튜브 영상·댓글 | YouTube Data API v3 | API 키로 공개 데이터 조회; 파생 지표 승인은 별도 | 2차 표본 20채널·294영상·상위 댓글 10,003건 비공개 수집; 월 감성 집계만 공개 |
| 정책 보도자료 | 기관별 공공데이터포털 API 또는 수동 목록 | 기관별로 분리 확인 필요 | 정책 목록 파일 먼저 |

## 1. 국토교통부 아파트 매매

일반 서비스: [국토교통부 아파트 매매 실거래가 자료](https://www.data.go.kr/data/15126469/openapi.do).

```text
GET https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade
```

단일 `fetch-molit --kind sale`의 기본은 일반 서비스다. `--sale-service detailed`를 지정하면 아래 상세 서비스로 바뀐다. 장기 수집 명령은 승인된 상세 서비스를 기본 사용하며, 기본 가격·면적·건축연도 집계는 두 경로 모두 가능하다. 같은 구·월의 일반/상세 파일을 함께 넣으면 이중 집계를 막기 위해 거부한다.

공식 서비스: [국토교통부_아파트 매매 실거래가 상세 자료](https://www.data.go.kr/data/15126468/openapi.do). 공공데이터포털은 REST/XML, 무료, 실시간 갱신으로 표시하며 법정동 코드 앞 5자리와 계약년월로 조회한다고 명시한다.

```text
GET https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev
```

| 요청값 | 예 | 필수 | 의미 |
| --- | --- | --- | --- |
| `LAWD_CD` | `11110` | 예 | 법정동코드 10자리 중 앞 5자리. 종로구 예시 |
| `DEAL_YMD` | `201801` | 예 | 계약년월 `YYYYMM` |
| `serviceKey` | 환경변수 값 | 예 | 공공데이터포털에서 발급받은 URL-encoded 인증키 |
| `pageNo` | `1` | 예 | 페이지 번호 |
| `numOfRows` | `1000` 등 | 예 | 한 페이지 결과 수 |

시작 절차는 공공데이터포털 로그인 → 해당 서비스의 **활용신청** → 발급 인증키를 로컬 `.env` 또는 배포 비밀 설정에만 넣는 순서다. Git, 브라우저, 공개 결과물에는 넣지 않는다. 공식 목록에는 이용허락범위 제한 없음으로 표시되지만, 공개 웹에는 원본 거래 행보다 검토한 구·월 집계를 우선 사용한다.

실무 주의:

- 구 단위 패널을 만들 때 `LAWD_CD`는 법정동 코드의 앞 5자리이므로, 서울 25개 구의 코드 목록을 별도 설정으로 고정하고 출처·갱신일을 남긴다.
- 응답은 XML이다. 빈 결과, API 오류 코드, 페이지네이션을 구분해 저장한다.
- 기획안처럼 “당시 알 수 있었던 정보”를 평가하려면 현재 API snapshot만으로 정정·해제·신고 지연의 과거 상태를 완전히 복원할 수 있는지 별도로 확인해야 한다.

## 2. 국토교통부 아파트 전월세

공식 서비스: [국토교통부_아파트 전월세 실거래가 자료](https://www.data.go.kr/data/15126474/openapi.do). 이 서비스는 확정일자 자료와 신고 자료를 포함한다고 설명하며, 법정동 코드 앞 5자리와 계약년월로 아파트 전월세 상세 자료를 조회한다. 동·호 정보는 제공하지 않는다고 명시한다.

```text
GET https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent
```

호출과 인증은 매매와 동일하게 `LAWD_CD`, `DEAL_YMD`, `serviceKey`, `pageNo`, `numOfRows`를 사용한다. 구현 전 실제 응답 필드에서 `전월세구분`, 보증금, 월세, 면적, 계약일, 건축연도, 해제·갱신·종전 보증금 관련 필드의 존재와 단위를 사용자 키로 확인한다. 전세가율은 **순수 전세만** 사용하고, 월세/반전세를 0원 전세로 취급하지 않는다.

## 3. 한국은행 기준금리

공식 API 포털: [한국은행 ECOS Open API](https://ecos.bok.or.kr/api/). ECOS는 Open API 인증키 신청을 제공한다. 월별 기준금리의 공식 통계 조합은 다음과 같이 확인했다.

```text
GET https://ecos.bok.or.kr/api/StatisticSearch/{AUTH_KEY}/json/kr/1/1000/722Y001/M/201401/202610/0101000
```

| 경로 위치 | 값 | 뜻 |
| --- | --- | --- |
| `{AUTH_KEY}` | 발급받은 ECOS 인증키 | 비밀값 |
| 언어 | `kr` | 한국어 응답 |
| 시작/끝 행 | `1/1000` | 반환 행 범위 |
| 통계표 | `722Y001` | 한국은행 기준금리 및 여수신금리 |
| 주기 | `M` | 월 |
| 기간 | `201401/202610` | 이번 패널의 `YYYYMM` 범위 |
| 항목 | `0101000` | 한국은행 기준금리 |

응답 행에는 `TIME`, `DATA_VALUE`, `UNIT_NAME`가 들어가며, 이 조합의 단위는 `연%`로 확인했다. 먼저 공개 샘플 인증값 `sample`로 3행의 응답 형식을 확인했고, 이후 사용자 발급 키로 154개월을 실제 수집했다. `sample`은 최대 10행 제한의 공개 샘플이며 이를 반복 호출해 전체 수집을 우회하지 않는다. 구현된 수집 명령은 사용자 발급 키를 요구한다.

키 없는 대조 경로는 [한국은행 기준금리 추이](https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761)다. 변경일과 금리를 공개 표로 제공하므로 ECOS 월별 값의 변경일·값 검산에만 쓴다. 이 웹 표를 자동 수집의 안정적 대체 API로 가정하지 않는다. ECOS `M` 결과는 월평균과 혼동하지 않고 공식 월별 통계로 보존한다. HTML 차트용 스크립트에는 날짜 형식 이상·중복 값이 관측되어 현재 자동 대체 수집기로 구현하지 않았다.

## 4. 뉴스: 빅카인즈

공개 검색 페이지는 `https://www.bigkinds.or.kr/v2/news/index.do`이며 검색어 입력 → 검색 → 결과 화면의 `엑셀 다운로드` 순서로 사용한다. 회원 로그인 상태의 일반 Chrome에서 실제 export를 받았고, 브라우저 쿠키·프로필·비밀번호를 복사하지 않았다.

[현재 공식 회원 정책](https://www.bigkinds.or.kr/v2/intro/policy.do)은 비회원의 데이터 다운로드를 허용하지 않고 회원 다운로드를 허용한다. 따라서 공식 UI 수집의 선행 조건은 **회원 로그인 세션**이다. 수집기는 공식 검색과 다운로드 버튼을 그대로 사용하고, 다운로드 응답은 같은 브라우저 안에서 허용 열만 투영해 전달한다. 기사 원문 재배포 허용 여부는 로그인이나 다운로드 성공과 별개다.

[빅카인즈 사용자 매뉴얼](https://www.bigkinds.or.kr/manual/%EB%B9%85%EC%B9%B4%EC%9D%B8%EC%A6%88_%EC%82%AC%EC%9A%A9%EC%9E%90%EB%A7%A4%EB%89%B4%EC%96%BC.pdf)은 회원에게 데이터 다운로드를 허용하고, 검색 뉴스의 메타데이터와 개체명 분석 결과를 엑셀로 제공한다고 설명한다. 검색 결과는 한 번에 최대 20,000건까지 내려받을 수 있다고 명시한다. 비회원은 다운로드할 수 없다.

따라서 첫 수집은 다음처럼 한다.

1. 검색식 `서울 AND (아파트 OR 주택) AND (집값 OR 가격 OR 매매 OR 전세)`와 기간을 고정한다.
2. 조회 결과가 20,000건 이상이면 월 또는 더 짧은 기간으로 자동 분할해 상한에 걸린 파일을 받지 않는다. 각 기간의 검색조건·UI 건수·다운로드 시각·원본/투영 파일 SHA-256을 sidecar에 기록한다. 서로 겹치지 않는 기간을 로그인한 탭 최대 3개에서 수집하며, 진행 중인 다운로드 응답도 확인 후 이어받는다.
3. ID·게시일·매체·제목·분석 제외 표시의 5개 열만 비공개 원본 영역에 저장한다. 기사 본문·키워드·개체명·작성자 정보는 전달하지 않으며, 공개 패키지는 월 집계와 토픽 결과만 포함한다.

매뉴얼은 FAQ에 API 이용 질문이 존재함을 보여 주지만, 이번 확인에서 일반 사용자가 바로 쓸 수 있는 공식 공개 REST endpoint, 인증 방식, 쿼터를 확인하지 못했다. 따라서 별도 크롤러나 비공개 API 클라이언트로 확대하지 않는다. 현재 구현은 사용자가 요청한 공식 UI export를 안정적으로 파일로 받는 전송 보조이며, API 이용이 꼭 필요하면 빅카인즈 공식 문의로 사용 조건·데이터 범위·재배포 가능 여부를 먼저 확인한다.

## 5. 유튜브 영상·댓글

공식 API: [YouTube Data API `commentThreads.list`](https://developers.google.com/youtube/data/reference/rest/v3/commentThreads/list).

```text
GET https://www.googleapis.com/youtube/v3/commentThreads
```

| 요청값 | 값 | 비고 |
| --- | --- | --- |
| `part` | `snippet` 또는 `snippet,replies` | 필수 |
| `videoId` | 동영상 ID | 필터 하나를 지정. 공개 동영상 댓글 조회에 사용 |
| `maxResults` | `1`~`100` | 페이지당 결과 수 |
| `pageToken` | 이전 응답의 토큰 | 다음 페이지 |
| `order` | `time` | 시간순 권장 |
| `textFormat` | `plainText` | 분석용 텍스트 형식 |
| API key | Google Cloud 프로젝트의 키 | 코드·Git·클라이언트에 노출 금지 |

상위 댓글의 게시 시각은 API `snippet`에서 확인할 수 있으나, 댓글 thread 응답에는 모든 답글이 포함된다는 보장이 없다. 공식 문서는 완전한 답글을 위해 `comments.list`와 `parentId`를 추가 호출해야 한다고 설명한다. [2026-11-12 기준 공식 쿼터 표](https://developers.google.com/youtube/data/determine_quota_cost)는 `search.list`를 다른 쿼터와 분리된 하루 100회·호출당 1회로, 그 밖의 API 메서드를 합계 하루 10,000 units로 설명한다. `commentThreads.list`는 호출당 1 unit이고 각 페이지 요청에도 비용이 발생한다. 과거의 “검색 호출당 100 units” 설명을 현행값으로 사용하지 않는다.

중요한 제한:

- Google Cloud 프로젝트의 현재 API 키로 공개 영상과 공개 댓글을 조회할 수 있다. 이 흐름에는 Google 사용자 로그인이나 OAuth가 필요하지 않다. [YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies)의 자격 증명·개인정보 처리·약관 표기 조건은 별도로 지킨다.
- API로 얻은 비인가 데이터는 필요한 기간만, 최대 30일 저장 후 삭제 또는 갱신해야 한다고 정책에 적혀 있다. 따라서 수년치 댓글 원문을 장기 보관해 공개·재현하는 설계는 정책 검토 없이는 진행하지 않는다.
- [YouTube Derived Metrics Policy](https://developers.google.com/youtube/terms/derived-metrics-policy)는 Viewer Sentiment Analysis 같은 댓글 NLP 파생 지표를 승인 대상 Analytics & Reporting 사용 사례로 다룬다. 승인된 경우에도 독자 생성 지표임을 YouTube API 데이터와 명확히 구분하고, 통계·파생 지표는 최대 36개월만 보관한다. 현재 추가 약관·감사 승인 여부는 확인되지 않았으므로 원문 수집과 파생 분석을 분리한다.
- 댓글 작성자의 이름·채널 ID·프로필 정보는 수집하지 않는다. 영상 게시 채널의 ID·이름과 영상 제목·게시 시각은 코호트 출처를 위해 비공개 저장한다. 공개 앱에는 원문 댓글과 댓글별 식별자를 넣지 않고, 정책상 허용되는 집계 피처만 검토 후 포함한다.
- 웹 스크래핑은 YouTube 정책에서 금지한다. API 키 없이 수집으로 우회하지 않는다.

현재 코퍼스는 다음 명령으로 만들었다. 같은 설정으로 다시 실행하면 검증한 로컬 캐시를 재사용해 이어간다.

```bash
uv run housing collect-youtube --start 2020-01 --end 2026-10 --max-channels 20 --videos-per-query 5 --comment-pages 2 --output data/raw/youtube-study
uv run housing purge-youtube --output data/raw/youtube-study
uv run housing purge-youtube --output data/raw/youtube-study --apply  # 확인한 만료 파일을 실제 삭제할 때만
```

검색어는 `서울 아파트 집값`, `부동산 전망`이다. 각 검색어와 분기에서 현재 관련도 상위 5개씩 총 280개 후보를 만들고, 시간·검색어 순으로 처음 나타난 20개 고유 채널을 고정한 뒤 채널 필터와 중복 제거를 거쳐 70개 영상을 선택했다. 첫 수집 실행은 검색 56회, 댓글 84회 요청으로 댓글 3,763건을 저장했으며 실패 0건·접근 불가 영상 1개로 작업 자체는 완료됐다. 다만 영상별 상위 댓글을 최대 2페이지만 수집했으므로 `all_comments_complete=false`이고, 전체 채널·영상·댓글이나 여론을 대표하지 않는다.

원문 갱신·삭제 기한은 `2026-12-27T10:42:51.717118+00:00`로 manifest에 기록했다. `purge-youtube`는 기본 dry run이고 `--apply`에서만 실제 삭제한다. 만료 파일 관리 동작은 구현했지만 자동 실행 스케줄은 설치하지 않았으므로 기한 전에 사람이 재수집 또는 삭제 명령을 실행해야 한다. 원문과 키는 Git·공개 앱에 포함하지 않는다.

신청 폼의 Section 5에서 `Education & Research`와 `Analytics & Reporting`을 선택하려면 숫자형 Google Cloud 프로젝트 번호, 법적 이름·연락처·주소, HTTPS 앱·개인정보 처리방침 URL, 스크린샷 또는 스크린캐스트가 필요하다. Console은 로그인 화면까지만 확인되어 프로젝트 번호를 임의로 채우지 않았다. 사실관계 초안과 제출 조건은 [YouTube 파생 지표 승인 신청 준비](youtube-access-request.md)에 정리했으며, 소유자 최종 검토와 동의 전에는 제출하지 않는다.

## 6. 정책 보도자료

기획안의 정책 변수는 먼저 팀이 사람이 검토한 `policy_events.csv`로 관리한다. 최소 열은 `event_id`, `published_at`, `issuer`, `title`, `source_url`, `category`, `included`, `reason`이다. 기관별 공공데이터포털 API의 서비스명·파라미터·라이선스는 아직 확인하지 않았으므로, 자동 수집 전에 해당 제공기관의 공식 API 페이지를 개별 검증한다. 보도자료 본문을 자동으로 재배포하지 않는다.

## 공통 보안·재현성 규칙

- 키 이름은 `DATA_GO_KR_SERVICE_KEY`, `ECOS_API_KEY`, `YOUTUBE_API_KEY`로 통일한다. CLI와 상태 화면은 프로젝트의 Git 제외 `.env`를 읽으며 export된 환경변수가 우선한다. `.env.example`에는 빈 이름만 두며 실제 키는 Git에 넣지 않는다. 현재 로컬 `.env` 권한은 600이다.
- 원본 응답과 다운로드 파일은 `data/raw/`에만 저장하고 Git에 넣지 않는다. 집계 전 원본의 출처 URL, 수집 시각, 요청 파라미터에서 키를 뺀 값, 응답 행 수, SHA-256을 `manifest`에 기록한다.
- API 오류, 빈 결과, 파싱 실패, 네트워크 실패를 같은 “0건”으로 저장하지 않는다.
- 공개 앱은 사전 계산된 구·월 집계와 검토된 모델 결과만 읽는다. API 키를 가진 수집·학습은 로컬 또는 비공개 배치에서 실행한다.

## 이번 구현에서 검증한 범위

- 매매·전월세·ECOS 수집 코드와 `uv run housing fetch-molit` / `fetch-ecos` 명령을 구현했다.
- 고정 XML/JSON 응답으로 전체 페이지 수집, 빈 응답과 오류 구별, 키 인코딩, 응답 검증과 오류 메시지의 키 비노출을 테스트했다.
- 사용자 키로 일반·상세 매매·전월세·ECOS의 실제 수집을 확인했다. 장기 수집은 구·월 snapshot을 캐시하고 실패만 재시도한다. API 키 값과 원본 요청 URL은 로그에 남기지 않는다.
- 원본 정규화·25개 구×154개월 집계, 고정 설정 holdout, 성숙 라벨만 쓰는 반복 검증 3개 fold를 구현했다. EDA, 설명용 OLS/VIF/잔차, RF·XGBoost permutation 중요도, K-means 안정성/PCA와 세그먼트 오차도 `research.json`에 저장한다.
- BigKinds export 정규화와 154개월 월 집계, Kiwi 토큰화 기반 TF-IDF/LDA, B1/B2와 탐색 RQ1을 실행했다. 제목 방향 표현이 확인된 기사는 26,706건(6.42%)이고 구별 방향 점수의 서울 대체율은 96.36%라 검증된 감성·여론 측정으로 해석하지 않는다.
- 유튜브 댓글 코퍼스 수집은 작성자 필드를 요청에서 제외한다. 1차 표본은 20개 채널·70개 영상, 상위 댓글 3,763건이다. 보조 분석용 2차 표본(`data/raw/youtube-study-v2`, `training_coverage`·뉴스 방송사 제외·2022-05 cutoff)은 20개 채널·영상 294개에서 상위 댓글 10,003건이며 실패 0, 이용 불가 17이다. 영상별 2페이지만 가져와 전체 댓글 완료 상태는 아니다. 사용자가 추가 약관 확인을 알린 뒤 사전 설정에 따라 고정 다국어 감성 모델로 월 집계 지수를 만들었고, 결과는 [연구 결과](research-results.md)의 YouTube 절에 있다. 댓글별 점수(`data/processed/youtube-sentiment-v1/comment_scores.csv`)와 라벨링 표본(원문 포함)은 비공개 로컬 파일이며 `purge-youtube` 대상이 아니므로, 원문 기한 `2026-12-27` 전에 재수집·재계산하거나 직접 삭제한다.

## 연결·범위 체크리스트

- [x] 공공데이터포털에서 일반·상세 매매·전월세 서비스 활용신청과 실제 호출 완료
- [x] ECOS Open API 인증키 발급·154개월 수집 완료
- [x] 서울 25개 구 법정동 앞 5자리 코드 목록 고정 및 행정표준코드 공식 검색 경로 기록
- [x] 1개 구·1개월씩 매매·전월세 API를 실제 키로 호출하고 XML 필드·단위·페이지네이션 확인, 전체 이력 수집 완료
- [x] ECOS 2014-01~2026-10 월별 결과를 실제 키로 수집
- [x] 빅카인즈 2014-01~2026-10 기간 수집과 기간 연속성 검증 완료; 검색식·저장 열은 고정, 원문은 재배포하지 않음
- [x] 유튜브 키 활성화와 공개 댓글 조회, 30일 원문 갱신·삭제 조건 확인
- [x] 제한된 YouTube 연구 코퍼스 수집 완료; 전체 모집단 대표성이나 전체 댓글 수집은 주장하지 않음
- [x] 만료 대상 dry run과 `--apply` 삭제 명령 구현
- [ ] 30일 이내 재수집·삭제 담당과 실행 절차 확인(자동화하면 스케줄 동작 검증)
- [ ] 파생 지표 amendment·감사 승인 확인; 승인 전에는 감성 지표를 생성·공개하지 않음

## 공식 근거

- [국토교통부 아파트 매매 API](https://www.data.go.kr/data/15126468/openapi.do): 서비스 endpoint, 필수 요청값, 제공 조건.
- [국토교통부 아파트 전월세 API](https://www.data.go.kr/data/15126474/openapi.do): 전월세 endpoint와 코드·계약월 조건.
- [한국은행 ECOS Open API](https://ecos.bok.or.kr/api/): 인증키 신청 포털.
- [한국은행 기준금리 추이](https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761): 변경일 기준의 공식 대조 표.
- [빅카인즈 사용자 매뉴얼](https://www.bigkinds.or.kr/manual/%EB%B9%85%EC%B9%B4%EC%9D%B8%EC%A6%88_%EC%82%AC%EC%9A%A9%EC%9E%90%EB%A7%A4%EB%89%B4%EC%96%BC.pdf): 회원 다운로드와 검색 결과 export 범위.
- [YouTube 댓글 thread API](https://developers.google.com/youtube/data/reference/rest/v3/commentThreads/list), [쿼터 계산](https://developers.google.com/youtube/data/determine_quota_cost), [개발자 정책](https://developers.google.com/youtube/terms/developer-policies), [파생 지표 정책](https://developers.google.com/youtube/terms/derived-metrics-policy), [감사·쿼터 신청 폼](https://support.google.com/youtube/contact/yt_api_form): 호출 조건, 현행 쿼터, 보관·공개·파생 분석 승인과 제출 정보.
