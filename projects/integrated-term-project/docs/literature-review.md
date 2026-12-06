# 문헌·방법 검토: 뉴스·여론 감성과 서울 아파트 가격 예측

작성일 2026-11-29. 이 문서는 우리 연구(서울 25개 구, 2014~2026, BigKinds 제목 약 41.5만 건과 YouTube 댓글 감성이 6·12·24개월 아파트 가격 변동률 예측을 개선하는가)를 기존 문헌 위에 놓고, 어디가 강하고 어디가 약한지, 남은 몇 시간 안에 무엇을 더 해볼 만한지를 정리한다. 우리 결과는 [연구 결과](research-results.md), 설계는 [기획안](proposal.txt)을 따른다.

**확인 방식.** 아래 참고문헌은 모두 출판사·DOI·RePEc/EconPapers·NBER·arXiv·ACL Anthology·교보 스콜라·earticle 등의 서지 페이지나 검색 결과에서 제목·저자·게재지를 직접 확인했다. 본문 전체를 읽은 것은 아니며, 각 문헌의 "발견"은 초록·서지 요약에 근거한다. 확인하지 못한 서지 항목(저자명 등)은 "확인 못 함"으로 표시했고, 끝내 열지 못한 후보는 §6에 따로 모았다.

---

## 1. 한눈에 보기

- **해외 문헌은 대체로 "뉴스·검색 신호가 주택가격을 앞선다"고 보고한다.** 미국 34개 도시 지역 뉴스 논조가 약 2년 뒤 가격을 예측한다는 Soo(2018), 구글 검색량이 미국 주택 판매·가격을 앞선다는 Wu & Brynjolfsson(2015)·Beracha & Wintoki(2013), 영국 언론 논조가 실질 주택가격을 그랜저 인과한다는 Walker(2014)가 대표적이다.
- **그러나 대부분 표본 내 회귀·VAR·그랜저 인과이거나 도시 간 횡단면 차이를 쓴다.** 우리처럼 시간 순서 holdout에서 같은 모델에 뉴스 변수만 더해 오차를 비교한 결과는 드물다. 표본 밖 예측 문헌 전반에서는 "과거 평균을 이기기 어렵다"(Welch & Goyal, 2008)와 "단순 모델이 표본 밖에서 더 낫다"(Crawford & Fratantoni, 2003)가 반복된다.
- **한국 문헌은 방향이 엇갈린다.** 언론 논조가 심리·거래량·가격을 끌어올린다는 연구(서정석 외, 2021), 상승·하락 기사 수가 서울 가격에 영향을 준다는 VAR 연구(부동산법학, 2020)가 있는 반면, 소비심리가 뉴스를 이끈다는 패널 VAR 결과(주택연구, 2017)도 있다. "뉴스가 가격을 따라간다"는 해석은 우리 null 결과와 잘 맞는다.
- **텍스트 측정 문헌은 "측정 방법 선택이 결과를 바꾼다"고 경고한다.** 범용 사전보다 영역 특화 사전·모델이 낫고(Loughran & McDonald, 2011; Shapiro 외, 2022), LLM 라벨은 사람 검증 표본 없이 정답처럼 쓰면 추론이 틀어진다(Egami 외, 2023; Ludwig 외, 2025). 우리는 손 사전·공개 분류 모델·SO-PMI 자동 사전의 세 측정을 비교했지만 사람 라벨 검증은 아직 없다.
- **평가 방법론에서 우리의 가장 큰 공백은 공식 예측력 검정(Diebold–Mariano, Clark–West)이 없다는 점이다.** 저장된 예측만으로 바로 계산할 수 있으므로, 남은 시간에 가장 먼저 할 일이다(§4).

---

## 2. 주제별 문헌 요약

### 2.1 뉴스·언론 감성과 주택가격 (미국·영국·중국·한국)

**방법의 큰 갈래.** (1) 기사 문장을 사전으로 긍정·부정 분류해 월별 논조 지수를 만들고, (2) 그 지수를 가격 변동률에 회귀하거나 VAR·그랜저 인과로 선후를 본다. 도시·지역 단위 패널이 있으면 도시 간 차이로 식별한다.

- **Soo(2018)**: 미국 34개 도시의 지역 신문 주택 기사 논조를 정량화한 "주택 감성 지수"가 약 2년 뒤 가격 변동을 예측하고, 투기 수요가 많은 지역에서 더 강했다. 뉴스 감성과 주택가격 문헌의 표준 인용이다. 우리와 비슷하게 **지역 단위·장기 예측 기간**을 다루지만, 도시 간 횡단면 변이가 크고 표본이 2000년대 버블·붕괴를 포함한다.
- **Walker(2014)**: 영국 1993~2008년 3만여 건 기사의 논조가 실질 주택가격 변화를 그랜저 인과했다. 다만 2000년대 상승기에는 언론 논조가 가격 상승을 따라가지 않았다고 보고한다.
- **Ruscheinsky, Lang & Schäfers(2018)**: Bloomberg·FT·WSJ 등 제목 약 12.5만 건에 부동산 특화 사전을 적용하고 VAR로 미국 리츠 수익률과 비교했다. 언론 감성이 리츠를 선행하고, **영역 특화 사전이 범용 사전보다 낫다**. 주택이 아니라 상장 부동산이라는 차이가 있다.
- **Nowak & Smith(2017)**: 뉴스가 아니라 매물 설명(MLS 광고문) 텍스트를 LASSO로 헤도닉 모형에 넣어 표본 밖 가격 예측이 좋아졌다. "텍스트가 정보를 담는다"는 근거지만 시장 심리와는 다른 경로다.
- **Bork, Møller & Pedersen(2020)**: 뉴스가 아니라 미시간 소비자 설문의 주택 문항으로 부분최소제곱(PLS) 주택 감성 지수를 만들었고, 미국 주택가격 변동의 큰 부분을 설명하며 거시 예측변수를 능가했다. "심리"를 설문으로 재는 대안이다.
- **Case, Shiller & Thompson(2012)**: 4개 도시 구매자 설문에서 단기 기대는 과소반응, 10년 기대는 정점에서 비정상적으로 높았다. 예측 연구는 아니지만 "심리가 가격을 따라간다"는 해석의 근거로 자주 쓰인다.
- **중국 – Zheng, Sun & Kahn(2016)**: 35개 도시에서 인터넷 검색 자료로 만든 투자자 신뢰 지수가 이후 가격 상승률과 신규 주택 판매를 예측했다.
- **한국 – 서정석·오지훈·김정섭(2021)**: 텍스트마이닝 감성사전으로 월별 **언론보도논조지수**를 만들고 ARDL 오차수정으로 소비심리·거래량·가격지수와의 동적 관계를 분석했다. 긍정 보도는 심리·거래량·가격을 높였고, 하락 국면에서도 보도가 상대적으로 긍정적인 **낙관 편향**을 보였다. 전국 단위이며 표본 내 분석이다.
- **한국 – 「부동산 뉴스와 아파트 매매가격과 거래량 간의 관계에 대한 빅데이터 시계열 분석」(부동산법학, 2020)**: 서울, 2010~2019년. "상승"·"하락" 기사 수를 VAR에 넣어 상승 기사는 가격·거래량에 양(+), 하락 기사는 음(−)의 영향을 보였다. 기사 **수(주의·관심)**를 쓴 점이 우리 "기사 수" 변수와 가깝다.
- **한국 – 「주택시장 뉴스, 소비심리, 가격, 거래량의 관계」(주택연구, 2017)**: 서울·경기·부산·인천·대구 2008~2016년 패널 VAR. **소비심리가 뉴스 보도와 거래량을 이끄는** 방향이 더 강했고(분산분해에서 뉴스의 설명 비중 3~5%), 통상의 미디어 프레임 가설과 반대였다.
- **한국 – 조상연·홍은표(2019)**: 네이버 뉴스(2012·2018년)에 주제 지향 감성사전을 적용한 기술 분석. 예측 검정은 없다.
- **한국은행 뉴스심리지수 – Seo, Lee & Cho(2024)**: 트랜스포머 문장 분류기로 일별 뉴스심리지수(NSI)를 만들었고, 설문 기반 심리지수보다 선행했다. 주택 특화 지수는 아니지만 한국어 뉴스 감성의 공식적 측정 사례다.

