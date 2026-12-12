"""기사 제목과 발췌문에서 기사 내용이 아닌 부분을 떼어 메타데이터로 옮긴다.

떼어 내는 것: 바이라인([매체=기자], 매체 기자 =), 기자 이름과 이메일, 사진·자료 출처, 방송 원고 표지([앵커], [기자]),
발췌 끝의 잘림 표시(..), 제목의 상태 표지([단독], [속보])와 한 매체만 쓰는 코너 이름([부동산360]).

원칙은 발췌다. 원문에서 구간을 지우기만 하고 남는 글자는 그대로 둔다. 요약하거나 고쳐 쓰지 않는다.
확실하지 않으면 지우지 않는다. 사진 설명 문장과 부제는 본문과 경계를 규칙으로 가를 수 없어서 남긴다(출처 표기만 뗀다).
한 번만 나온 제목 말머리, 글 끝의 "○○ 기자"처럼 본문일 수 있는 것도 남긴다.
실행이 끝날 때 모든 기사에 대해 "정제한 글이 원문에서 삭제만으로 만들어졌는가"를 검사하고, 아니면 멈춘다.

실행: poc/.venv/bin/python -I poc/src/50_clean_article_text.py [--show 5]
결과: poc/data/datasets/article_clean/clean.parquet (기사 단위. 제목·발췌문·기자 이름이 들어 있으므로 git에 올리지 않는다)
      poc/out/article_clean/summary.csv (규칙별 적용 건수. 기사 글은 없다)
"""
import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'data/datasets/news_price/articles.parquet'
OUT_DATA = ROOT/'data/datasets/article_clean'
OUT_SUMMARY = ROOT/'out/article_clean'

OUTLET = (r'(?:e?대한경제|이데일리(?:TV|N)?|머니투데이(?:방송)?|아시아경제|헤럴드\s?경제|헤럴드생생뉴스|이투데이|파이낸셜뉴스|매일경제|한국경제|'
          r'서울경제(?:TV)?|아주경제|아시아투데이|세계일보|동아일보|중앙일보|경향신문|서울신문|조선일보|한국일보|국민일보|문화일보|'
          r'한겨레|내일신문|메트로경제|메트로신문|연합뉴스|뉴시스|뉴스1|MBN|한국스포츠경제|쿠키뉴스)')
ROLE = r'(?:선임기자|인턴기자|객원기자|수습기자|전문기자|디자인기자|기자|특파원|PD)'
NAME = r'[가-힣]{2,4}'
EMAIL = r'[\w.\-+]+@[\w\-]+(?:\.[\w\-]+)+'
HANDLE = r'[\w.\-+]+@(?![\w\-])'                      # 도메인이 잘린 이메일 (아이디@)
PARTIAL_EMAIL = r'[\w.\-+]+@[\w.\-]*'                  # 도메인이 일부만 남은 이메일. 기자 이름 뒤나 글 끝에서만 쓴다
REPORTER = NAME + r'\s?' + ROLE
OPEN, CLOSE = r'[\[【〔［]', r'[\]】〕］]'
INNER = r'[^\]】〕］]{1,40}'
CREDIT_LABEL = r'(?:사진|이미지|그래픽디자인|그래픽|일러스트|삽화|디자인|자료|출처|영상|제공)\s?(?:제공|출처)?\s?[=:]'
PHOTO_LABEL = r'(?:사진|이미지|그래픽|일러스트|삽화)\s?(?:제공)?\s?='          # 괄호 없이 쓰인 출처는 이 꼴만 지운다
BROADCAST = r'(?:앵커멘트|앵커|기자|리포트|인터뷰|녹취|스탠딩|현장음)'
DESK = (r'(?:[가-힣A-Za-z\-]{0,8}(?:뉴스|미디어|온라인|디지털|이슈|속보|비즈니스|콘텐츠)[가-힣A-Za-z]{0,6}(?:팀|부|섹션|본부)|'
        r'(?:증권|산업|경제|부동산|건설부동산|사회|정치|국제|금융|편집|생활경제|유통)부)')
