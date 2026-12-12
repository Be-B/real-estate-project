"""2007-01~2019-12 기사(72번 keep=True)를 53번과 같은 설정으로 고정 A.X 인코더 벡터화한다. 로컬 모델이며 LLM 호출이 아니다.

53번의 encode()를 그대로 부른다: 같은 가중치 리비전(45번 REVISION)·입력('제목. 발췌문', 수집 원문 raw)·MAX_LENGTH·요약(CLS, 평균, 최댓값).
2020~2025 벡터는 53번 결과, 2026년 벡터는 45번 결과를 그대로 쓰므로 여기서는 만들지 않는다.
같은 설정인지 확인하려고 2026년 기사 64건(45번 저장본)과 2020~2025 기사 64건(53번 저장본)을 다시 인코딩해 최대 절대 차이를 저장한다.
실행: TOKENIZERS_PARALLELISM=false poc/.venv/bin/python -I poc/src/73_ax_vectors_2007.py
결과: poc/data/datasets/lag2007/vectors_2007_2019.npz (id, cls, mean, max), poc/out/lag2007/vector_check.csv
"""
import sys
import time
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
v53 = import_module('53_ax_vectors_2020')
ax, base = v53.ax, v53.base
assert base.TEXT == 'raw'
DATA = ROOT/'data/datasets/lag2007'
OUT = ROOT/'out/lag2007'


def recheck(name, sample, saved, tok, model, device):
    c, m, p, _ = v53.encode(base.article_texts(sample).tolist(), tok, model, device)
    pos = pd.Series(np.arange(len(saved['id'])), index=saved['id']).loc[sample.id.astype(str)].to_numpy()
    return [dict(saved=name, summary=k, n=len(sample), max_abs_diff=float(np.abs(v - saved[k][pos]).max()),
                 mean_cosine=float(np.mean(np.sum(v*saved[k][pos], 1)/(np.linalg.norm(v, axis=1)*np.linalg.norm(saved[k][pos], axis=1)))))
            for k, v in (('cls', c), ('mean', m), ('max', p))]


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    start = time.time()
    snapshot = snapshot_download(ax.MODEL, revision=ax.REVISION, local_files_only=True)
    device = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
    tok = AutoTokenizer.from_pretrained(snapshot)
    model = AutoModel.from_pretrained(snapshot, attn_implementation='eager', dtype=torch.float32).to(device).eval()
    news = pd.read_parquet(DATA/'articles.parquet', columns=['id', 'ym', 'title', 'excerpt'])
    keep = pd.read_parquet(DATA/'prefilter.parquet', columns=['id', 'keep'])
    news = news.merge(keep, on='id', validate='one_to_one')

    rows = recheck('45번 2026', news[news.ym >= '2026-01'].sample(64, random_state=42).reset_index(drop=True),
                   np.load(ROOT/'out/article_clf_2026/vectors.npz'), tok, model, device)
    mid = news[(news.ym >= '2020-01') & (news.ym <= '2025-12') & news.keep]
    rows += recheck('53번 2020~2025', mid.sample(64, random_state=42).reset_index(drop=True),
                    np.load(ROOT/'data/datasets/lag2020/vectors_2020_2025.npz'), tok, model, device)
    check = pd.DataFrame(rows)
    check.to_csv(OUT/'vector_check.csv', index=False)
    print(check.to_string(index=False), flush=True)

    news = news[(news.ym >= '2007-01') & (news.ym <= '2019-12') & news.keep].sort_values('id').reset_index(drop=True)
    cls, mean, peak, lengths = v53.encode(base.article_texts(news).tolist(), tok, model, device)
    assert news.id.is_unique and all(np.isfinite(x).all() for x in (cls, mean, peak))
    np.savez_compressed(DATA/'vectors_2007_2019.npz', id=news.id.to_numpy(str), cls=cls, mean=mean, max=peak)
    print(f'기사 {len(news)} | 토큰 수 중앙값 {int(np.median(lengths))} | {ax.MAX_LENGTH} 초과 {int((lengths > ax.MAX_LENGTH).sum())} | '
          f'장치 {device} | {time.time()-start:.0f}초')


if __name__ == '__main__':
    main()