**정리.** 해외 연구는 "선행한다"는 결과가 많고, 한국 연구는 표본 내 VAR에서 방향이 엇갈린다. **구 단위 표본 밖 예측에서 뉴스 논조의 증분 효과를 검정한 한국 연구는 찾지 못했다.** 우리 연구가 채우는 빈칸이 바로 이 부분이다.

### 2.2 검색량·소셜미디어·온라인 여론과 부동산

- **Wu & Brynjolfsson(2015)**: 구글 주택 관련 검색 지수가 미국 주택 판매와 가격을 앞선다. "현재와 가까운 미래"를 맞히는 데 강하며, 검색량 문헌의 출발점이다.
- **Beracha & Wintoki(2013)**: 부동산 검색이 비정상적으로 많았던 도시가 이후 더 큰 가격 변화를 보였다(도시 간 횡단면).
- **Hohenstatt, Käsbauer & Schäfers(2011)**: 구글 검색 자료("GECO")를 미국 주택시장 연구에 쓴 초기 사례.
- **Dietzel, Braun & Schäfers(2014)**: 미국 상업용 부동산 거래·가격지수 예측에 구글 검색량을 더하는 감성 기반 예측을 시험했다.
- **Bulczak(2021)**: 영국에서 구글 트렌드가 가격과 거래량의 유의한 예측변수였다.
- **Bailey, Cao, Kuchler & Stroebel(2018)**: 페이스북 친구 관계 자료로, 멀리 사는 친구가 큰 가격 상승을 겪은 사람일수록 더 많이·비싸게 산다는 기대 경로를 보였다. 예측보다 메커니즘 연구다.
- **Zamani & Schwartz(2017)**: 미국 카운티 단위 트위터 언어가 압류율과 가격 변화를 전통 변수만큼 예측했고, 함께 넣으면 개선됐다.
- **Zhu, Wu, Liu & Li(2023)**: 중국 소셜미디어 게시물에 딥러닝 NLP를 적용한 미래·과거 감성 지수가 개발사 주가와 주택가격을 예측한다고 보고한다.
- **Hannum, Arslanli & Kalay(2019)**: 이스탄불 구 단위 트위터 감성과 주택가격의 공간 분석. 횡단면 상관이 유의하지만 **음(−)**이었다. 구 단위 여론과 가격의 관계가 직관과 다를 수 있다는 사례로, 우리 분류 모델 지수의 역방향 연관과 비교할 만하다.

**정리.** 검색량은 "관심(attention)"을 재고 단기 예측에서 성과가 좋다는 보고가 많다. 소셜미디어는 표본·플랫폼 편향이 크고 결과가 엇갈린다. **우리 연구는 검색량을 쓰지 않았다**(§4의 3순위 후보).

### 2.3 텍스트 기반 경제 예측·나우캐스팅과 감성 측정 방법

**뉴스 지수와 예측.**
- **Tetlock(2007)**: WSJ 칼럼의 비관 어조가 주가와 상호작용하며, 그 패턴은 펀더멘털 정보보다 잡음 거래자 모형에 맞는다. 언론 감성 연구의 고전이다.
- **Baker, Bloom & Davis(2016)**: 신문 보도 빈도로 경제정책 불확실성(EPU) 지수를 만들고 사람 판독 1.2만 건으로 검증했다. **"빈도(주의)" 기반 지수**의 표준이다.
- **Thorsrud(2020)**, **Larsen & Thorsrud(2019)**: 노르웨이 경제 일간지에 LDA 토픽을 적용해 경기 동행 지수를 만들었고 GDP 나우캐스팅에서 경쟁력이 있었다. 뉴스 혁신은 지속적인 경기 변동으로 이어졌다.
- **Bybee, Kelly, Manela & Xiu(2024)**: WSJ 기사 약 80만 건의 토픽별 **주의 배분(attention)**이 경제활동을 추적하고 거시 변수·주가 예측을 개선했다. 우리처럼 논조(tone)가 아니라 **주제별 보도 비중**을 신호로 쓴다는 점이 다르다.
- **Shapiro, Sudhof & Wilson(2022)**: 여러 감성 모델을 사람 평가 뉴스와 비교한 결과, 경제 특화 사전이 범용 모델보다 낫고, 그 지수가 소비자심리 설문을 예측했다.
- **Ashwin, Kalamara & Saiz(2021, ECB WP)**: 신문 감성이 유로존 GDP 나우캐스트를 개선했고, 개선은 분기 전반부에 집중됐다. **어떤 감성 측정을 쓰느냐가 결과를 바꿨다.**
- **Kalamara 외(2020, 영란은행 WP)**: 신문 텍스트의 예측 이득은 **경제 스트레스 시기에 가장 컸다.** 우리는 2022년 금리 충격이라는 스트레스 시기에도 이득을 찾지 못했다는 점에서 대조된다.

**감성 측정: 사전 → 기계학습 → LLM.**
- **Loughran & McDonald(2011)**: 범용(하버드) 부정어 목록의 상당수가 금융 문서에서는 부정이 아니며, 금융 특화 목록만 수익률을 예측했다. 우리 "소형 손 사전"의 한계를 설명하는 근거다.
- **Turney(2002)**: "excellent"·"poor"와의 PMI로 단어 의미 방향을 계산하는 **SO-PMI**의 출처다. 우리 자동 사전(부록 G)의 원형이다. 우리 구현에서는 +1 평활이 드문 씨앗어와의 PMI를 부풀려 사전이 실패했다.
- **Araci(2019)**, **Huang, Wang & Yang(2023)**: 금융 텍스트로 추가 사전학습한 BERT(FinBERT)가 사전·전통 기계학습보다 감성 분류를 잘했다. **KR-FinBERT(Kim & Shin, snunlp 모델 카드)**는 한국어 금융 뉴스·리포트로 추가 학습한 모델이며 동료 심사 논문은 찾지 못했다(모델 카드만 인용 가능).
- **Gentzkow, Kelly & Taddy(2019)**: 텍스트를 데이터로 쓰는 통계 방법 전반의 개관. 차원 축소, 사전, 지도학습의 장단점을 정리한다.
- **Blei, Ng & Jordan(2003)**: LDA 원 논문.