EXCERPT_STATUS = {'사진기사', '포토', '사진', '영상', '그래픽', '표', '속보', '단독', '종합'}
CORNER = r'(?:the300|the L|MT리포트)'                   # 머니투데이가 본문 앞에 붙이는 코너 이름
TITLE_WORD = r'(?:대표|소장|회장|원장|교수|위원|세무사|변호사|회계사|감정평가사|칼럼니스트|칼럼리스트|애널리스트|연구원|센터장|팀장|이사)'
TITLE_STATUS = {'단독', '속보', '종합', '상보', '포토', '사진', '영상', '그래픽', '표', '사설', '기고', '칼럼', '시론', '기자수첩',
                '취재수첩', '르포', '인터뷰', '인사', '부고', '특징주'}
TITLE_STATUS_RE = re.compile(r'(?:종합\s?)?\d보')
CORNER_MIN_COUNT, CORNER_MIN_SHARE = 5, 0.8        # 이만큼 되풀이되고 한 매체에 몰린 제목 말머리는 코너 이름으로 본다

BYLINE_INNER = re.compile(r'^\s?(?:[가-힣]{2,6}\s?=\s?)?' + OUTLET + r'|' + ROLE + r'\s?/?\s?$|=\s?' + OUTLET + r'\s?$')
WIRE = r'(?:연합뉴스|뉴시스|뉴스1)(?:\s?제공)?'                 # 사진 설명 끝에 괄호 없이 붙는 통신사 이름


def is_byline(inner):
    return bool(BYLINE_INNER.search(inner))


class Cut:
    """글에서 구간을 지우고 무엇을 지웠는지 적어 둔다. 지운 자리는 빈칸 하나로 둔다."""

    def __init__(self, text):
        self.text = text or ''
        self.removed = []

    def drop(self, pattern, kind, cond=None, count=0):
        def repl(m):
            if cond is not None and not cond(m):
                return m.group(0)
            self.removed.append((kind, m.group(0).strip()))
            return ' '
        before = len(self.removed)
        self.text = re.sub(pattern, repl, self.text, count=count)
        return len(self.removed) - before      # 조건에 걸려 그대로 둔 것은 세지 않는다


