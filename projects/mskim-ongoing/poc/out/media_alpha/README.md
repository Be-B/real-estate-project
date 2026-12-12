# H3 · 유튜브 발언의 단독 및 뉴스 대비 추가 예측력

매체 외 예측변수를 사용하지 않고 뉴스 단독, 영상 자막 단독, 뉴스+영상 자막을 비교한다. 시차, 월별 관측 가능 여부, 6개 학습월 최소 기준, 정답, 학습·시험행과 로지스틱 설정은 같은 기간의 모든 모델에서 같다. 영상 전문가 자격이나 예측 실력을 인증하는 데이터셋은 아니다.

- text_features.parquet — 문서 ID·게시월·매체·제목, 사용 문자열 길이, 5개 변수, 첫 매칭 구절. 영상은 출처 자막 바이트의 SHA-256도 보존한다. 원 자막 전문은 로컬 영상 폴더에 있다. 전망 표현은 규칙 라벨이며 사람 정답은 없다.
- monthly_document.parquet / monthly_provider.parquet — 문서 동일 가중 및 제공자(채널·언론사) 동일 가중의 월별 매체 벡터.
- predictions.parquet — 공통 구·월의 실제 상승 여부, 상승 점수, 기본 0.50 판정, 당시 학습 상승 비율, 학습월 수, 학습 정답을 마지막으로 확인할 수 있는 달. 같은 달에 모든 구가 같은 미디어 입력을 사용한다.
- scores.csv — 두 기간 범위(scope=matured와 original_window), 두 집계 가중치별 균형정확도·실제 하락/상승 탐지율·AUC·Brier 등. prior는 학습 다수 방향, news는 뉴스만, video는 자막만, both는 뉴스+자막이다. video_title, video_summary, both_summary는 표현 방식 민감도다. _prior_cut은 같은 점수를 그 학습 표본의 상승 비율로 판정한 추가 비교다.
- contrasts.csv — 동일 행에서의 균형정확도 차이, 예측 방향이 바뀐 건수·월수, 각 시험월을 하나씩 제외해 다시 채점한 차이의 최솟값·최댓값. 신뢰구간이 아니다.

프로젝트 루트에서 실행한다. 외부 네트워크나 LLM 추론은 사용하지 않는다.

    OPENBLAS_NUM_THREADS=1 poc/.venv/bin/python -I poc/src/38_youtube_news_alpha.py --video-root ~/playground/youtube

matured는 2026년 9월까지 실현가격을 확보한 각 기간의 표본, original_window는 그중 과거 공통 시험 조건을 만족한 표본이다. 채널 균등 비교에서는 뉴스도 언론사 균등으로 바꾼다. 보관 자료는 채널과 시기 편중, 제목 편집·자막 인식 오류, 요약 작성시점 불확실성이 있어 당시 데이터의 완전한 복원으로 볼 수 없다.
