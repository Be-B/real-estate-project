"""LLM annotator: prompt variants A–D, request bodies and output parsing (protocol §4.3).

The prompt text is read from ``prompts/annotate-v1.md`` (its fenced blocks, in order) so the
document stays the single source of truth; the few-shot examples come from
``prompts/examples-v1.json`` (synthetic, protocol §4.3 amendment of 2026-12-04). Nothing here
calls the API — see ``llm.py``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from housing_nsi.config import REPO

MODEL = "claude-sonnet-5-5"
PROMPT_FILE = REPO / "prompts" / "annotate-v1.md"
EXAMPLES_FILE = REPO / "prompts" / "examples-v1.json"
VARIANTS = ("A", "B", "C", "D")
SIMILAR_EXAMPLES = 6
MAX_TOKENS = 256  # the JSON label is ~30 tokens; thinking is off (between_tools)
RELEVANCE = ("포함", "제외")
TIME = ("현재", "미래", "현재+미래")
SENTIMENT = ("긍정", "중립", "부정")
_D_EXAMPLE_NOTE = "예시는 기사마다 사용자 메시지의 [유사 예시]에 함께 제공됩니다."


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    excerpt: str


@cache
def prompt_blocks(path: Path = PROMPT_FILE) -> dict[str, str]:
    """The five fenced blocks of the prompt document, in document order."""
    blocks = re.findall(r"```(?:json)?\n(.*?)```", path.read_text(encoding="utf-8"), re.S)
    if len(blocks) < 5:
        raise ValueError(f"{path}: expected 5 fenced blocks, found {len(blocks)}")
    names = ["system_table", "example_format", "questions", "user", "schema"]
    return {name: block.rstrip("\n") for name, block in zip(names, blocks, strict=False)}


@cache
def examples() -> dict[str, list[dict]]:
    data = json.loads(EXAMPLES_FILE.read_text(encoding="utf-8"))
    return {"set1": data["set1"], "set2": data["set2"]}


def output_schema() -> dict:
    """The document's schema, with each nullable enum (``type: [string, null]`` + enum incl. null,
    which structured outputs reject) rewritten as the equivalent
    ``anyOf: [{string enum}, {null}]``."""
    schema = json.loads(prompt_blocks()["schema"])
    for name, prop in schema["properties"].items():
        if isinstance(prop.get("type"), list) and "null" in prop["type"]:
            values = [v for v in prop["enum"] if v is not None]
            schema["properties"][name] = {"anyOf": [{"type": "string", "enum": values},
                                                    {"type": "null"}]}  # fmt: skip
    return schema


def format_label(label: dict) -> str:
    return json.dumps({k: label[k] for k in ("relevance", "time", "sentiment")}, ensure_ascii=False)


def format_example(example: dict) -> str:
    return (
        f"<기사> 제목: {example['title']}  본문: {example['excerpt']} </기사>\n"
        f"→ {format_label(example['label'])}"
    )


def system_prompt(variant: str) -> str:
    """A/C: table-form guideline + example set 1/2. B: question form + set 1. D: question form,
    examples go into the user turn (per item, not cacheable)."""
    blocks = prompt_blocks()
    text = blocks["system_table"]
    if variant in ("B", "D"):
        marker = "출력은 지정된 JSON 형식만 씁니다."
        if marker not in text:
            raise ValueError("prompt document changed: output instruction not found")
        text = text.replace(marker, blocks["questions"] + "\n\n" + marker)
    if variant in ("A", "B"):
        shots = "\n\n".join(format_example(e) for e in examples()["set1"])
    elif variant == "C":
        shots = "\n\n".join(format_example(e) for e in examples()["set2"])
    elif variant == "D":
        shots = _D_EXAMPLE_NOTE
    else:
        raise ValueError(variant)
    return text.replace("{examples}", shots)


def article_message(item: Item) -> str:
    return prompt_blocks()["user"].replace("{title}", item.title).replace("{excerpt}", item.excerpt)


class SimilarExamples:
    """Variant D: top-k pooled examples by character 2–4-gram TF-IDF cosine similarity."""

    def __init__(self, k: int = SIMILAR_EXAMPLES):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.pool = examples()["set1"] + examples()["set2"]
        self.k = k
        self.vectorizer = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
        self.matrix = self.vectorizer.fit_transform(
            [f"{e['title']} {e['excerpt']}" for e in self.pool]
        )

    def top(self, item: Item) -> list[dict]:
        import numpy as np

        query = self.vectorizer.transform([f"{item.title} {item.excerpt}"])
        scores = (self.matrix @ query.T).toarray().ravel()
        order = np.lexsort((np.arange(len(scores)), -scores))  # ties: pool order
        return [self.pool[i] for i in order[: self.k]]


def user_message(item: Item, variant: str, similar: SimilarExamples | None = None) -> str:
    body = article_message(item)
    if variant != "D":
        return body
    if similar is None:
        raise ValueError("variant D needs SimilarExamples")
    shots = "\n\n".join(format_example(e) for e in similar.top(item))
    return f"[유사 예시]\n{shots}\n\n{body}"


def request_params(item: Item, variant: str, similar: SimilarExamples | None = None) -> dict:
    """Messages API body for one (item, variant). The system prompt is cached for 1 hour."""
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "system": [
            {
                "type": "text",
                "text": system_prompt(variant),
                "cache_control": {"type": "ephemeral", "ttl": "1h"},
            }
        ],  # fmt: skip
        "messages": [{"role": "user", "content": user_message(item, variant, similar)}],
        "thinking": {"type": "between_tools"},
        "output_config": {
            "effort": "low",
            "format": {"type": "json_schema", "schema": output_schema()},
        },  # fmt: skip
    }


def custom_id(item_id: str, variant: str) -> str:
    return f"{item_id}-{variant}"


def split_custom_id(value: str) -> tuple[str, str]:
    item_id, variant = value.rsplit("-", 1)
    return item_id, variant


def parse_label(text: str | None) -> tuple[dict | None, str | None]:
    """(label, error). Enforces the enums and the 제외 ⇔ null consistency (prompt post-check)."""
    if not text:
        return None, "empty"
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None, "json"
    if not isinstance(data, dict):
        return None, "json"
    rel, tim, sen = data.get("relevance"), data.get("time"), data.get("sentiment")
    if rel not in RELEVANCE:
        return None, "relevance"
    if rel == "제외":
        if tim is not None or sen is not None:
            return None, "excluded_with_labels"
    else:
        if tim not in TIME or sen not in SENTIMENT:
            return None, "included_missing_labels"
    return {"relevance": rel, "time": tim, "sentiment": sen}, None
