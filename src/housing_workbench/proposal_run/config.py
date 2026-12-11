"""고정 설정: docs/proposal-run-plan.md(2026-12-11, 실행 전 고정)과 기획안 §5의 값."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

SEED = 42
HORIZON = 24
REPORTING_LAG = 1
PANEL_START, PANEL_END = "201401", "202610"
NEWS_START, NEWS_END = "20140101", "20261031"
TEST_START, TEST_END = "2022-01", "2024-10"
ROLLING_FOLDS, ROLLING_MONTHS = 5, 6
YOUTUBE_HORIZONS = (6, 12)
YOUTUBE_ORIGIN_START = "2020-01"
YOUTUBE_TEST_START = "2023-07"
NEWS_COVERAGE_MIN = 0.8

HISTORY_DIR = ROOT / "data/raw/seoul-history-201401-202610"
RATES_PATH = ROOT / "data/raw/ecos-base-rate/201401-202610-20261126T062056390886Z.json"
NEWS_DIR = ROOT / "data/raw/bigkinds"
NEWS_PIPELINE = ROOT / "scripts/news_pipeline.py"
YOUTUBE_DIR = ROOT / "data/processed/youtube-sentiment-v1"
POLICY_PATH = ROOT / "data/reference/policy_events.csv"
V1_PANEL = ROOT / "artifacts/seoul-full-news-v1-panel/district_month.csv"
V1_PUBLIC = ROOT / "public_artifacts/current"

# Variables of proposal §3.2 that are not public opinion (기준 = "여론 없음").
PRICE_COLUMNS = ["price_per_m2", "bldg_age", "jeonse_ratio", "ret_6m", "ret_12m", "trade_cnt"]
RATE_COLUMNS = ["base_rate", "rate_chg"]
NEWS_COLUMNS = ["news_tone", "news_count"]
YOUTUBE_COLUMNS = ["yt_tone", "yt_comment_count", "yt_available"]
GROUP_LABELS = {
    "baseline": "단순 규칙",
    "B0": "기준(여론 없음)",
    "B1": "+뉴스",
    "B2": "+뉴스·토픽",
    "Y1": "+뉴스·유튜브",
}

# (slug, 기승전결, title, proposal section). Order is the plan's table order.
STAGES = [
    ("00_problem", "기", "문제", "§2"),
    ("01_data", "승", "수집·결합", "§3.1"),
    ("02_quality", "승", "품질·전처리", "§3.3"),
    ("03_eda", "승", "탐색 분석", "§4.1 ②"),
    ("04_features", "승", "변수", "§3.2, §4.2 ⑦"),
    ("05_text", "승", "텍스트", "§4.2 ⑨"),
    ("06_rq1", "전", "RQ1", "§4.1 ③"),
    ("07_clusters", "전", "군집", "§4.1 ⑥, §5"),
    ("08_linear", "전", "선형 기준", "§4.1 ④"),
    ("09_trees", "전", "트리·앙상블", "§4.1 ⑤, §4.2"),
    ("10_rq2", "전", "RQ2", "§2.3, §5"),
    ("11_rq3_segments", "전", "RQ3·세그먼트", "§2.3, §5.1"),
    ("12_decision", "결", "KPI·제안", "§2.4, §6"),
]
ACTS = {
    "기": "기 — 문제",
    "승": "승 — 자료와 준비",
    "전": "전 — 검정과 모델",
    "결": "결 — 판단과 제안",
}
