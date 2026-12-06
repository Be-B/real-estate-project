"""District (구) assignment, term_project appendix F primary rule (protocol §3, §13-9).

An article belongs to every district for which
  * the title contains the district's full name (e.g. "송파구"), or
  * the title contains a legal-dong name found in exactly one district (dictionary
    ``seoul_dong_to_gu.csv``), not preceded by a Hangul syllable, longest name first, with the
    ambiguous names matched and then dropped, or
  * a BigKinds location entity equals a district's full name or a dictionary dong name.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from housing_nsi import config
from housing_workbench.districts import DISTRICTS
from housing_workbench.dong_matching import compile_matcher, match_dongs
from housing_workbench.kb_data import GU_CODE, ZONE_OF_GU
from housing_workbench.kb_data import KB_ZONES as ZONES
from housing_workbench.location_matching import entity_names

# DISTRICTS, GU_CODE, ZONES (KB 권역) and ZONE_OF_GU are term_project's own objects
# (housing_workbench.districts / kb_data), imported above and re-exported here.
__all__ = ["DISTRICTS", "GU_CODE", "ZONES", "ZONE_OF_GU", "Matcher", "load_matcher"]
DONG_DICTIONARY = config.SOURCE / "data" / "reference" / "seoul_dong_to_gu.csv"
DONG_AMBIGUOUS = config.SOURCE / "data" / "reference" / "seoul_dong_ambiguous.csv"


class Matcher:
    """Appendix F primary rule built from term_project's own pieces: the dong regex and lookup
    (``dong_matching.compile_matcher``/``match_dongs``, appendix D) and the location-entity names
    (``location_matching.entity_names(..., "primary")``). The district-full-name title check is
    the one in ``news.read_news``."""

    def __init__(self, dictionary: pd.DataFrame, ambiguous=()):
        if dictionary.dong.duplicated().any():
            raise ValueError("법정동 사전에 같은 이름이 두 번 있습니다.")
        if not set(dictionary.gu) <= set(DISTRICTS.values()):
            raise ValueError("법정동 사전의 구 이름이 유효하지 않습니다.")
        self.pattern, self.dong_gu = compile_matcher(dictionary, ambiguous)
        self.entity_gu = entity_names(dictionary, "primary")

    def title(self, title: str) -> set[str]:
        found = {gu for gu in DISTRICTS.values() if gu in title}
        return found | {self.dong_gu[d] for d in match_dongs(title, self.pattern, self.dong_gu)}

    def entities(self, locations: str) -> set[str]:
        names = (e.strip() for e in str(locations or "").split(","))
        return {self.entity_gu[e] for e in names if e in self.entity_gu}

    def assign(self, title: str, locations: str) -> tuple[str, ...]:
        return tuple(sorted(self.title(title) | self.entities(locations)))


def load_matcher(dictionary: Path = DONG_DICTIONARY, ambiguous: Path = DONG_AMBIGUOUS) -> Matcher:
    table = pd.read_csv(dictionary, dtype=str)
    amb = pd.read_csv(ambiguous, dtype=str).dong.tolist() if Path(ambiguous).is_file() else []
    return Matcher(table, amb)
