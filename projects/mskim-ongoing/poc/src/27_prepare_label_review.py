"""뉴스 검수 1차 배포본을 만들거나, 이미 배포한 양식과 재생성 결과를 대조한다."""
import argparse
import hashlib
import json
import random
import tempfile
from pathlib import Path

import pandas as pd


POC = Path(__file__).resolve().parents[1]
ARTICLES = POC / 'data/datasets/news_price/articles.parquet'
LEGACY = POC / 'out/seoul_news/review_sample.csv'
DEFAULT_OUTPUT = POC / 'data/datasets/news_label_review/v1'
DIRECTIONS = ['상승', '하락', '보합', '혼재', '판단유보']
ANSWERS = ['서울관련성', '대상', '시점', '현황방향', '과거방향', '전망방향', '근거구절']
STIMULUS = {'date': '게시일', 'title': '제목', 'excerpt': '발췌문'}
MAIN_COUNTS = {'candidate': 300, 'excluded': 100}
SAMPLE_SEED = 27001
PILOT_SEED = 27002
ORDER_SEEDS = {'A': {'main': 27003, 'pilot': 27004}, 'B': {'main': 27005, 'pilot': 27006}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def draw(ids, count, rng):
    return rng.sample(sorted(ids), count)


def select_articles():
    columns = ['id', 'date', 'ym', 'provider', 'title', 'excerpt', 'rule_relevant',
               'rule_direction', 'rule_outlook']
    articles = pd.read_parquet(ARTICLES, columns=columns).set_index('id')
    require(articles.index.is_unique and articles.index.notna().all(), '기사 ID가 비어 있거나 중복됩니다.')
    months = pd.period_range('2014-01', '2026-11', freq='M').astype(str)
    require(sorted(articles.ym.unique()) == list(months), '기사 모집단 월 범위가 바뀌었습니다.')
    dates = pd.to_datetime(articles.date, format='%Y%m%d', errors='raise')
    require(dates.dt.strftime('%Y-%m').eq(articles.ym).all(), '게시일과 기준월이 다릅니다.')
    candidates = articles[articles.rule_relevant]
    excluded = articles[~articles.rule_relevant]
    sizes = {'candidate': len(candidates), 'excluded': len(excluded)}
    require(sizes == {'candidate': 7769, 'excluded': 37779}, '동결된 층별 모집단 수와 다릅니다.')

    old = pd.read_csv(LEGACY, dtype=str, keep_default_na=False).set_index('id')
    require(old.index.is_unique, '기존 검수표의 기사 ID가 중복됩니다.')
    expected = candidates.sample(MAIN_COUNTS['candidate'], random_state=42)
    require(set(old.index) == set(expected.index), '기존 검수표와 시드 42 후보 표본의 ID가 다릅니다.')
    common = ['date', 'provider', 'title']
    require(old[common].eq(articles.loc[old.index, common]).all().all(), '기존 기사 식별 정보가 다릅니다.')
    main_ids = old.index.tolist() + draw(excluded.index, MAIN_COUNTS['excluded'], random.Random(SAMPLE_SEED))

    # 예비는 본표본을 뽑은 후 남은 기사 중에서 다양한 판단을 연습할 수 있게 뽑는다.
    remaining = articles.drop(main_ids)
    pilot_rng = random.Random(PILOT_SEED)
    pilot_ids = []
    for direction in DIRECTIONS:
        pilot_ids.extend(draw(remaining.index[remaining.rule_direction.eq(direction)], 2, pilot_rng))
    pilot_ids.extend(draw(remaining.index[~remaining.rule_relevant], 5, pilot_rng))
    selected = articles.loc[main_ids + pilot_ids].copy()
    require(len(selected) == selected.index.nunique() == 415, '본검수와 예비의 ID가 겹칩니다.')
    selected['phase'] = ['main'] * len(main_ids) + ['pilot'] * len(pilot_ids)
    selected['stratum'] = selected.rule_relevant.map({True: 'candidate', False: 'excluded'})
    require(selected.loc[main_ids, 'stratum'].value_counts().to_dict() == MAIN_COUNTS, '본검수 층별 수 오류')
    return selected.sort_index(), sizes


def blind_id(reviewer, article_id):
    # 독립된 ID 공간. 표시값에는 원기사 ID, 순번, 선정층 및 자동판정이 들어가지 않는다.
    key = f'news-label-review-v1/{reviewer}/{article_id}'.encode()
    return 'R' + hashlib.sha256(key).hexdigest()[:12].upper()


def write_csv(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, encoding='utf-8-sig', lineterminator='\n')


def build(staged):
    selected, sizes = select_articles()
    mapping = selected[['phase', 'stratum', 'rule_relevant', 'rule_direction', 'rule_outlook']].copy()
    main = mapping.phase.eq('main')
    mapping['population_n'] = mapping.stratum.map(sizes)
    mapping['sample_n'] = mapping.stratum.map(MAIN_COUNTS).where(main).astype('Int64')
    mapping['inclusion_probability'] = mapping.sample_n / mapping.population_n
    mapping['design_weight'] = mapping.population_n / mapping.sample_n

    for reviewer, phase_seeds in ORDER_SEEDS.items():
        key = f'reviewer_{reviewer}_id'
        mapping[key] = [blind_id(reviewer, article_id) for article_id in mapping.index]
        for phase, order_seed in phase_seeds.items():
            ids = selected.index[selected.phase.eq(phase)].tolist()
            random.Random(order_seed).shuffle(ids)
            form = selected.loc[ids, list(STIMULUS)].rename(columns=STIMULUS)
            form['게시일'] = pd.to_datetime(form['게시일'], format='%Y%m%d').dt.strftime('%Y-%m-%d')
            form.insert(0, '검수ID', mapping.loc[ids, key])
            form[ANSWERS] = ''
            path = staged / f'reviewer_{reviewer}' / f'{phase}.csv'
            write_csv(form, path)
            saved = pd.read_csv(path, dtype=str, keep_default_na=False)
            pd.testing.assert_frame_equal(saved, form.reset_index(drop=True), check_dtype=False)
            require(saved.columns.tolist() == ['검수ID', *STIMULUS.values(), *ANSWERS], '블라인드 열 오류')
            mapping.loc[ids, f'reviewer_{reviewer}_row'] = range(1, len(ids) + 1)
        mapping[f'reviewer_{reviewer}_row'] = mapping[f'reviewer_{reviewer}_row'].astype(int)

    ids = pd.concat([mapping.reviewer_A_id, mapping.reviewer_B_id], ignore_index=True)
    require(ids.nunique() == 830, '검수자 또는 단계 간 검수 ID가 겹칩니다.')
    for phase, rows in mapping.groupby('phase'):
        require(not rows.reviewer_A_row.equals(rows.reviewer_B_row), f'{phase} 양식 순서가 같습니다.')

    admin = staged / 'admin'
    write_csv(mapping.rename_axis('article_id').reset_index(), admin / 'mapping.csv')
    manifest = {
        'release': 'v1',
        'population_months': ['2014-01', '2026-11'],
        'population_n': sizes,
        'main_n': MAIN_COUNTS,
        'pilot_n': 15,
        'seeds': {'legacy_candidates': 42, 'excluded': SAMPLE_SEED, 'pilot': PILOT_SEED, 'order': ORDER_SEEDS},
        'input_sha256': {p.relative_to(POC).as_posix(): sha256(p) for p in (ARTICLES, LEGACY)},
        'csv_sha256': {p.relative_to(staged).as_posix(): sha256(p) for p in sorted(staged.rglob('*.csv'))},
    }
    (admin / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_OUTPUT, help='v1 배포 디렉터리 또는 새 재현 디렉터리')
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as work:
        staged = Path(work) / 'release'
        build(staged)
        if out.exists() and not (out.is_dir() and not any(out.iterdir())):
            for reviewer in ORDER_SEEDS:
                directory = out / f'reviewer_{reviewer}'
                if directory.is_dir() and {p.name for p in directory.iterdir()} - {'main.csv', 'pilot.csv'}:
                    raise SystemExit(f'기존 파일을 보존했습니다. 배포 폴더에 추가 파일이 있습니다: {directory}')
            for source in sorted(p for p in staged.rglob('*') if p.is_file()):
                destination = out / source.relative_to(staged)
                if not destination.is_file() or sha256(source) != sha256(destination):
                    raise SystemExit(f'기존 배포본을 보존했습니다. 차이: {destination}\n'
                                     '재현 복사본은 별도의 새 경로에 생성하세요.')
            print('기존 배포본과 재생성 파일의 SHA-256 일치')
        else:
            staged.rename(out)
            print(f'배포본 생성: {out}')
    print('본검수 300 + 100, 예비 15, 고유 기사 415, 두 검수자의 고유 검수 ID 830')


if __name__ == '__main__':
    main()