**LLM 라벨의 타당성과 사후 지식(look-ahead) 편향.**
- **Gilardi, Alizadeh & Kubli(2023)**: 제로샷 ChatGPT가 크라우드 작업자보다 정확도와 코더 간 일치도가 높았다.
- **Reiss(2023)**: 같은 입력을 반복하거나 지시문을 조금 바꾸면 ChatGPT 라벨이 흔들려, 사람 라벨 검증이 필요하다고 경고한다.
- **Egami, Hinck, Stewart & Wei(2023)**: LLM 라벨을 정답처럼 회귀에 넣으면 신뢰구간 포함률이 크게 틀어지며, 소규모 사람 라벨 표본과 결합한 설계 기반 지도학습(DSL)으로 타당한 추론을 할 수 있다.
- **Ludwig, Mullainathan & Rambachan(2025)**: 예측 용도라면 학습 자료 누출이 없어야 하고, 측정 용도라면 소규모 검증 표본이 필요하다. 모델·지시문 선택만으로 추정치가 크게 바뀔 수 있다.
- **Lopez-Lira & Tang(2023)**: GPT의 제목 점수가 다음 날 주식 수익률을 예측했고, 작은 구형 모델은 그렇지 못했다.
- **Glasserman & Lin(2023)**: 제목에서 회사명을 지우면 표본 내 성과가 오히려 좋아져, 표본 내에서는 사후 지식 편향보다 "주의 분산 효과"가 컸다. 표본 밖에서는 사후 지식 편향이 큰 문제가 아니었다.
- **Sarkar & Vafa(2024)**: 사전학습 언어모델의 사후 지식 편향을 검정하는 방법을 제안하고 실적 발표·선거 예측 과제에서 그 증거를 찾았다. 예측 기간 이전 텍스트로만 학습한 모델을 권한다.

**정리.** 문헌의 공통 메시지는 (1) 영역 특화 측정이 범용보다 낫고, (2) 측정 선택이 결과를 바꾸며, (3) LLM 라벨은 사람 검증과 누출 점검이 필요하다는 것이다. 우리는 세 측정을 시도해 (2)에 대한 강건성을 보였다. (3)과 같은 문제는 우리 공개 분류 모델에도 남는다. 사람 검증을 하지 못했고, 가중치 공개(2025-12)가 시험 기간 이후라 누출 점검도 하지 못했다. 단, 우리 결론은 "이득 없음"이므로, 사후 지식이 섞였다면 이득을 **부풀리는** 방향이라 결론을 약화시키지 않는다.

### 2.4 주택가격 예측 방법

- **가격지수 구성 – Rosen(1974)** 헤도닉 가격, **Case & Shiller(1989)** 반복매매. Case & Shiller는 연간 가격 변화가 같은 방향으로 이어지는 **모멘텀**(약형 비효율)을 보였지만 개별 가격 변화는 잘 예측되지 않았다. 우리 국토부 실거래 집계(60~85㎡, 5건 이상)는 헤도닉·반복매매 보정이 없는 단순 평균이라 구성 변화의 잡음이 크다.
- **시계열 – Crawford & Fratantoni(2003)**: 국면 전환 모형이 표본 내 적합은 좋지만, **표본 밖 예측은 단순 ARIMA가 더 나았다.** 우리 트리 모델 B0의 2022년 이후 실패와 같은 교훈이다.
- **지역 간 차이 – Rapach & Strauss(2009)**: 미국 주별 주택가격 예측력은 내륙 주는 높고 해안 주는 낮았다. **Bork & Møller(2015)**: 동적 모형 평균(DMA)·선택(DMS)으로 예측변수와 계수가 시간에 따라 바뀌도록 했고, 변동성이 큰 주일수록 모형 교체가 잦았다. 2022년 같은 **국면 전환에는 고정 모형보다 시간 가변 모형**이 유리하다는 근거다.
- **기계학습 – Park & Bae(2015)**: 미국 페어팩스 카운티 주택을 가격대 분류 문제로 놓고 RIPPER 등을 비교했다. **Plakandaras 외(2015)**: EEMD와 서포트벡터회귀 결합이 랜덤워크·BVAR보다 나았다. 기계학습 연구는 대개 개별 주택 횡단면이거나 랜덤워크 기준선과 비교한다는 점에서 우리 설계(구 패널, 과거 평균 기준선, 시간 순서 holdout)보다 쉬운 비교인 경우가 많다.
- **공간·파급 효과 – Meen(1999)**: 영국 남동부에서 바깥으로 퍼지는 "물결 효과(ripple)". **Holly, Pesaran & Yamagata(2010)**: 미국 주 단위에서 소득–가격 공적분과 이웃 주의 공간 효과를 함께 추정했다.
- **한국의 파급 효과** – 윤재형(2022, GVAR): 금리 충격이 지역 매매가격을 낮추며 **강남구 반응이 가장 컸고**, 강남 충격이 주변으로 퍼졌다. 김장열·조성진(2023): 강남→강북 단기 파급이 펀더멘털이 아니라 버블 성분에서 나타났다. Kim & Seo(2021): 수도권에서 매매가격 파급은 최고가 지역에서 바깥으로 일방향, 전세는 이웃 간 상호 파급이었다. 「아파트 가격의 파급효과 분석 – VECM을 중심으로」(부동산 도시연구, 2024): 서울 동남권의 파급이 가장 컸고 코로나 이후 상호의존이 커졌다.
- **개관 – Ghysels, Plazzi, Valkanov & Torous(2013)**: 부동산 가격 예측 가능성 개관. 단기 지속성과 장기 반전, 지역·전국 예측변수를 정리한다.

**정리.** 문헌은 (1) 단기 모멘텀이 가장 강한 신호이고, (2) 지역마다 예측력이 다르며, (3) 국면 전환기에는 복잡한 모형이 쉽게 무너지고, (4) 강남 등 중심지에서 주변으로 파급이 있다고 본다. **우리 모형은 구 더미만 있고 공간 파급 변수가 없다**(§4의 5순위 후보).

### 2.5 예측 평가 방법론 (겹치는 예측 기간, 중첩 모형, 데이터 스누핑)

