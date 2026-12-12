"""2007~2019년 기사 검증용 AI 기준 판정: 연도별 50건씩 층화 무작위 650건을 뽑아 LLM 판정을 받는다.

54번과 같은 방식이다: 44번의 판정 기준(GUIDE)·호출 방식(로컬 claude CLI)·모델(sonnet)·묶음 크기(25건), 연도별 50건, 시드 42.
모집단은 분류기를 적용할 기사와 같다: ym 2007-01~2019-12, 72번 keep=True.
이 650건은 학습에 쓰지 않는다(분류기는 2026년 판정만으로 학습한다). 사람 라벨이 아니라 AI 판정이므로 성능은 'AI 기준 일치도'로 적는다.
2020~2025년 구간은 54번이 이미 판정한 300건(poc/data/datasets/lag2020/judge_past_sonnet.jsonl)을 그대로 쓴다.
실행: poc/.venv/bin/python -I poc/src/74_llm_judge_2007.py [--dry-run] [--model sonnet] [--workers 4]
      --dry-run 은 표본 목록만 저장하고 LLM을 부르지 않는다.
결과: poc/data/datasets/lag2007/judge_past_sample.csv (id, ym, year), judge_past_<model>.jsonl (id, rel, dir, cur, fut)
"""
import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
judge = import_module('44_llm_judge_2026')
DATA = ROOT/'data/datasets/lag2007'
PER_YEAR = 50
YEARS = 13


def sample():
    news = pd.read_parquet(DATA/'articles.parquet', columns=['id', 'ym', 'title', 'excerpt'])
    keep = pd.read_parquet(DATA/'prefilter.parquet', columns=['id', 'keep'])
    news = news.merge(keep, on='id', validate='one_to_one')
    news = news[(news.ym >= '2007-01') & (news.ym <= '2019-12') & news.keep].sort_values('id').reset_index(drop=True)
    news['year'] = news.ym.str[:4]
    picked = news.groupby('year').sample(PER_YEAR, random_state=42)
    return picked.sort_values('id').reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    picked = sample()
    assert len(picked) == YEARS*PER_YEAR and picked.id.is_unique
    picked[['id', 'ym', 'year']].to_csv(DATA/'judge_past_sample.csv', index=False)
    path = DATA/f'judge_past_{args.model}.jsonl'
    done = {json.loads(l)['id'] for l in path.open(encoding='utf-8')} if path.exists() else set()
    todo = [r for r in picked.itertuples() if r.id not in done]
    batches = [todo[i:i+25] for i in range(0, len(todo), 25)]
    print(f'대상 {len(picked)} | 완료 {len(done)} | 이번 {len(todo)} | 묶음 {len(batches)} | 모델 {args.model}', flush=True)
    if args.dry_run:
        return
    lock, count, start = threading.Lock(), dict(ok=0, fail=0), time.time()

    def run(batch):
        err = ''
        for attempt in range(3):
            try:
                found, err = judge.ask(batch, args.model)
            except Exception as e:
                found, err = {}, repr(e)[:200]
            if len(found) == len(batch):
                with lock, path.open('a', encoding='utf-8') as f:
                    for i, (rel, direction, cur, fut) in sorted(found.items()):
                        if rel == 'N':
                            direction, cur, fut = 'N', 'N', 'N'
                        f.write(json.dumps(dict(id=batch[i-1].id, rel=rel, dir=direction, cur=cur, fut=fut)) + '\n')
                    count['ok'] += len(batch)
                    print(f"  {count['ok']}건, {time.time()-start:.0f}초", flush=True)
                return
            time.sleep(15*(attempt+1))
        with lock:
            count['fail'] += len(batch)
            print('  실패:', err.replace('\n', ' '), flush=True)

    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(run, batches))
    print(f"끝: 성공 {count['ok']} 실패 {count['fail']} | {time.time()-start:.0f}초", flush=True)


if __name__ == '__main__':
    main()