def clean_excerpt(text, sources):
    c = Cut(text)
    # 0) 머니투데이의 [[the300]부제] 는 겉 괄호와 코너 이름만 떼고 부제는 남긴다. [the300], [[the300]] 은 통째로 뗀다.
    def unwrap(m):
        c.removed.append(('marker', '[' + m.group(1) + ']'))
        return ' ' + m.group(2) + ' '
    c.text = re.sub(r'\[\[(' + CORNER + r')\]\s?([^\[\]]*)\]', unwrap, c.text)
    c.drop(r'\[\s?' + CORNER + r'\s?\]', 'marker')
    # 1) 바이라인 바로 앞에 붙은 괄호는 사진 출처다. 예: [금융위원회] [헤럴드경제=○○○ 기자]
    c.drop(OPEN + r'(' + INNER + r')' + CLOSE + r'(?=\s*' + OPEN + r'(' + INNER + r')' + CLOSE + r')', 'credit',
           lambda m: is_byline(m.group(2)) and not is_byline(m.group(1)))
    c.drop(r'(?<=[\s.])/?\s?' + WIRE + r'(?=\s*' + OPEN + r'(' + INNER + r')' + CLOSE + r')', 'credit', lambda m: is_byline(m.group(1)))
    # 2) 맨 앞에 이어 붙은 바이라인·출처·표지를 차례로 뗀다.
    place = r'(?:\s?\([가-힣]{2,5}\))?'                                     # 기자(세종)
    lead = [
        (r'^\s*' + OPEN + r'\s?' + CREDIT_LABEL + r'[^\]】〕]{0,30}' + CLOSE, 'credit', None),
        (r'^\s*\(\s?' + CREDIT_LABEL + r'[^)]{0,30}\)', 'credit', None),
        (r'^\s*' + OPEN + r'(' + INNER + r')' + CLOSE, 'byline', lambda m: is_byline(m.group(1))),
        (r'^\s*' + OPEN + r'\s?' + BROADCAST + r'\s?' + CLOSE, 'marker', None),
        (r'^\s*' + OPEN + r'\s?(' + INNER + r')\s?' + CLOSE, 'marker', lambda m: m.group(1).strip() in EXCERPT_STATUS),
        (r'^\s*' + OPEN + r'\s?' + DESK + r'\s?' + CLOSE, 'byline', None),
        (r'^\s*' + OPEN + r'\s?' + NAME + r'\s[^\]】〕］]{2,25}' + TITLE_WORD + r'\s?' + CLOSE, 'byline', None),              # [이름 소속 직함] 외부 필자
        (r'^\s*\(\s?[가-힣]{2,6}\s?=\s?' + OUTLET + r'\s?\)', 'byline', None),                                  # (서울=뉴스1)
        (r'^\s*(?:[가-힣]{2,6}\s?[/=]{1,2}\s?)?' + OUTLET + r'\s+(?:' + NAME + r'\s?[·,]\s?)*' + NAME + r'(?:\s[가-힣]{2,5})?\s?' + ROLE
         + place + r'(?:\s?=|(?=\s))', 'byline', None),                                                       # 매체 기자 =
        (r'^\s*(?:' + REPORTER + r'\s?[,·]\s?)*' + REPORTER + place + r'\s?=', 'byline', None),                 # 기자 =
        (r'^\s*[가-힣]{2,4}\s?=\s?' + REPORTER + r'(?=\s)', 'byline', None),                                      # 도시=기자
        (r'^\s*(?:[가-힣A-Za-z]{2,8}\s)?(?:' + NAME + r'\s?)?' + ROLE + r'\s?\(\s?' + EMAIL + r'\s?\)', 'byline', None),  # 기자(메일)
    ]
    progressed = True
    while progressed:
        progressed = any(c.drop(p, kind, cond, count=1) for p, kind, cond in lead)
    # 3) 글 어디에 있든 메타데이터인 것
    c.drop(OPEN + r'\s?' + CREDIT_LABEL + r'[^\]】〕]{0,30}' + CLOSE, 'credit')
    c.drop(r'\(\s?' + CREDIT_LABEL + r'[^)]{0,30}\)', 'credit')
    c.drop(OPEN + r'[^\]】〕]{1,25}\s?제공\s?' + CLOSE, 'credit')                                             # [○○건설 제공]
    c.drop(OPEN + r'(' + INNER + r')' + CLOSE + r'(?:\s*' + REPORTER + r'\s?=)?', 'byline', lambda m: is_byline(m.group(1)))
    c.drop(r'\(\s?[가-힣]{2,6}\s?=\s?' + OUTLET + r'\s?\)(?:\s*' + REPORTER + r'\s?=)?', 'byline')
    c.drop(OPEN + r'\s?' + BROADCAST + r'\s?' + CLOSE, 'marker')
    c.drop(OPEN + r'[^\]】〕］@]{0,30}@[^\]】〕］]{0,30}' + CLOSE, 'byline')                                    # [이름 메일]
    # 괄호 없는 사진 출처: 출처 이름은 (괄호 안에서 확인된) 출처 목록에 있을 때만 함께 지운다. 본문에 붙어 있을 수 있어서다.
    reporter_source = REPORTER + r'(?:\s?(?:' + EMAIL + r'|' + HANDLE + r'))?'
    known = r'(?:' + '|'.join(sources) + r')(?:\s?(?:제공|DB))?' if sources else r'(?!)'
    c.drop(r'/?\s?' + PHOTO_LABEL + r'\s?(?:' + reporter_source + r'|' + known + r')?', 'credit')
    c.drop(r'(?:(?<=\s)|^)' + REPORTER + place + r'\s?=(?=\s|$)', 'byline')                                    # 글 중간의 "기자 ="
    # 이메일과 그 앞의 기자 이름. 아이디만 남은 조각은 기자 이름 뒤에 있을 때만 지운다.
    c.drop(r'(?:' + REPORTER + r'\s?/?\s?)?[\(<]?\s?' + EMAIL + r'\s?[\)>]?', 'byline')
    c.drop(REPORTER + r'\s?/?\s?[\(<]?\s?' + PARTIAL_EMAIL + r'\s?[\)>]?', 'byline')
    # 4) 발췌 끝의 잘림 표시, 잘린 이메일
    c.drop(r'(?<!\.)\.\.\s*$', 'truncation')
    c.drop(r'(?:' + OPEN + r'\s?)?(?:' + REPORTER + r'\s?/?\s?)?[\(<]?\s?' + PARTIAL_EMAIL + r'\s*$', 'byline')
    c.text = re.sub(r'\s+', ' ', re.sub(r'^[\s=\]】〕］/]+', '', c.text)).strip()
    return c