- **Diebold & Mariano(1995)**: 임의 손실함수에서 두 예측의 정확도가 같은지 검정한다. 손실 차이의 자기상관을 HAC 분산으로 처리하며, h기 앞 예측이면 손실 차이가 MA(h−1) 구조를 갖는다.
- **Harvey, Leybourne & Newbold(1997)**: 작은 표본에서 DM 통계량이 과대 기각하는 문제를 보정하는 수정 통계량(HLN). 우리처럼 시험 월이 적을 때 필수다.
- **Diebold(2015)**: DM 검정은 "모형"이 아니라 "예측"을 비교하는 도구이며, 의사 표본 밖 검정이 과적합을 막아 주는 보증은 아니라고 강조한다.
- **Clark & West(2007)**: **중첩 모형**(B0 ⊂ B1처럼 큰 모형이 작은 모형을 포함)에서는 귀무가설 아래서도 큰 모형이 추가 모수 추정 잡음 때문에 MSPE가 커지므로 DM이 보수적이 된다. 이를 보정한 조정 MSPE 통계량을 제안한다. **"뉴스 변수 추가 효과"는 정확히 중첩 비교이므로 Clark–West가 표준이다.**
- **Giacomini & White(2006)**: 추정 불확실성을 포함한 조건부 예측력 검정. 롤링 창 추정에서 중첩·비중첩 모두 쓸 수 있다.
- **Pesaran & Timmermann(1992)**: 방향(부호) 예측 정확도를 검정하는 비모수 검정.
- **블록 부트스트랩 – Künsch(1989)** 이동 블록 부트스트랩(우리가 쓴 방법), **Politis & Romano(1994)** 정상 부트스트랩(기하분포 길이 블록).
- **데이터 스누핑 – White(2000)** Reality Check, **Hansen, Lunde & Nason(2011)** 모형 신뢰집합(MCS). 여러 설정 중 가장 좋은 것을 고를 때의 다중 비교 문제를 다룬다. 우리는 모든 쌍을 공개했지만 보정하지 않았다.
- **기준선 – Welch & Goyal(2008)**: 주식 위험프리미엄 예측변수 대부분이 표본 밖에서 과거 평균을 이기지 못했다. **Campbell & Thompson(2008)**: 계수·예측에 약한 부호 제약을 걸면 작지만 의미 있는 개선이 생기며, 표본 밖 R²(과거 평균 대비)를 표준 지표로 만들었다. 우리 "과거 평균" 기준선은 이 전통과 같다.
- **실시간 자료 – Croushore & Stark(2001)**: 당시 시점의 자료(빈티지)를 쓰지 않으면 자료 개정이 예측 평가를 바꿀 수 있다. 우리 국토부 자료는 2026년 현재 스냅샷으로, 신고·해제·정정이 반영된 상태다.
- **패널 표준오차 – Driscoll & Kraay(1998)**: 시간·횡단면 의존을 동시에 허용하는 공분산 추정(우리 RQ3 상호작용 검정에서 사용). **Granger(1969)** 인과 검정, **Lundberg & Lee(2017)** SHAP도 우리가 쓰거나 쓸 수 있는 도구다.

---

## 3. 우리 연구와의 비교

| 문헌의 방법 | 우리가 한 것 | 차이·시사점 |
| --- | --- | --- |
| 지역 뉴스 논조로 도시별 가격 예측, 34개 도시·약 2년 앞(Soo, 2018) | 서울 25개 구, 6·12·24개월, 구별 뉴스 배정(위치 개체명으로 대체 비율 0.3%) | 우리는 한 도시 안의 구 단위라 **횡단면 변이가 작고 공통 충격(금리)이 지배**한다. Soo의 식별은 도시 간 차이에서 나온다. 약점이자 null의 한 설명 |
| 표본 내 VAR·그랜저 인과, ARDL(Walker, 2014; 서정석 외, 2021; 부동산법학, 2020; 주택연구, 2017) | 시간 순서 holdout(2022~), expanding window 반복 검증, 같은 모델 B0 대비 증분 | **우리가 더 엄격하다.** 표본 내 선행성은 표본 밖 예측 이득을 보장하지 않는다. 한국 문헌의 엇갈린 방향(심리가 뉴스를 이끔)은 우리 null과 일관된다 |
| 영역 특화 사전, 사람 판독으로 검증한 감성(Loughran & McDonald, 2011; Shapiro 외, 2022; Baker 외, 2016) | 손 사전, 공개 한국어 금융뉴스 분류 모델, SO-PMI 자동 사전 3가지. 사람 검증 없음 | **측정 다양성은 강점**(측정을 바꿔도 결론 동일). **사람 라벨 검증이 없는 것은 약점.** Egami 외(2023)의 DSL처럼 소규모 사람 표본 결합이 표준 권고 |
| 논조 대신 주의·빈도 신호(Bybee 외, 2024; Baker 외, 2016; 검색량 문헌) | 기사 수 변수는 있으나 SHAP 기여 0.04로 거의 없음. 3토픽 LDA | 토픽별 **비중 변화나 보도량 급증(충격)** 같은 주의 신호는 따로 시험하지 않았다 |
| 검색량 지수(Wu & Brynjolfsson, 2015; Beracha & Wintoki, 2013; Zheng 외, 2016) | 사용하지 않음 | 해외에서 가장 일관된 신호인데 우리에게 빠져 있다. 네이버 데이터랩·구글 트렌드로 보완 가능 |
| DM(HLN 보정), 중첩 모형은 Clark–West, 조건부는 Giacomini–White | 월 균등 가중 paired loss 차이의 이동 블록 부트스트랩 95% CI. 공식 검정 없음 | 블록 CI는 의존성을 정직하게 반영하지만, 6개월 블록 8개·12개월 3개·24개월 1개로 **비중첩 블록이 너무 적다.** 문헌 표준 검정을 추가해야 비교 가능 |
| 다중 비교 보정(White, 2000; MCS) | 모든 비교 쌍 공개, 보정 없음, 사후 분석은 "탐색적" 명시 | **사전 등록 + 전부 공개는 문헌 대부분보다 강하다.** 다만 시험 기간을 본 뒤 고정한 부록이라 확증 분석은 아니다 |
| 과거 평균 기준선, 표본 밖 R²(Welch & Goyal, 2008; Campbell & Thompson, 2008) | 과거 평균 대비 MAE 차이 | 일관됨. 우리 결과("2022년 이후 과거 평균을 안정적으로 이기는 모델 없음")는 이 문헌의 전형적 결론과 같다. Campbell–Thompson 식 표본 밖 R²로도 보고하면 비교가 쉽다 |
| 국면 전환·시간 가변 모형(Crawford & Fratantoni, 2003; Bork & Møller, 2015) | 고정 설정 RF·XGBoost·선형, 2022 금리 충격 뒤 트리 모델 크게 실패 | 문헌 예측대로 복잡 모형이 국면 전환에 취약했다. 롤링 창이나 예측 결합은 시험하지 않았다 |
| 공간 파급·공간 패널(Holly 외, 2010; 윤재형, 2022; Kim & Seo, 2021) | 구 더미, K-means 3유형 × 뉴스 상호작용(Driscoll–Kraay) | **공간 모형이 없다.** 강남 파급 변수 하나만 넣어도 문헌과 연결된다 |
| 실시간 빈티지 자료(Croushore & Stark, 2001) | 2026년 현재 스냅샷 | 약점. 늦은 신고·해제가 과거 값에 반영돼 실제 당시 예측보다 유리할 수 있다. 다만 이것도 이득을 부풀리는 방향이라 null 결론은 유지된다 |
| LLM 사후 지식 점검(Glasserman & Lin, 2023; Sarkar & Vafa, 2024) | 결과에 쓰는 측정에는 해당 모델이 없음. 공개 분류 모델은 가중치 공개가 시험 기간 이후 | 분류 모델의 누출은 점검하지 않았다. 다만 null이므로 결론 방향에는 영향이 적다 |
| 다국가·장기 표본 | 2014~2026, 시험 2022~ (약 3~4년) | **시험 기간이 짧고 한 번의 큰 충격(2022 금리)에 지배**된다. 결과를 "서울, 이 기간"으로 한정해 말해야 한다 |

**우리가 문헌보다 강한 점.** (1) 결과 계산 전 사전 설정과 모든 비교 공개, (2) 겹치는 예측 기간을 고려한 블록 신뢰구간, (3) 감성 측정 3종과 구 배정 3종으로 측정 강건성 확인, (4) 표본 밖 증분 비교(같은 모델 B0 대비)라는 엄격한 기준, (5) 효과 상한(최대 개선 폭 중앙값 약 0.8%p)으로 "효과 없음"의 크기를 제시.

