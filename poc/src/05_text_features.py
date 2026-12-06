"""뉴스 원본 → 중복 정리 → 순비관 지수, 기사 수 증감률, LDA 토픽 비중(월별), TF-IDF 군집과 LDA 비교.
사전·토픽 모델·군집은 학습 구간(TRAIN_END 이전) 기사로만 만든다.
사용: python 05_text_features.py <뉴스 폴더> <출력 폴더>"""
import sys, glob, json, re, pathlib, numpy as np, pandas as pd
from kiwipiepy import Kiwi
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.decomposition import LatentDirichletAllocation, TruncatedSVD
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score, adjusted_rand_score, normalized_mutual_info_score
from sklearn.preprocessing import normalize
raw, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
TRAIN_END, K, SEED = "2016-04", 8, 42

rows = []
for f in sorted(glob.glob(raw + "/news_*.jsonl")):
    for line in open(f, encoding="utf-8"):
        if line.strip(): rows.append(json.loads(line))
d = pd.DataFrame(rows); n0 = len(d)
d["ym"] = d.date.str[:4] + "-" + d.date.str[4:6]
d["lead"] = d.lead.fillna("").str.replace(r"<[^>]+>", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
d["tkey"] = d.title.str.replace(r"[^0-9A-Za-z가-힣]", "", regex=True)
d = d.drop_duplicates("id"); n1 = len(d)
d = d.drop_duplicates(["ym", "tkey"]).reset_index(drop=True); n2 = len(d)
print(f"기사 {n0} → id 중복 제거 {n1} → 같은 달 같은 제목 제거 {n2} (중복률 {(n0-n2)/n0:.1%})")

# 순비관 지수: 제목·본문 앞부분의 비관 단어 수와 낙관 단어 수 비교 (부동산 용어를 넣은 사전, 사람 라벨 검증은 PoC 범위 밖)
NEG = ["하락", "급락", "폭락", "내림", "약세", "침체", "냉각", "한파", "위축", "급감", "미분양", "역전세", "깡통", "경매", "연체",
       "부실", "급매", "절벽", "관망", "꺾", "둔화", "조정", "빙하기", "얼어붙", "추락", "주춤", "적체", "하우스푸어", "뚝",
       "불안", "위기", "공포", "쇼크", "한숨", "썰렁", "거품", "버블", "부도", "먹구름", "비상", "우려", "떨어", "내려", "마이너스"]
POS = ["상승", "급등", "폭등", "오름", "강세", "신고가", "최고가", "과열", "호황", "활기", "회복", "반등", "완판", "열기",
       "불장", "패닉바잉", "껑충", "치솟", "들썩", "훈풍", "품귀", "매수세", "호조", "뛰", "올라", "올랐", "고공", "봇물",
       "북적", "흥행", "인기", "수혜", "기대감", "살아나", "호재", "랠리", "사상 최대", "후끈"]
cnt = lambda s, ws: sum(s.count(w) for w in ws)
tl = d.title + " " + d.lead                              # 제목과 본문 앞부분(약 200자)
d["neg"] = tl.map(lambda s: cnt(s, NEG)); d["pos"] = tl.map(lambda s: cnt(s, POS))
d["tone"] = np.sign(d.pos - d.neg)                      # +1 낙관, -1 비관, 0 중립
m = d.groupby("ym").agg(n_sample=("id", "size"), n_neg=("tone", lambda s: (s < 0).sum()), n_pos=("tone", lambda s: (s > 0).sum()))
m["news_neg"] = (m.n_neg - m.n_pos) / (m.n_neg + m.n_pos)          # 순비관 지수(-1~1)
m["neg_share"] = m.n_neg / m.n_sample
c = pd.read_csv(pathlib.Path(raw) / "_counts.csv", names=["ym", "news_cnt", "got"]).drop_duplicates("ym").set_index("ym").sort_index()
m = m.join(c.news_cnt)
m["news_cnt_chg"] = m.news_cnt / m.news_cnt.shift(1).rolling(3).mean() - 1
print("제목·본문 앞부분에 비관·낙관 단어가 하나라도 있는 기사 비율", f"{(d.tone != 0).mean():.1%}")

# 형태소 분석: 제목 + 본문 앞부분의 명사
kiwi = Kiwi()
STOP = set("기자 뉴스 사진 제공 오전 오후 이번 지난 올해 지난해 내년 최근 관련 대한 통해 위해 경우 때문 이후 이상 이하 정도 가운데 이날 현재 한편 예정 진행 기준 대비 이데일리 머니투데이 파이낸셜뉴스 서울경제 한국경제 매일경제 아시아경제 헤럴드경제 연합뉴스".split())
def toks(texts):
    res = []
    for r in kiwi.tokenize(texts):
        res.append(" ".join(t.form for t in r if t.tag in ("NNG", "NNP") and len(t.form) > 1 and t.form not in STOP))
    return res
d["tok"] = toks((d.title + ". " + d.lead).tolist())
tr = d.ym <= TRAIN_END
cv = CountVectorizer(min_df=20, max_df=0.25, token_pattern=r"\S+")
Xtr = cv.fit_transform(d.tok[tr]); X = cv.transform(d.tok)
vocab = np.array(cv.get_feature_names_out())
print("학습 구간 기사", int(tr.sum()), "| 어휘", len(vocab))
lda = LatentDirichletAllocation(n_components=K, learning_method="batch", max_iter=30, random_state=SEED, n_jobs=-1).fit(Xtr)
import joblib; joblib.dump({"cv": cv, "lda": lda, "stop": STOP}, out / "lda_model.joblib")   # 정책 보도자료에 같은 토픽 틀을 적용하기 위해 저장
T = lda.transform(X)
top = {f"topic_{k+1}": " ".join(vocab[np.argsort(-lda.components_[k])[:12]]) for k in range(K)}
pd.Series(top).to_csv(out / "lda_topics.csv", header=["대표 단어"])
for k, v in top.items(): print(k, "|", v)
for k in range(K): d[f"topic_{k+1}"] = T[:, k]
d["lda_main"] = T.argmax(1)
m = m.join(d.groupby("ym")[[f"topic_{k+1}" for k in range(K)]].mean())
m.to_csv(out / "text_monthly.csv")

# 비지도 (가): TF-IDF → 차원축소(SVD 50) → K-means, LDA와 비교
tf = TfidfTransformer(sublinear_tf=True).fit(Xtr)
svd = TruncatedSVD(50, random_state=SEED).fit(tf.transform(Xtr))
Z = normalize(svd.transform(tf.transform(X))); Ztr = Z[tr.values]
rng = np.random.default_rng(SEED); si = rng.choice(len(Ztr), min(8000, len(Ztr)), replace=False)
rep = []
for k in range(3, 9):
    labs = [KMeans(k, n_init=1, random_state=s).fit(Ztr).labels_ for s in range(10)]
    ari = np.mean([adjusted_rand_score(labs[0], l) for l in labs[1:]])
    km = KMeans(k, n_init=10, random_state=SEED).fit(Ztr)
    rep.append(dict(K=k, 실루엣=silhouette_score(Ztr[si], km.labels_[si]), 관성=km.inertia_, 초기값ARI=ari))
rep = pd.DataFrame(rep); rep.to_csv(out / "text_cluster_k.csv", index=False); print(rep.round(3).to_string(index=False))
km = KMeans(K, n_init=10, random_state=SEED).fit(Ztr); d["km"] = km.predict(Z)
cen = svd.inverse_transform(km.cluster_centers_)
kt = {f"군집_{k+1}": " ".join(vocab[np.argsort(-cen[k])[:10]]) for k in range(K)}
pd.Series(kt).to_csv(out / "text_cluster_terms.csv", header=["대표 단어"])
for k, v in kt.items(): print(k, f"({(d.km==int(k[-1])-1).mean():.0%})", "|", v)
print("K-means(K=8)와 LDA 주 토픽의 일치: NMI", round(normalized_mutual_info_score(d.km, d.lda_main), 3), "ARI", round(adjusted_rand_score(d.km, d.lda_main), 3))
d[["id", "ym", "provider", "title", "tone", "lda_main", "km"]].to_parquet(out / "news_docs.parquet")
print(m[["n_sample", "news_cnt", "news_neg", "neg_share"]].describe().round(3).to_string())
