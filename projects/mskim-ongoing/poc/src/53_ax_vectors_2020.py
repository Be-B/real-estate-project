"""2020-01~2025-12 기사(52번 keep=True)를 45번과 같은 설정으로 고정 A.X 인코더 벡터화한다.

45번과 같은 가중치 리비전·입력('제목. 발췌문', 수집 원문 raw)·MAX_LENGTH·요약(CLS, 평균, 최댓값)을 쓴다.
2026년 벡터는 45번 결과(out/article_clf_2026/vectors.npz)를 그대로 쓰므로 여기서는 만들지 않는다.
같은 설정인지 확인하려고 2026년 기사 64건을 다시 인코딩해 저장본과의 최대 절대 차이를 출력·저장한다.
실행: TOKENIZERS_PARALLELISM=false poc/.venv/bin/python -I poc/src/53_ax_vectors_2020.py
결과: poc/data/datasets/lag2020/vectors_2020_2025.npz (id, cls, mean, max), poc/out/lag2020/vector_check.csv
"""
import os
import sys
from importlib import import_module
from pathlib import Path

os.environ.setdefault('ARTICLE_TEXT', 'raw')
import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
ax = import_module('45_ax_article_vectors_2026')
base = ax.base
assert base.TEXT == 'raw'
DATA = ROOT/'data/datasets/lag2020'
OUT = ROOT/'out/lag2020'


def encode(texts, tok, model, device):
    lengths = np.array([len(ids) for ids in tok(texts, truncation=False, padding=False)['input_ids']])
    order = np.argsort(lengths, kind='stable')
    size = model.config.hidden_size
    cls, mean, peak = (np.empty((len(texts), size), dtype=np.float32) for _ in range(3))
    with torch.inference_mode():
        for start in range(0, len(order), 32):
            idx = order[start:start+32]
            batch = tok([texts[i] for i in idx], padding=True, truncation=True, max_length=ax.MAX_LENGTH,
                        return_tensors='pt', return_special_tokens_mask=True).to(device)
            keep = (batch['attention_mask'].bool() & ~batch.pop('special_tokens_mask').bool()).unsqueeze(-1)
            hidden = model(**batch).last_hidden_state
            cls[idx] = hidden[:, 0].cpu().numpy()
            mean[idx] = ((hidden*keep).sum(1)/keep.sum(1).clamp_min(1)).cpu().numpy()
            peak[idx] = hidden.masked_fill(~keep, -1e4).max(1).values.cpu().numpy()
            if start % 3200 == 0:
                print(f'{start+len(idx)}/{len(order)}', flush=True)
    return cls, mean, peak, lengths


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_download(ax.MODEL, revision=ax.REVISION, local_files_only=True)
    device = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
    tok = AutoTokenizer.from_pretrained(snapshot)
    model = AutoModel.from_pretrained(snapshot, attn_implementation='eager', dtype=torch.float32).to(device).eval()
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet', columns=['id', 'ym', 'title', 'excerpt'])

    # 같은 설정 확인: 2026년 기사 64건을 다시 인코딩해 45번 저장본과 비교
    saved = np.load(ROOT/'out/article_clf_2026/vectors.npz')
    sample = news[news.ym >= '2026-01'].sample(64, random_state=42).reset_index(drop=True)
    c, m, p, _ = encode(base.article_texts(sample).tolist(), tok, model, device)
    pos = pd.Series(np.arange(len(saved['id'])), index=saved['id']).loc[sample.id.astype(str)].to_numpy()
    check = pd.DataFrame([dict(summary=k, n=len(sample), max_abs_diff=float(np.abs(v - saved[k][pos]).max()),
                               mean_cosine=float(np.mean(np.sum(v*saved[k][pos], 1) /
                                                         (np.linalg.norm(v, axis=1)*np.linalg.norm(saved[k][pos], axis=1)))))
                          for k, v in (('cls', c), ('mean', m), ('max', p))])
    check.to_csv(OUT/'vector_check.csv', index=False)
    print(check.to_string(index=False), flush=True)

    keep = pd.read_parquet(ROOT/'data/datasets/article_prefilter/prefilter.parquet', columns=['id', 'keep'])
    news = news.merge(keep, on='id', validate='one_to_one')
    news = news[(news.ym >= '2020-01') & (news.ym <= '2025-12') & news.keep].sort_values('id').reset_index(drop=True)
    cls, mean, peak, lengths = encode(base.article_texts(news).tolist(), tok, model, device)
    assert news.id.is_unique and all(np.isfinite(x).all() for x in (cls, mean, peak))
    np.savez_compressed(DATA/'vectors_2020_2025.npz', id=news.id.to_numpy(str), cls=cls, mean=mean, max=peak)
    print(f'기사 {len(news)} | 토큰 수 중앙값 {int(np.median(lengths))} | {ax.MAX_LENGTH} 초과 {int((lengths > ax.MAX_LENGTH).sum())} | 장치 {device}')


if __name__ == '__main__':
    main()