**우리가 문헌보다 약한 점.** (1) 한 도시·짧은 시험 기간·비중첩 블록 수 부족, (2) DM/Clark–West 같은 공식 검정 없음, (3) 공간 모형 없음, (4) 실시간 빈티지가 아닌 현재 스냅샷, (5) 사람 라벨 검증 없음, (6) 가격지수가 헤도닉·반복매매 보정 없는 단순 집계.

---

## 4. 문헌이 시사하는 "아직 안 해본 방법" (우선순위)

평가 기준: 발표 가치(질문에 대한 답이 분명한가) × 몇 시간 안 실행 가능성(기존 자료·예측만으로 되는가). 비용은 대략적인 작업 시간이다.

| 순위 | 방법 | 무엇에 답하나 | 필요한 자료 | 작업량 | 위험 |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Diebold–Mariano(HLN 보정) + Clark–West 검정** (Diebold & Mariano, 1995; Harvey 외, 1997; Clark & West, 2007) | "뉴스 추가(B1 vs B0)가 통계적으로 유의한가"를 문헌 표준 검정으로. 서울 월 평균 손실 차이에 Newey–West(시차 h−1) + HLN 소표본 보정, 중첩 비교는 Clark–West(제곱오차 기준) | 저장된 holdout·rolling 예측(이미 있음) | 1~2시간 | 시험 월이 적어 HAC 분산이 불안정. 블록 CI와 결론이 다르면 설명 필요. Clark–West는 MSE 기준이라 MAE 결과와 따로 보고 |
| 2 | **방향(부호) 예측 + Pesaran–Timmermann 검정** (Pesaran & Timmermann, 1992) | 오차 크기는 못 줄여도 "오를지 내릴지"는 뉴스가 맞히는가. 실수요자 관점에서 발표 설득력이 큼 | 기존 예측의 부호, 실제 변동률 부호 | 1시간 | 상승기 비중이 높아 기저율이 치우침. 적중률이 높아도 "항상 상승" 기준선과 비교해야 함 |
| 3 | **검색량 지수(네이버 데이터랩·구글 트렌드)를 대체 심리 지표로** (Wu & Brynjolfsson, 2015; Beracha & Wintoki, 2013; Bulczak, 2021) | 논조가 아니라 "관심"이 예측에 도움이 되는가. 해외에서 가장 일관된 신호 | 네이버 데이터랩 검색어 트렌드 API(2016-01 이후, 상대값), 구글 트렌드 월별(2004~). "아파트 매매", "집값", 구 이름+아파트 | 2~3시간 | 상대 척도·재표본 변동, 네이버는 2016년 시작이라 학습 기간이 짧아짐. 구 단위 검색량은 희소. 결과를 본 뒤 검색어를 고르면 스누핑 → 사전에 검색어 고정 |
| 4 | **서울 월 단위 VAR·그랜저 인과·국소 투영(local projection)으로 "뉴스 주의 충격"** (Granger, 1969; Bybee 외, 2024; Baker 외, 2016) | 한국 문헌처럼 표본 내 선후 관계를 보면 뉴스가 가격을 앞서는가, 따라가는가. 기사 수 급증·토픽 비중 변화를 충격으로 | 서울 월별 가격 변동률, 기사 수, 분류 모델 논조, 금리(모두 있음) | 2~3시간 | 표본 내 분석이라 예측 이득 증거가 아님. 겹치는 변동률을 쓰면 가짜 유의성 → 월 변동률로. "가격이 뉴스를 그랜저 인과한다"가 나오면 오히려 null을 설명하는 좋은 발표 재료 |
| 5 | **강남 파급(공간 시차) 변수 추가** (Holly 외, 2010; 윤재형, 2022; Kim & Seo, 2021) | 구 패널의 공간 의존을 무시해서 뉴스 효과를 놓쳤는가, 강남 선행 변동이 다른 구 예측에 도움이 되는가 | 강남3구 직전 변동률(이미 패널에 있음), 인접 행렬(구 경계) | 2~3시간 | 변수 추가는 사후 탐색이 됨. 2022년 이후 파급 구조가 바뀌었을 수 있음 |
| 6 | 나우캐스팅(h=1~3개월)으로 예측 기간 축소 (Ashwin 외, 2021; Wu & Brynjolfsson, 2015) | 뉴스·검색 신호는 먼 미래보다 "지금"에 강하다는 문헌과 맞춰, 짧은 기간에서는 이득이 있는가 | 기존 패널, 목표만 1~3개월 변동률로 | 2시간 | 국토부 신고 지연(30일)과 현재 스냅샷 문제가 더 커짐. 월 변동률 잡음이 커서 신호 대 잡음비가 낮음 |
| 7 | 사전학습 모델 사후 지식 점검 (Glasserman & Lin, 2023; Sarkar & Vafa, 2024) | 분류 모델 점수에 이후 가격 지식이 섞였는가. 구 이름·날짜 표현을 가린 제목으로 다시 점수화해 지수 차이 비교 | 비공개 로컬 제목, 고정 분류 모델(로컬 추론) | 2~4시간 | null 결론 방향에는 영향이 적어 발표 가치는 중간 |
| 8 | 정책 발표 사건 연구 | 대책 발표(우리 `policy-events.md`) 전후 뉴스 논조·가격 반응. 뉴스가 정책 충격을 전달하는 경로인가 | 정책 일자 목록(있음), 일·주·월 뉴스 지수 | 2~3시간 | 대책이 연달아 나와 사건 창이 겹침. 가격은 월 자료라 반응 식별이 약함 |
| 9 | 롤링 창·예측 결합·DMA (Bork & Møller, 2015; Crawford & Fratantoni, 2003) | 2022 국면 전환에 고정 모형 대신 시간 가변 모형이면 과거 평균을 이기는가 | 기존 패널 | 3~4시간 | 설정 선택이 늘어 스누핑 위험. 블록 수가 적어 차이를 검정하기 어려움 |
| 10 | 모형 신뢰집합(MCS) 또는 Reality Check (Hansen 외, 2011; White, 2000) | 수십 개 설정 중 "가장 좋은 것"이 우연인지. 다중 비교에 대한 질문 대응 | 기존 예측 전체 | 2시간 | 블록 수가 적어 집합이 넓게 나올 가능성이 큼(그 자체가 "구분 불가"라는 메시지) |
| 11 | 사람 라벨 검증 + DSL 보정 (Egami 외, 2023; Ludwig 외, 2025) | 분류기·사전 라벨이 사람 판단과 맞는가 | 이미 준비된 300건 블라인드 표본 | 사람 작업 1~2시간 | 이미 남은 과제로 기록됨. 측정 타당성에는 가장 중요하지만 예측 결론을 바꿀 가능성은 낮음 |
| 12 | 분위수·구간 예측 | 평균이 아니라 하방 위험(하위 분위)을 뉴스가 더 잘 맞히는가 | 기존 패널, 분위수 회귀·분위수 GBM | 2~3시간 | 발표에서 설명 비용이 큼. 표본이 적어 꼬리 분위 추정이 불안정 |

**발표용 추천 조합.** 1·2는 새 자료 없이 1~3시간 안에 끝나고, "뉴스 효과 없음"을 문헌 표준 언어로 말할 수 있게 해 준다. 3 또는 4 중 하나를 더하면 "논조가 아니라 관심을 재면?"과 "뉴스가 가격을 따라가는가?"라는 예상 질문에 답할 수 있다. 어떤 추가 분석이든 기존 부록처럼 **결과 계산 전에 설정을 커밋**하고 "탐색적"으로 표시해야 한다.

