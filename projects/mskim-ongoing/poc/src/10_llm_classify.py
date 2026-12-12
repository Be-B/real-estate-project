"""LLM으로 뉴스 기사의 종류와 가격·거래 방향을 판정한다 (claude -p, 기사 제목과 본문 앞부분만 전달).
사용: python 10_llm_classify.py <뉴스 폴더> <결과 폴더> [--sample N] [--workers K] [--model M] [--batch B]
결과: <결과 폴더>/labels.jsonl (id, kind, dir, pol). 이미 판정한 기사는 건너뛴다."""
import sys, glob, json, re, subprocess, pathlib, argparse, random, threading, time
from concurrent.futures import ThreadPoolExecutor
ap = argparse.ArgumentParser(); ap.add_argument("raw"); ap.add_argument("out")
ap.add_argument("--sample", type=int, default=0); ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--model", default="haiku"); ap.add_argument("--batch", type=int, default=40); ap.add_argument("--ids", default="")
a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
SYSTEM = """너는 한국 부동산 뉴스 분류기다. 기사마다 제목과 본문 첫머리가 주어진다. 각 기사를 아래 기준으로 판정해 한 줄씩 출력한다.

[종류] 하나만 고른다.
M = 주택 시세·거래 동향: 집값·전셋값·월세의 오르내림, 거래량, 매수 심리, 미분양·입주 물량, 청약 경쟁률 등 주택시장 상황을 전하는 기사 (전망·분석 포함)
P = 정책·규제·세제: 정부·국회·지자체·금융당국의 부동산·주택·대출 관련 대책, 규제, 세금, 제도 변경과 그 논의
L = 대출·금리: 주택담보대출·전세대출·가계대출의 금리, 한도, 잔액, 연체 등 (정책 발표 자체는 P)
A = 분양·홍보: 특정 단지·상가·오피스텔·리조트의 분양 안내, 홍보, 상품 소개, 광고성 기사
E = 기타 부동산: 개발·재건축 사업 진행, 건설사 소식, 상업용 부동산, 토지, 해외 부동산, 부동산 관련 인물·칼럼 등 위에 속하지 않는 부동산 기사
X = 무관: 주택·부동산 시장과 관계없는 기사 (사건·사고, 기업·학자금·농가 대출, 전세기, 정치 공방 등)

[방향] 기사가 전하는 국내 주택 매매·전세의 가격 또는 거래 흐름.
U = 오름·활황 (가격 상승, 거래 증가, 매수세 강화, 과열, 신고가)
D = 내림·위축 (가격 하락, 거래 감소, 매수세 약화, 미분양 증가, 역전세)
B = 혼재 (오름과 내림이 함께 나오거나 지역·유형별로 엇갈림)
N = 해당 없음 (가격·거래 흐름을 말하지 않음). 종류가 A나 X이면 항상 N. 홍보 문구의 '인기', '마감 임박'은 방향으로 보지 않는다.

[정책] 종류가 P일 때 정책의 성격. 그 밖에는 N.
T = 규제 강화·수요 억제 (대출 제한, 세금 강화, 투기 단속, 규제지역 지정)
R = 규제 완화·부양 (대출 완화, 세금 감면, 규제 해제, 거래 활성화)
S = 공급 확대 (신도시, 택지, 공공주택 공급)
N = 그 밖이거나 판단 불가

출력 형식: 기사 번호|종류|방향|정책  (예: 3|M|D|N). 기사 수만큼 줄을 출력하고 다른 말은 쓰지 않는다."""
rows = {}
for f in sorted(glob.glob(a.raw + "/news_*.jsonl")):
    for line in open(f, encoding="utf-8"):
        if line.strip():
            r = json.loads(line); rows.setdefault(r["id"], r)
if a.ids: keep = set(json.load(open(a.ids))); rows = {k: v for k, v in rows.items() if k in keep}
lab = out / "labels.jsonl"; done = set()
if lab.exists(): done = {json.loads(l)["id"] for l in open(lab, encoding="utf-8") if l.strip()}
todo = [r for k, r in rows.items() if k not in done]
if a.sample: random.Random(42).shuffle(todo); todo = todo[:a.sample]
clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()
batches = [todo[i:i + a.batch] for i in range(0, len(todo), a.batch)]
print(f"전체 {len(rows)} | 판정 완료 {len(done)} | 이번 대상 {len(todo)} | 묶음 {len(batches)}", flush=True)
lock = threading.Lock(); stat = {"ok": 0, "fail": 0}; t0 = time.time()
PAT = re.compile(r"^\s*(\d+)\s*\|\s*([MPLAEX])\s*\|\s*([UDBN])\s*\|\s*([TRSN])\s*$")
def run(b):
    prompt = "\n".join(f"[{i+1}] 제목: {clean(r['title'])}\n본문: {clean(r['lead'])[:220]}" for i, r in enumerate(b))
    for attempt in range(3):
        try:
            p = subprocess.run(["claude", "-p", "--model", a.model, "--system-prompt", SYSTEM, "--tools", "", "--strict-mcp-config",
                                "--setting-sources", "", "--no-session-persistence"], input=prompt, capture_output=True, text=True, timeout=300)
            got = {}
            for line in p.stdout.splitlines():
                m = PAT.match(line)
                if m and 1 <= int(m.group(1)) <= len(b): got[int(m.group(1))] = m.groups()[1:]
            if len(got) >= len(b) * 0.9:
                with lock:
                    with open(lab, "a", encoding="utf-8") as f:
                        for i, (k, d, pl) in got.items():
                            if k in "AX": d = "N"
                            f.write(json.dumps({"id": b[i-1]["id"], "kind": k, "dir": d, "pol": pl if k == "P" else "N"}) + "\n")
                    stat["ok"] += len(got)
                    if (stat["ok"] // len(b)) % 25 == 0: print(f"  {stat['ok']}건, {time.time()-t0:.0f}초", flush=True)
                return
            err = (p.stderr or p.stdout)[:200]
        except Exception as e: err = repr(e)[:200]
        time.sleep(20 * (attempt + 1))
    with lock: stat["fail"] += len(b); print("  실패:", err.replace("\n", " "), flush=True)
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(run, batches))
print(f"끝: 성공 {stat['ok']} 실패 {stat['fail']} | {time.time()-t0:.0f}초", flush=True)
