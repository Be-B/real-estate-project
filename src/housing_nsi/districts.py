"""District (구) assignment, term_project appendix F primary rule (protocol §3, §13-9).

An article belongs to every district for which
  * the title contains the district's full name (e.g. "송파구"), or
  * the title contains a legal-dong name found in exactly one district (dictionary
    ``seoul_dong_to_gu.csv``), not preceded by a Hangul syllable, longest name first, with the
    ambiguous names matched and then dropped, or
  * a BigKinds location entity equals a district's full name or a dictionary dong name.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from housing_nsi import config

DISTRICTS = {
    "11110": "종로구", "11140": "중구", "11170": "용산구", "11200": "성동구", "11215": "광진구",
    "11230": "동대문구", "11260": "중랑구", "11290": "성북구", "11305": "강북구",
    "11320": "도봉구", "11350": "노원구", "11380": "은평구", "11410": "서대문구",
    "11440": "마포구", "11470": "양천구", "11500": "강서구", "11530": "구로구",
    "11545": "금천구", "11560": "영등포구", "11590": "동작구", "11620": "관악구",
    "11650": "서초구", "11680": "강남구", "11710": "송파구", "11740": "강동구",
}  # fmt: skip
GU_CODE = {name: code for code, name in DISTRICTS.items()}
# KB zones (term_project kb_data.KB_ZONES).
ZONES = {
    "강북14개구": ("강북구", "광진구", "노원구", "도봉구", "동대문구", "마포구", "서대문구",
                  "성동구", "성북구", "용산구", "은평구", "종로구", "중구", "중랑구"),
    "강남11개구": ("강남구", "강동구", "강서구", "관악구", "구로구", "금천구", "동작구",
                  "서초구", "송파구", "양천구", "영등포구"),
}  # fmt: skip
ZONE_OF_GU = {gu: zone for zone, members in ZONES.items() for gu in members}
DONG_DICTIONARY = config.SOURCE / "data" / "reference" / "seoul_dong_to_gu.csv"
DONG_AMBIGUOUS = config.SOURCE / "data" / "reference" / "seoul_dong_ambiguous.csv"
_LEFT_BOUNDARY = r"(?<![가-힣])"


class Matcher:
    def __init__(self, dictionary: pd.DataFrame, ambiguous=()):
        if dictionary.dong.duplicated().any():
            raise ValueError("법정동 사전에 같은 이름이 두 번 있습니다.")
        if not set(dictionary.gu) <= set(DISTRICTS.values()):
            raise ValueError("법정동 사전의 구 이름이 유효하지 않습니다.")
        names = sorted({*dictionary.dong, *ambiguous}, key=lambda n: (-len(n), n))
        self.pattern = re.compile(_LEFT_BOUNDARY + "(?:" + "|".join(map(re.escape, names)) + ")")
        self.dong_gu = dict(zip(dictionary.dong, dictionary.gu, strict=True))
        self.entity_gu = {gu: gu for gu in DISTRICTS.values()} | self.dong_gu

    def title(self, title: str) -> set[str]:
        found = {gu for gu in DISTRICTS.values() if gu in title}
        dongs = {m.group(0) for m in self.pattern.finditer(title)} & set(self.dong_gu)
        return found | {self.dong_gu[d] for d in dongs}

    def entities(self, locations: str) -> set[str]:
        names = (e.strip() for e in str(locations or "").split(","))
        return {self.entity_gu[e] for e in names if e in self.entity_gu}

    def assign(self, title: str, locations: str) -> tuple[str, ...]:
        return tuple(sorted(self.title(title) | self.entities(locations)))


def load_matcher(dictionary: Path = DONG_DICTIONARY, ambiguous: Path = DONG_AMBIGUOUS) -> Matcher:
    table = pd.read_csv(dictionary, dtype=str)
    amb = pd.read_csv(ambiguous, dtype=str).dong.tolist() if Path(ambiguous).is_file() else []
    return Matcher(table, amb)