---

## 5. 발표에서 인용하기 좋은 문헌 5개

1. **Soo(2018), Review of Financial Studies** — 미국 34개 도시에서 지역 뉴스 논조가 약 2년 뒤 집값을 예측했다. 우리가 검증하려던 가설의 가장 강한 원형이다.
2. **Welch & Goyal(2008), Review of Financial Studies** — 그럴듯한 예측변수 대부분이 표본 밖에서 과거 평균을 이기지 못했다. 우리 결론("과거 평균을 안정적으로 이기는 모델 없음")이 이상한 결과가 아니라 예측 문헌의 전형임을 보여 준다.
3. **「주택시장 뉴스, 소비심리, 가격, 거래량의 관계」(주택연구, 2017)** — 한국 5개 광역시도에서 뉴스가 심리를 이끌기보다 심리가 뉴스를 이끌었다. "한국 뉴스는 가격을 앞서기보다 따라간다"는 우리 null의 해석과 맞닿는다.
4. **Clark & West(2007), Journal of Econometrics** — 변수를 추가한 큰 모형은 효과가 없어도 추정 잡음 때문에 오차가 커지므로 중첩 비교에는 보정 검정이 필요하다. 우리 "B1 vs B0" 비교를 평가하는 표준 도구다.
5. **Egami 외(2023), NeurIPS** — LLM 라벨을 정답처럼 쓰면 신뢰구간이 틀어지므로 소규모 사람 라벨과 결합해야 한다. 우리 분류 모델·사전 지수가 사람 검증 전이라는 한계를 정직하게 말할 근거다.

---

## 6. 확인하지 못한 후보 (인용하지 말 것)

검색 결과 요약이나 제목만 보였고 서지 페이지를 열어 확인하지 못한 후보다. 직접 KCI·DBpia·RISS에서 확인한 뒤에만 인용한다.

- 「생성 AI기반 뉴스 감성 분석과 부동산 가격 예측: LSTM과 VAR모델의 적용」(2024, 한국정보처리학회 계열로 보임). 저자·권호·쪽 미확인. 검색 요약의 RMSE 수치 의미가 불분명하다.
- 이지영·유재필(2021), 텍스트마이닝·k-means 감성 요인과 신경망으로 부동산가격지수 방향 예측. 게재지 미확인.
- 한성대 학위논문(네이버 트렌드 검색량과 아파트 가격·거래량 VAR). 저자·연도 미확인.
- 서울 부동산 지수를 선형회귀·RF·XGBoost·LSTM으로 예측해 선형회귀가 가장 좋았다는 2021년 학술대회 발표(동덕여대 연구진으로 보임). 제목·저자 미확인. 우리 결과와 비슷해 직접 확인할 가치가 있다.
- 서울 아파트 뉴스 논조·실거래가·소비자심리 VECM 연구(가격이 뉴스 논조에 영향, 뉴스는 가격에 직접 영향 없음). 서지 미확인.
- Hohenstatt & Käsbauer(2014), "GECO's Weather Forecast" for the U.K. Housing Market, Journal of Real Estate Research 36(2) — EconBiz 서지만 확인, 초록 미확인.
- Huang, Simpson, Ulybina & Roitman(2019), News-based Sentiment Indicators, IMF WP 19/273 — 검색 목록만 확인, 저자 이니셜 미확인.
- Kristensen-McLachlan 외, "Are Chatbots Reliable Text Annotators? Sometimes" (arXiv:2311.05769) — 검색 스니펫만 확인.
- Xu, Zhao & Yu, "A Real Estate Price Index Forecasting Scheme Based on Online News Sentiment Analysis", Systems 13(1) — 스니펫만 확인.
- 중국 바이두 지수 기반 주택가격 예측 논문들 — 저자·게재지 미확인.
- Cleveland, Cleveland, McRae & Terpenning(1990), STL, Journal of Official Statistics 6, 3–73 — R 문서의 인용으로만 확인했고 게재지 페이지는 열지 못했다(우리가 STL을 썼으므로 인용 시 직접 확인 권장).

---

## 7. 참고문헌

표기 원칙: APA 형식에 가깝게 적었다. 일부 저자 이니셜과 DOI는 RePEc 등 서지 데이터베이스 표기를 따랐고 출판사 페이지와 하나하나 대조하지는 않았다. 저자명을 확인하지 못한 한국어 논문은 제목을 먼저 적고 "(저자 확인 못 함)"으로 표시했다.

### A. 뉴스·검색·소셜미디어와 주택가격

- Bailey, M., Cao, R., Kuchler, T., & Stroebel, J. (2018). The economic effects of social networks: Evidence from the housing market. *Journal of Political Economy, 126*(6), 2224–2276. https://doi.org/10.1086/700073
- Beracha, E., & Wintoki, M. B. (2013). Forecasting residential real estate price changes from online search activity. *Journal of Real Estate Research, 35*(3), 283–312. https://ideas.repec.org/a/jre/issued/v35n32013p283-312.html
- Bork, L., Møller, S. V., & Pedersen, T. Q. (2020). A new index of housing sentiment. *Management Science, 66*(4), 1563–1583. https://doi.org/10.1287/mnsc.2018.3258
- Bulczak, G. M. (2021). Use of Google Trends to predict the real estate market: Evidence from the United Kingdom. *International Real Estate Review, 24*(4), 613–631. https://ideas.repec.org/a/ire/issued/v24n042021p613-631.html
- Case, K. E., Shiller, R. J., & Thompson, A. K. (2012). What have they been thinking? Homebuyer behavior in hot and cold markets. *Brookings Papers on Economic Activity, 43*(2), 265–315. https://www.brookings.edu/articles/what-have-they-been-thinking-homebuyer-behavior-in-hot-and-cold-markets/ (NBER WP 18400: https://www.nber.org/papers/w18400)
- Dietzel, M. A., Braun, N., & Schäfers, W. (2014). Sentiment-based commercial real estate forecasting with Google search volume data. *Journal of Property Investment & Finance, 32*(6), 540–569. https://ideas.repec.org/a/eme/jpifpp/v32y2014i6p540-569.html
- Hannum, C., Arslanli, K. Y., & Kalay, A. F. (2019). Spatial analysis of Twitter sentiment and district-level housing prices. *Journal of European Real Estate Research* (권호 확인 못 함). https://www.econbiz.de/Record/spatial-analysis-of-twitter-sentiment-and-district-level-housing-prices/10012074323
- Hohenstatt, R., Käsbauer, M., & Schäfers, W. (2011). "Geco" and its potential for real estate research: Evidence from the U.S. housing market. *Journal of Real Estate Research, 33*(4), 471–506. https://ideas.repec.org/a/jre/issued/v33n42011p471-506.html
- Nowak, A., & Smith, P. (2017). Textual analysis in real estate. *Journal of Applied Econometrics, 32*(4), 896–918. https://doi.org/10.1002/jae.2550
- Ruscheinsky, J. R., Lang, M., & Schäfers, W. (2018). Real estate media sentiment through textual analysis. *Journal of Property Investment & Finance, 36*(5), 410–428. https://doi.org/10.1108/JPIF-07-2017-0050
- Soo, C. K. (2018). Quantifying sentiment with news media across local housing markets. *Review of Financial Studies, 31*(10), 3689–3719. https://doi.org/10.1093/rfs/hhy036
- Walker, C. B. (2014). Housing booms and media coverage. *Applied Economics, 46*(32), 3954–3967. https://doi.org/10.1080/00036846.2014.948675
- Wu, L., & Brynjolfsson, E. (2015). The future of prediction: How Google searches foreshadow housing prices and sales. In *Economic Analysis of the Digital Economy* (pp. 89–118). University of Chicago Press / NBER. https://www.nber.org/chapters/c12994
- Zamani, M., & Schwartz, H. A. (2017). Using Twitter language to predict the real estate market. In *Proceedings of EACL 2017 (Short Papers)*. https://aclanthology.org/E17-2005/
- Zheng, S., Sun, W., & Kahn, M. E. (2016). Investor confidence as a determinant of China's urban housing market dynamics. *Real Estate Economics, 44*(4), 814–845. https://ideas.repec.org/a/bla/reesec/v44y2016i4p814-845.html
- Zhu, E., Wu, J., Liu, H., & Li, K. (2023). A sentiment index of the housing market in China: Text mining of narratives on social media. *Journal of Real Estate Finance and Economics, 66*(1), 77–118. https://doi.org/10.1007/s11146-022-09900-5
- 서정석, 오지훈, 김정섭. (2021). 부동산 뉴스와 주택경기의 동적 관계에 대한 고찰: 언론보도논조지수 개발을 중심으로. *한국지역개발학회지, 33*(1), 89–112. https://doi.org/10.22885/KRDA.2021.33.1.89 (earticle: https://www.earticle.net/Article/A392187)
- 조상연, 홍은표. (2019). 빅데이터 분석기법을 활용한 아파트 가격 관련 뉴스 기사의 극성 분석. *디지털융복합연구, 17*(9), 47–54. https://www.earticle.net/Article/A362497
- 부동산 뉴스와 아파트 매매가격과 거래량 간의 관계에 대한 빅데이터 시계열 분석 (저자 확인 못 함). (2020). *부동산법학, 24*(2), 53–69. https://doi.org/10.32989/rel.2020.24.2.53
- 주택시장 뉴스, 소비심리, 가격, 거래량의 관계 (저자 확인 못 함). (2017). *주택연구, 25*(3), 5–24. https://doi.org/10.24957/hsr.2017.25.3.01
- Seo, B., Lee, Y., & Cho, H. (2024). Measuring news sentiment of Korea using transformer. *Korean Economic Review, 40*, 149–176. https://econpapers.repec.org/RePEc:kea:keappr:ker-20240101-40-1-05

