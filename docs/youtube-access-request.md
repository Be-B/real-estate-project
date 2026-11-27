# YouTube 파생 지표 승인 신청 준비

작성일: 2026-11-27  
상태: **소유자 검토 전 초안·미제출**

## 먼저 구분할 것

- 공개 영상의 메타데이터와 공개 댓글 원문을 YouTube Data API로 조회하는 데에는 현재 `YOUTUBE_API_KEY`로 충분하다. Google 사용자 로그인이나 OAuth는 필요하지 않다.
- 현재 키로 2020-01~2026-10의 20개 채널·70개 영상에서 상위 댓글 3,763건을 비공개 수집했다. 실패 영상은 0개, 접근 불가는 1개이며 파생 지표는 만들지 않았다.
- 댓글 감성처럼 YouTube API 데이터에서 새 지표를 만드는 작업은 [Derived Metrics Policy](https://developers.google.com/youtube/terms/derived-metrics-policy)의 별도 amendment·감사 절차 대상이다. 현재 승인 여부는 확인되지 않았다.
- 신청서는 [YouTube API Services - Audit and Quota Extension Form](https://support.google.com/youtube/contact/yt_api_form)에서 준비한다. 법적 진술과 약관 동의가 포함되므로 프로젝트 소유자가 내용을 확인하기 전에는 제출하지 않는다.

## 신청 목적 초안

아래 문안은 사실관계 검토용이며 승인 완료를 주장하지 않는다.

> Seoul Housing Decision Workbench is a non-commercial educational research application. It uses the YouTube Data API to discover public videos about Seoul housing and retrieve public top-level comments for a bounded research corpus. The comment collector does not request or retain comment-author names, comment-author channel IDs, profile images, or other commenter identity fields. Public video publisher channel IDs and names, video titles, and publication timestamps are retained privately for cohort provenance. Raw YouTube API data is kept in private storage, refreshed or deleted within 30 days, and is not displayed in the public application. If the required amendment is accepted, the project may compute aggregate viewer-sentiment research measures. Those measures will be clearly labeled as independently created metrics, not YouTube API data, and will not be used to infer protected or sensitive personal attributes.

현재 코퍼스는 두 검색어를 분기별로 조회해 얻은 후보에서 시간·검색어 순으로 20개 고유 채널을 고정하고, 영상별 상위 댓글을 최대 2페이지만 수집한 제한 표본이다. 전체 채널·영상·댓글이나 서울 주택 여론을 대표한다고 설명하지 않는다. 기존 주택 예측 모델에는 이 데이터를 사용하지 않았다.

Section 5의 사용 사례는 실제 계획에 맞게 다음 두 항목을 함께 선택한다.

- **Education & Research**: 대학원 데이터과학 수업의 비상업 연구 프로젝트
- **Analytics & Reporting**: 댓글로부터 집계 파생 지표를 만들려는 경우

OAuth 문항은 공개 데이터의 API-key 수집만 설명한다면 `No` 또는 `Not applicable`이 맞지만, 제출 시점의 최종 구현과 폼의 선택지를 소유자가 다시 확인해야 한다.

## 소유자가 채워야 하는 정보

Google Cloud Console은 현재 로그인 화면까지만 확인되어 숫자형 프로젝트 번호를 읽지 못했다. 다음 값은 추정하거나 임의로 채우지 않는다.

| 항목 | 현재 상태 | 제출 전 증거 |
| --- | --- | --- |
| Google Cloud **Project Number** | 미확인 | Console의 프로젝트 설정에 표시되는 숫자형 번호 |
| 신청자 법적 이름 | 미입력 | 계정 소유자의 실명 |
| 연락 이메일 | 미입력 | YouTube/Google 연락을 받을 주소 |
| 법인·기관 법적 이름 | 미확인 | 개인 프로젝트이면 폼 지시에 따라 `self` 등 실제 지위 기재 |
| 법적 주소 | 미입력 | 실제 우편 주소 |
| 조직 웹사이트 | 미정 | 공개 접근 가능한 HTTPS URL |
| API 클라이언트의 주 접근 URL | 미정 | HTTPS 앱 URL. 내부 도구이면 접근 제한과 시연 자료를 함께 설명 |
| 개인정보 처리방침 URL | 미정 | 공개 HTTPS 문서 |
| 공개 여부·수익 모델·대상 사용자 | 초안만 있음 | 비상업 교육·연구라는 실제 운영 설명 |
| 스크린샷·시연 영상 | 미제작 | 앱 흐름과 YouTube 데이터 사용을 보여 주는 자료 |

개인정보 처리방침에는 YouTube API Services 사용, 접근·저장·공유하는 데이터, Google 개인정보처리방침 링크, 30일 갱신·삭제 흐름을 실제 구현과 일치하게 적어야 한다. 내부용이거나 공개 데모가 없으면 신청서가 요구하는 스크린캐스트와 보조 설명을 제공한다.

## 데이터 수명과 표시 원칙

| 데이터 종류 | 현재 계획 | 공개 범위 |
| --- | --- | --- |
| 영상 제목·게시 시각·게시 채널 ID/이름·댓글 ID/게시·수정 시각·원문 | 비공개 저장, 30일 안에 갱신 또는 삭제 | 원문 공개 안 함 |
| 댓글 작성자 이름·채널 ID·프로필 정보 | 요청·저장하지 않음 | 해당 없음 |
| 댓글 감성 등 연구용 파생 지표 | amendment 적용 여부 확인 뒤 생성, 최대 36개월 보관 | 집계값만 검토 후 공개 |

승인된 파생 지표를 표시할 때도 **프로젝트가 독자적으로 계산한 값이며 YouTube API 데이터 자체가 아님**을 명확히 표시한다. Viewer Sentiment는 승인 가능 사례의 예시이지 현재 프로젝트에 이미 허가되었다는 뜻이 아니다.

현재 원문 코퍼스의 갱신·삭제 기한은 `2026-12-27T10:42:51.717118+00:00`이다. 만료 대상 확인과 실제 삭제 명령은 구현했지만 자동 스케줄은 설치하지 않았다. 따라서 제출 전에는 30일 이내 재수집 또는 삭제가 운영 절차로 실제 실행되는지 추가로 증명해야 한다.

## 쿼터 계획

[현재 공식 쿼터 표](https://developers.google.com/youtube/data/determine_quota_cost)는 2026-11-12 기준 다음 기본값을 설명한다.

- `search.list`: 다른 단위 쿼터와 분리된 하루 100회, 호출당 1회
- `videos.insert`: 별도 하루 100회
- 그 밖의 API 메서드: 합계 하루 10,000 units
- `commentThreads.list`: 호출당 1 unit이며 다음 페이지 요청도 각각 비용 발생

과거 문서나 예제의 “`search.list`가 호출당 100 units” 설명을 현행 정책으로 사용하지 않는다. 첫 코퍼스 수집 실행은 검색 56회와 댓글 84회 요청을 사용했다. 전체 캐시를 재사용한 검증 실행에서는 두 요청 수가 모두 0이었다. 추가 쿼터를 신청하려면 대상 검색어·영상 수·댓글 페이지 수로 일일 호출량을 먼저 계산하고, 기본 쿼터로 부족한 근거만 기재한다.

## 제출 전 체크리스트

- [ ] 숫자형 Google Cloud 프로젝트 번호와 키가 같은 프로젝트인지 확인
- [ ] HTTPS 앱·조직 사이트·개인정보 처리방침 URL 준비
- [ ] 데이터 흐름도, 앱 스크린샷, 필요 시 스크린캐스트 준비
- [ ] 원문 30일 갱신·삭제 담당과 실행 절차를 정하고 준수 증거 확인(자동화하면 스케줄 동작 확인)
- [ ] 파생 지표의 독립 생성 표시와 36개월 보존 상한 확인
- [ ] 요청 endpoint와 예상 일일 호출량 계산
- [ ] 법적 이름·주소·연락처를 프로젝트 소유자가 직접 검토
- [ ] 진술의 정확성, 정책 준수, 데이터 처리, 지원팀 녹화 동의를 소유자가 최종 확인

신청서 제출은 외부 서비스에 대한 법적 진술과 동의를 발생시킨다. 위 정보와 증거가 갖춰지고 소유자가 최종 문안을 승인하기 전에는 제출하지 않는다.