def clean_title(text, corners):
    c = Cut(text)

    def is_tag(m):
        tag = m.group(1).strip()
        return tag in TITLE_STATUS or bool(TITLE_STATUS_RE.fullmatch(tag)) or tag in corners
    c.drop(r'[\[【〔<]([^\]】〕>]{1,30})[\]】〕>]', 'title_tag', is_tag)
    c.drop(r'\(((?:종합\s?)?\d보|종합|상보|속보)\)', 'title_tag')
    c.text = re.sub(r'\s+', ' ', c.text).strip()
    if not c.text:                       # 말머리뿐인 제목은 손대지 않는다
        c = Cut(re.sub(r'\s+', ' ', text or '').strip())
    return c


def compact(s):
    return re.sub(r'\s+', '', s or '')


def deleted_only(original, cleaned):
    """cleaned의 글자가 original 안에 같은 순서로 모두 있는가 (빈칸은 무시). 삭제만 했다면 참이다."""
    it = iter(compact(original))
    return all(ch in it for ch in compact(cleaned))


def corner_tags(news):
    count, by = Counter(), defaultdict(Counter)
    for title, provider in zip(news.title.fillna(''), news.provider):
        for m in re.finditer(r'[\[【〔<]([^\]】〕>]{1,30})[\]】〕>]', title):
            tag = m.group(1).strip()
            count[tag] += 1
            by[tag][provider] += 1
    return {t for t, n in count.items() if n >= CORNER_MIN_COUNT and by[t].most_common(1)[0][1]/n >= CORNER_MIN_SHARE}


def credit_sources(news):
    """괄호 안에 적힌 출처에서 출처 이름 목록을 만든다. 두 번 이상 나온 이름만 쓴다."""
    seen = Counter()
    pattern = re.compile(r'[\[\(【〔]\s?' + PHOTO_LABEL + r'\s?([^\]\)】〕]{1,20})[\]\)】〕]')
    for text in news.excerpt.fillna(''):
        for m in pattern.finditer(text):
            name = re.sub(r'\s?(?:제공|DB)\s*$', '', m.group(1)).strip()
            if re.fullmatch(r'[가-힣A-Za-z0-9·&]{2,15}', name):
                seen[name] += 1
    return sorted((re.escape(n) for n, k in seen.items() if k >= 2), key=len, reverse=True)


