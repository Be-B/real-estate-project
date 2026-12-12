"""2026년 기사 전체를 고정 SKT A.X 인코더로 벡터화한다 (CLS, 평균, 최댓값 세 가지 요약).

21_ax_embeddings.py와 같은 가중치 리비전·입력(제목. 발췌문)·최대 길이를 쓰되, 규칙 후보가 아닌 기사도 포함한다.
실행: TOKENIZERS_PARALLELISM=false poc/.venv/bin/python -I poc/src/45_ax_article_vectors_2026.py
결과: poc/out/article_clf_2026/vectors.npz (id, cls, mean, max)
ARTICLE_TEXT=clean을 앞에 붙이면 50번이 정제한 글을 쓰고 결과는 poc/out/article_clf_2026_clean/에 둔다 (46번 설명 참고).
"""
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from huggingface_hub import snapshot_download
from transformers import AutoModel, AutoTokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
base = import_module('46_article_classifiers_2026')     # 입력 글과 결과 폴더를 46번과 한곳에서 정한다
OUT = base.OUT
MODEL = 'skt/A.X-Encoder-base'
REVISION = '9708f9c404ace91efd25c06fac2d73413616f4ef'
MAX_LENGTH = 256
START = '2026-01'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_download(MODEL, revision=REVISION, local_files_only=True)
    device = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
    tok = AutoTokenizer.from_pretrained(snapshot)
    model = AutoModel.from_pretrained(snapshot, attn_implementation='eager', dtype=torch.float32).to(device).eval()
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet', columns=['id', 'ym', 'title', 'excerpt'])
    news = news[news.ym >= START].sort_values('id').reset_index(drop=True)
    texts = base.article_texts(news).tolist()
    lengths = np.array([len(ids) for ids in tok(texts, truncation=False, padding=False)['input_ids']])
    order = np.argsort(lengths, kind='stable')
    size = model.config.hidden_size
    cls, mean, peak = (np.empty((len(news), size), dtype=np.float32) for _ in range(3))
    with torch.inference_mode():
        for start in range(0, len(order), 32):
            idx = order[start:start+32]
            batch = tok([texts[i] for i in idx], padding=True, truncation=True, max_length=MAX_LENGTH,
                        return_tensors='pt', return_special_tokens_mask=True).to(device)
            keep = (batch['attention_mask'].bool() & ~batch.pop('special_tokens_mask').bool()).unsqueeze(-1)
            hidden = model(**batch).last_hidden_state
            cls[idx] = hidden[:, 0].cpu().numpy()                                    # 맨 앞 토큰
            mean[idx] = ((hidden*keep).sum(1)/keep.sum(1).clamp_min(1)).cpu().numpy()  # 내용 토큰 평균
            peak[idx] = hidden.masked_fill(~keep, -1e4).max(1).values.cpu().numpy()    # 내용 토큰 최댓값
            if start % 640 == 0:
                print(f'{start+len(idx)}/{len(order)}', flush=True)
    assert news.id.is_unique and all(np.isfinite(x).all() for x in (cls, mean, peak))
    np.savez_compressed(OUT/'vectors.npz', id=news.id.to_numpy(str), cls=cls, mean=mean, max=peak)
    print(f'기사 {len(news)} | 차원 {size} | 토큰 수 중앙값 {int(np.median(lengths))}, 최대 {lengths.max()} | '
          f'{MAX_LENGTH} 초과 {int((lengths > MAX_LENGTH).sum())} | 장치 {device} | 입력 {base.TEXT} → {OUT.name}')


if __name__ == '__main__':
    main()
