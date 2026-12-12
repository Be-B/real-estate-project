"""2026년 기사 한 건마다 LLM이 관련성·방향·시점을 판정한다 (사람 라벨 대신 쓰는 임시 정답).

한국은행 Box 1의 순서(포함 여부 → 시점, 이어서 감성)를 서울 아파트 매매가격 과제에 맞춰 옮겼다.
입력은 수집 당시의 제목과 발췌문(약 200자)이며, 분류 모형이 보는 글과 같다.
실행: poc/.venv/bin/python -I poc/src/44_llm_judge_2026.py [--model sonnet] [--sample N] [--workers K]
결과: poc/data/datasets/article_judge_2026/labels_<model>.jsonl (id, rel, dir, cur, fut). 판정한 기사는 건너뛴다.
"""
import argparse
import json
import re
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'data/datasets/article_judge_2026'
START = '2026-01'
GUIDE = """너는 한국 부동산 뉴스 판정자다. 기사마다 제목과 본문 첫머리(약 200자)가 주어진다.
추론하지 말고 기사에 명시된 서술만 근거로 아래 세 가지를 판정한다.

[1. 관련성] 서울 아파트 매매가격을 판단하는 데 유의미한 정보가 있는가.
Y (포함)
- 서울, 수도권 또는 전국 주택(아파트) 매매·전세 시장의 가격, 거래량, 매수 심리, 매물, 입주·공급 물량의 동향이나 전망
- 서울 주택시장에 적용되는 주택·대출·세제 정책과 규제(대책 발표, 규제지역 지정, 대출 한도, 기준금리 결정 등)와 그에 대한 시장 반응
- 서울 자치구나 단지의 실거래가, 신고가, 가격 변동
N (제외)
- 특정 단지·상가·오피스텔의 분양 안내, 홍보, 수상·행사·브랜드 소개
- 서울이 아닌 지방 한 곳에만 해당하는 소식 (수도권 전체나 전국 동향은 포함)
- 상업용 부동산, 토지, 해외 부동산, 건설사 실적·수주·인사
- 부동산이 소재로만 나오는 정치 공방, 사건·사고, 인물 기사, 재산 공개
- 주택시장과 무관한 기사

[2. 방향] 관련성이 Y일 때, 기사가 전하는 주택 매매가격·매매 거래·매수 심리의 흐름.
U = 오름 (가격 상승, 신고가, 거래 증가, 매수세 강화, 과열, 상승 전망)
D = 내림 (가격 하락, 거래 감소, 매수세 위축, 급매 증가, 하락 전망)
N = 중립 (방향을 말하지 않음, 보합, 오름세 둔화, 오름과 내림이 함께 나와 한쪽으로 정할 수 없음)
정책·규제 발표 자체는 방향이 아니다. 기사가 가격이나 거래의 움직임을 직접 서술할 때만 U 또는 D로 한다.
전세·월세만 다룬 기사는 방향을 N으로 한다.

[3. 시점] 관련성이 Y일 때, 그 정보가 언제에 관한 것인가. 둘 다 Y일 수 있다.
현재 = 이미 일어난 일, 확정된 수치와 통계, 현재 상황에 대한 평가
미래 = 전망, 예측, 계획, 시행 예정인 제도처럼 앞으로의 상황을 뚜렷하게 서술

관련성이 N이면 나머지는 모두 N으로 쓴다.
출력 형식: 기사 번호|관련성|방향|현재|미래  (예: 3|Y|U|Y|N, 4|N|N|N|N)
기사 수만큼 줄을 출력하고 다른 말은 쓰지 않는다."""
LINE = re.compile(r'^\s*\[?(\d+)\]?\s*\|\s*([YN])\s*\|\s*([UDN])\s*\|\s*([YN])\s*\|\s*([YN])\s*$')


def clean(text):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', text or '')).strip()


def ask(batch, model):
    prompt = '\n'.join(f"[{i+1}] 제목: {clean(r.title)}\n본문: {clean(r.excerpt)[:220]}" for i, r in enumerate(batch))
    cmd = ['claude', '-p', '--model', model, '--system-prompt', GUIDE, '--tools', '', '--strict-mcp-config',
           '--setting-sources', '', '--no-session-persistence']
    reply = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600)
    found = {}
    for line in reply.stdout.splitlines():
        m = LINE.match(line)
        if m and 1 <= int(m.group(1)) <= len(batch):
            found[int(m.group(1))] = m.groups()[1:]
    return found, (reply.stderr or reply.stdout)[:200]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='sonnet')
    ap.add_argument('--sample', type=int, default=0, help='무작위 N건만 판정 (판정자 간 일치도 확인용, 시드 42)')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--batch', type=int, default=25)
    ap.add_argument('--limit', type=int, default=0, help='앞에서부터 N건만 (시험 실행용)')
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    news = pd.read_parquet(ROOT/'data/datasets/news_price/articles.parquet', columns=['id', 'ym', 'title', 'excerpt'])
    news = news[news.ym >= START].sort_values('id').reset_index(drop=True)
    if args.sample:
        news = news.sample(args.sample, random_state=42).sort_values('id').reset_index(drop=True)
    path = OUT/(f'labels_{args.model}' + (f'_sample{args.sample}' if args.sample else '') + '.jsonl')
    done = {json.loads(l)['id'] for l in path.open(encoding='utf-8')} if path.exists() else set()
    todo = [r for r in news.itertuples() if r.id not in done]
    if args.limit:
        todo = todo[:args.limit]
    batches = [todo[i:i+args.batch] for i in range(0, len(todo), args.batch)]
    print(f'대상 {len(news)} | 완료 {len(done)} | 이번 {len(todo)} | 묶음 {len(batches)} | 모델 {args.model}', flush=True)
    lock, count, start = threading.Lock(), dict(ok=0, fail=0), time.time()

    def run(batch):
        err = ''
        for attempt in range(3):
            try:
                found, err = ask(batch, args.model)
            except Exception as e:  # 시간 초과 등은 다시 시도한다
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