def join(removed, kind):
    return ' | '.join(text for k, text in removed if k == kind)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--show', type=int, default=0, help='정제 전후 예시를 이만큼 보여 준다 (기자 이름은 가린다)')
    args = parser.parse_args()
    news = pd.read_parquet(SOURCE, columns=['id', 'ym', 'provider', 'title', 'excerpt'])
    corners, sources = corner_tags(news), credit_sources(news)
    rows = []
    for r in news.itertuples():
        t, e = clean_title(r.title, corners), clean_excerpt(r.excerpt, sources)
        assert deleted_only(r.title, t.text) and deleted_only(r.excerpt, e.text), f'삭제 이외의 변경: {r.id}'
        assert t.text, f'제목이 비었다: {r.id}'
        meta = ' '.join(text for k, text in e.removed if k in ('byline', 'credit'))
        rows.append(dict(
            id=r.id, title_clean=t.text, excerpt_clean=e.text, title_tags=join(t.removed, 'title_tag'),
            byline=join(e.removed, 'byline'), reporter=' | '.join(dict.fromkeys(re.findall(r'(' + NAME + r')\s?' + ROLE, join(e.removed, 'byline') + ' ' + join(e.removed, 'credit')))),
            byline_outlet=' | '.join(dict.fromkeys(re.findall(OUTLET, join(e.removed, 'byline')))),
            email=' | '.join(dict.fromkeys(re.findall(EMAIL, meta))), credit=join(e.removed, 'credit'),
            marker=join(e.removed, 'marker'), removed=json.dumps(t.removed + e.removed, ensure_ascii=False),
            title_removed_chars=len(compact(r.title)) - len(compact(t.text)), excerpt_removed_chars=len(compact(r.excerpt)) - len(compact(e.text)),
        ))
    clean = pd.DataFrame(rows)
    OUT_DATA.mkdir(parents=True, exist_ok=True)
    OUT_SUMMARY.mkdir(parents=True, exist_ok=True)
    clean.to_parquet(OUT_DATA/'clean.parquet', index=False)

    recent = news.ym.to_numpy() >= '2026-01'
    label = {'byline': '바이라인·기자·이메일', 'credit': '사진·자료 출처', 'marker': '방송·사진·코너 표지',
             'truncation': '끝의 잘림 표시(..)', 'title_tag': '제목 말머리'}
    has = {k: clean.removed.str.contains(f'["{k}"', regex=False).to_numpy() for k in label}
    summary = pd.DataFrame([dict(kind=k, 내용=label[k], 전체_건수=int(has[k].sum()), 전체_비율=round(has[k].mean(), 4),
                                 건수_2026=int(has[k][recent].sum()), 비율_2026=round(has[k][recent].mean(), 4)) for k in label])
    summary.to_csv(OUT_SUMMARY/'summary.csv', index=False)
    print(summary.drop(columns='kind').to_string(index=False))
    left = clean.excerpt_clean
    print(f'\n기사 {len(clean)}건 | 코너 이름으로 본 제목 말머리 {len(corners)}종 | 출처 이름 {len(sources)}종')
    print(f'발췌문에서 지운 글자 수: 평균 {clean.excerpt_removed_chars.mean():.1f}, 2026년 평균 {clean.excerpt_removed_chars[recent].mean():.1f}, 최대 {clean.excerpt_removed_chars.max()}')
    print(f'남은 발췌문 길이: 중앙값 {int(left.str.len().median())}, 30자 미만 {int((left.str.len() < 30).sum())}건')
    print('정제 뒤에도 남은 것(전체): 앞 25자 안의 "기자" %d건, 이메일 %d건, "사진=" %d건' % (
        left.str.slice(0, 25).str.contains(NAME + r'\s?' + ROLE).sum(), left.str.contains('@').sum(), left.str.contains(PHOTO_LABEL).sum()))
    print('삭제만 했는지 검사: 제목·발췌문 모두 통과')
    if args.show:
        hide = lambda s: re.sub(NAME + r'(?=\s?' + ROLE + ')', '○○○', re.sub(EMAIL + '|' + HANDLE, '<메일>', s))
        changed = news[recent & ((clean.excerpt_removed_chars > 2) | (clean.title_removed_chars > 0)).to_numpy()]
        for r in changed.sample(min(args.show, len(changed)), random_state=7).itertuples():
            row = clean.loc[r.Index]
            print(f'\n[{r.provider}] 제목 전: {r.title}\n          제목 후: {row.title_clean}')
            print(f'          본문 전: {hide(r.excerpt)[:110]}\n          본문 후: {row.excerpt_clean[:110]}')


if __name__ == '__main__':
    main()