### B. 텍스트 기반 예측·감성 측정·LLM

- Araci, D. (2019). FinBERT: Financial sentiment analysis with pre-trained language models. *arXiv:1908.10063*. https://arxiv.org/abs/1908.10063
- Ashwin, J., Kalamara, E., & Saiz, L. (2021). *Nowcasting euro area GDP with news sentiment: A tale of two crises* (ECB Working Paper No. 2616). https://ideas.repec.org/p/ecb/ecbwps/20212616.html
- Baker, S. R., Bloom, N., & Davis, S. J. (2016). Measuring economic policy uncertainty. *Quarterly Journal of Economics, 131*(4), 1593–1636. https://doi.org/10.1093/qje/qjw024
- Blei, D. M., Ng, A. Y., & Jordan, M. I. (2003). Latent Dirichlet allocation. *Journal of Machine Learning Research, 3*, 993–1022. https://jmlr.org/papers/v3/blei03a.html
- Bybee, L., Kelly, B., Manela, A., & Xiu, D. (2024). Business news and business cycles. *Journal of Finance, 79*(5), 3105–3147. https://doi.org/10.1111/jofi.13377 (NBER WP 29344: https://www.nber.org/papers/w29344)
- Egami, N., Hinck, M., Stewart, B. M., & Wei, H. (2023). Using imperfect surrogates for downstream inference: Design-based supervised learning for social science applications of large language models. In *Advances in Neural Information Processing Systems 36*. https://proceedings.neurips.cc/paper_files/paper/2023/hash/d862f7f5445255090de13b825b880d59-Abstract.html
- Gentzkow, M., Kelly, B., & Taddy, M. (2019). Text as data. *Journal of Economic Literature, 57*(3), 535–574. https://doi.org/10.1257/jel.20181020
- Gilardi, F., Alizadeh, M., & Kubli, M. (2023). ChatGPT outperforms crowd workers for text-annotation tasks. *Proceedings of the National Academy of Sciences, 120*(30), e2305016120. https://doi.org/10.1073/pnas.2305016120
- Glasserman, P., & Lin, C. (2023). Assessing look-ahead bias in stock return predictions generated by GPT sentiment analysis. *arXiv:2309.17322*. https://arxiv.org/abs/2309.17322
- Huang, A. H., Wang, H., & Yang, Y. (2023). FinBERT: A large language model for extracting information from financial text. *Contemporary Accounting Research, 40*(2), 806–841. https://doi.org/10.1111/1911-3846.12832
- Kalamara, E., et al. (2020). *Making text count: Economic forecasting using newspaper text* (Bank of England Staff Working Paper No. 865). https://www.bankofengland.co.uk/-/media/boe/files/working-paper/2020/making-text-count-economic-forecasting-using-newspaper-text.pdf
- Kim, E., & Shin, H. (n.d.). *KR-FinBert-SC* [Hugging Face model card, snunlp]. https://huggingface.co/snunlp/KR-FinBERT-SC
- Larsen, V. H., & Thorsrud, L. A. (2019). The value of news for economic developments. *Journal of Econometrics, 210*(1), 203–218. https://doi.org/10.1016/j.jeconom.2018.11.013
- Lopez-Lira, A., & Tang, Y. (2023). Can ChatGPT forecast stock price movements? Return predictability and large language models. *arXiv:2304.07619*. https://arxiv.org/abs/2304.07619
- Loughran, T., & McDonald, B. (2011). When is a liability not a liability? Textual analysis, dictionaries, and 10-Ks. *Journal of Finance, 66*(1), 35–65. https://doi.org/10.1111/j.1540-6261.2010.01625.x
- Ludwig, J., Mullainathan, S., & Rambachan, A. (2025). *Large language models: An applied econometric framework* (NBER Working Paper No. 33344). https://doi.org/10.3386/w33344
- Reiss, M. V. (2023). Testing the reliability of ChatGPT for text annotation and classification: A cautionary remark. *arXiv:2304.11085*. https://arxiv.org/abs/2304.11085
- Sarkar, S. K., & Vafa, K. (2024). *Lookahead bias in pretrained language models* (SSRN Working Paper 4754678). ICML 2025 발표 목록: https://icml.cc/virtual/2025/48685
- Shapiro, A. H., Sudhof, M., & Wilson, D. J. (2022). Measuring news sentiment. *Journal of Econometrics, 228*(2), 221–243. https://doi.org/10.1016/j.jeconom.2020.07.053
- Tetlock, P. C. (2007). Giving content to investor sentiment: The role of media in the stock market. *Journal of Finance, 62*(3), 1139–1168. https://doi.org/10.1111/j.1540-6261.2007.01232.x
- Thorsrud, L. A. (2020). Words are the new numbers: A newsy coincident index of the business cycle. *Journal of Business & Economic Statistics, 38*(2), 393–409. https://doi.org/10.1080/07350015.2018.1506344
- Turney, P. D. (2002). Thumbs up or thumbs down? Semantic orientation applied to unsupervised classification of reviews. In *Proceedings of ACL 2002* (pp. 417–424). https://aclanthology.org/P02-1053/

### C. 주택가격 예측 방법

- Bork, L., & Møller, S. V. (2015). Forecasting house prices in the 50 states using dynamic model averaging and dynamic model selection. *International Journal of Forecasting, 31*(1), 63–78. https://doi.org/10.1016/j.ijforecast.2014.05.005
- Case, K. E., & Shiller, R. J. (1989). The efficiency of the market for single-family homes. *American Economic Review, 79*(1), 125–137. https://ideas.repec.org/a/aea/aecrev/v79y1989i1p125-37.html
- Crawford, G. W., & Fratantoni, M. C. (2003). Assessing the forecasting performance of regime-switching, ARIMA and GARCH models of house prices. *Real Estate Economics, 31*(2), 223–243. https://doi.org/10.1111/1540-6229.00064
- Ghysels, E., Plazzi, A., Valkanov, R., & Torous, W. (2013). Forecasting real estate prices. In *Handbook of Economic Forecasting* (Vol. 2, pp. 509–580). Elsevier. https://econpapers.repec.org/RePEc:eee:ecofch:2-509
- Holly, S., Pesaran, M. H., & Yamagata, T. (2010). A spatio-temporal model of house prices in the USA. *Journal of Econometrics, 158*(1), 160–173. https://econpapers.repec.org/RePEc:eee:econom:v:158:y:2010:i:1:p:160-173
- Kim, & Seo. (2021). Micro-analysis of price spillover effect among regional housing submarkets in Korea: Evidence from the Seoul metropolitan area. *Land, 10*(8), 879. https://doi.org/10.3390/land10080879 (저자 이름 전체 확인 못 함)
- Meen, G. (1999). Regional house prices and the ripple effect: A new interpretation. *Housing Studies, 14*(6), 733–753. https://doi.org/10.1080/02673039982524
- Park, B., & Bae, J. K. (2015). Using machine learning algorithms for housing price prediction: The case of Fairfax County, Virginia housing data. *Expert Systems with Applications, 42*(6), 2928–2934. https://bibbase.org/network/publication/park-bae-usingmachinelearningalgorithmsforhousingpricepredictionthecaseoffairfaxcountyvirginiahousingdata-2015
- Plakandaras, V., Gupta, R., Gogas, P., & Papadimitriou, T. (2015). Forecasting the U.S. real house price index. *Economic Modelling, 45*, 259–267. https://doi.org/10.1016/j.econmod.2014.10.050
- Rapach, D. E., & Strauss, J. (2009). Differences in housing price forecastability across US states. *International Journal of Forecasting, 25*(2), 351–372. https://ideas.repec.org/a/eee/intfor/v25y2009i2p351-372.html
- Rosen, S. (1974). Hedonic prices and implicit markets: Product differentiation in pure competition. *Journal of Political Economy, 82*(1), 34–55. https://doi.org/10.1086/260169
- 김장열, 조성진. (2023). Asset price spillover: Fundamental vs. bubbles in Korean housing market. *경제논집, 62*(2), 41–70. https://s-space.snu.ac.kr/handle/10371/198859
- 윤재형. (2022). 아파트 매매가격 및 전세가격의 지역별 파급효과: GVAR 모형 접근법. *아태비즈니스연구, 13*(3), 343–359. https://doi.org/10.32599/apjb.13.3.202209.343
- 아파트 가격의 파급효과 분석 – VECM을 중심으로 (저자 확인 못 함). (2024). *부동산 도시연구, 16*(2), 59–82. https://doi.org/10.22423/KREUS.2024.16.2.59

### D. 예측 평가·통계 방법

- Campbell, J. Y., & Thompson, S. B. (2008). Predicting excess stock returns out of sample: Can anything beat the historical average? *Review of Financial Studies, 21*(4), 1509–1531. https://doi.org/10.1093/rfs/hhm055
- Clark, T. E., & West, K. D. (2007). Approximately normal tests for equal predictive accuracy in nested models. *Journal of Econometrics, 138*(1), 291–311. https://econpapers.repec.org/RePEc:eee:econom:v:138:y:2007:i:1:p:291-311
- Croushore, D., & Stark, T. (2001). A real-time data set for macroeconomists. *Journal of Econometrics, 105*(1), 111–130. https://doi.org/10.1016/S0304-4076(01)00072-0
- Diebold, F. X. (2015). Comparing predictive accuracy, twenty years later: A personal perspective on the use and abuse of Diebold–Mariano tests. *Journal of Business & Economic Statistics, 33*(1). https://doi.org/10.1080/07350015.2014.983236
- Diebold, F. X., & Mariano, R. S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics, 13*(3), 253–263. https://econpapers.repec.org/RePEc:bes:jnlbes:v:13:y:1995:i:3:p:253-63
- Driscoll, J. C., & Kraay, A. C. (1998). Consistent covariance matrix estimation with spatially dependent panel data. *Review of Economics and Statistics, 80*(4), 549–560. https://doi.org/10.1162/003465398557825
- Giacomini, R., & White, H. (2006). Tests of conditional predictive ability. *Econometrica, 74*(6), 1545–1578. https://doi.org/10.1111/j.1468-0262.2006.00718.x
- Granger, C. W. J. (1969). Investigating causal relations by econometric models and cross-spectral methods. *Econometrica, 37*(3), 424–438. https://doi.org/10.2307/1912791
- Hansen, P. R., Lunde, A., & Nason, J. M. (2011). The model confidence set. *Econometrica, 79*(2), 453–497. https://doi.org/10.3982/ECTA5771
- Harvey, D., Leybourne, S., & Newbold, P. (1997). Testing the equality of prediction mean squared errors. *International Journal of Forecasting, 13*(2), 281–291. https://econpapers.repec.org/RePEc:eee:intfor:v:13:y:1997:i:2:p:281-291
- Künsch, H. R. (1989). The jackknife and the bootstrap for general stationary observations. *Annals of Statistics, 17*(3), 1217–1241. https://doi.org/10.1214/aos/1176347265
- Lundberg, S. M., & Lee, S.-I. (2017). A unified approach to interpreting model predictions. In *Advances in Neural Information Processing Systems 30* (pp. 4765–4774). https://arxiv.org/abs/1705.07874
- Pesaran, M. H., & Timmermann, A. (1992). A simple nonparametric test of predictive performance. *Journal of Business & Economic Statistics, 10*(4), 561–565. https://econpapers.repec.org/RePEc:bes:jnlbes:v:10:y:1992:i:4:p:561-65
- Politis, D. N., & Romano, J. P. (1994). The stationary bootstrap. *Journal of the American Statistical Association, 89*(428), 1303–1313. https://doi.org/10.1080/01621459.1994.10476870
- Welch, I., & Goyal, A. (2008). A comprehensive look at the empirical performance of equity premium prediction. *Review of Financial Studies, 21*(4), 1455–1508. https://doi.org/10.1093/rfs/hhm014
- White, H. (2000). A reality check for data snooping. *Econometrica, 68*(5), 1097–1126. https://doi.org/10.1111/1468-0262.00152
