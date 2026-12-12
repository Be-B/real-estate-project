#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["markdown-it-py==4.0.0", "weasyprint==70.0"]
# ///
"""종합분석보고서 Markdown과 기존 분석 그림을 A4 PDF로 조판한다.

프로젝트 루트에서 실행 (macOS/Linux, Pango·Fontconfig 및 한글 글꼴 필요):
  poc/.venv/bin/python poc/src/31_render_research_report.py
  uv run --script poc/src/31_render_research_report.py -i 문서.md -o 검토본.pdf

macOS에서 uv의 Python이 Homebrew의 libgobject를 찾지 못하면 다음과 같이 실행한다.
  DYLD_FALLBACK_LIBRARY_PATH="$(brew --prefix)/lib" uv run --script poc/src/31_render_research_report.py

기본 입력은 poc/report의 종합분석보고서이며 기본 출력은 원고 옆의
*.preview.pdf다. 기존 그림·표·링크를 읽으므로 분석 결과를 먼저 준비한다.
원고의 <div style="break-before: page"></div>에서 새 쪽을 시작한다.
PDF는 원고 폴더에 배치해 배포한다. 빌드 출력 폴더가 어디든 PDF의
자료 링크는 원고 기준 상대 주소를 유지하므로 주변 폴더 구조도 함께 보존한다.
"""

import argparse
import html
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from markdown_it import MarkdownIt
from weasyprint import HTML


REPORT_DIR = Path(__file__).resolve().parents[1] / "report"
DEFAULT_INPUT = REPORT_DIR / "4조_서울아파트_가격방향_예측_종합분석보고서.md"
KOREAN_FAMILIES = ("Noto Sans CJK KR", "Noto Sans KR", "Apple SD Gothic Neo",
                   "Malgun Gothic", "NanumGothic", "KoPubWorldDotum")

PRINT_CSS = """
@page {
  size: A4;
  margin: 16mm 17mm 19mm;
  font-family: var(--font);
  @bottom-right {
    content: counter(page) " / " counter(pages);
    font-family: var(--font); font-size: 8pt; color: #536472;
  }
}
body {
  margin: 0; font: 10.6pt/1.50 var(--font); color: #182b39;
  overflow-wrap: break-word; orphans: 2; widows: 2;
}
h1, h2, h3, h4, h5, h6 {
  color: #13374b; line-height: 1.22; break-inside: avoid; break-after: avoid;
  margin: 10pt 0 5pt;
}
h1 { font-size: 20pt; margin-top: 0; }
h2 { font-size: 16pt; padding-bottom: 3pt; border-bottom: 0.8pt solid #78959f; }
h3 { font-size: 12.5pt; }
p, ul, ol { margin: 5pt 0 7pt; }
li { margin-bottom: 2pt; }
strong { color: #122c39; }
a { color: #145a73; text-decoration: underline; }
table {
  width: 100%; border-collapse: collapse; margin: 7pt 0;
  font-size: 9.5pt; line-height: 1.37; font-variant-numeric: tabular-nums;
}
thead { display: table-header-group; break-after: avoid; }
tr { break-inside: avoid; }
th, td {
  border-bottom: 0.55pt solid #c5d2d8; padding: 3pt 4pt;
  text-align: left; vertical-align: top;
}
th { background: #e6eff1; color: #173b49; }
table:has(th:nth-child(2):last-child:not([style*="right"])) th:first-child { width: 24%; }
table:has(th:nth-child(3):last-child) th:first-child { width: 15%; }
tbody tr:nth-child(even) { background: #f6f8f9; }
figure, p:has(> img:only-child) { margin: 7pt 0; break-inside: avoid; }
img { display: block; margin: 0 auto; max-width: 100%; max-height: 110mm; }
figcaption { font-size: 9pt; text-align: center; }
pre { white-space: pre-wrap; }
body:has(pre) {font-size: 11.3pt; line-height: 1.64;}
body:has(pre) table {font-size: 10pt; line-height: 1.48;}
body:has(pre) table:has(th:nth-child(3):last-child) th:first-child {width: 29%;}
body:has(pre) h3 {font-size: 14pt; padding-bottom: 4pt; border-bottom: 0.7pt solid #abbfbd;}
pre {font: 9.2pt/1.45 "D2Coding", monospace; background: #edf3f3; color: #183745;
     padding: 7pt 9pt; border-left: 2.4pt solid #38817b; break-inside: avoid;}
"""


def korean_family() -> str:
    """Select a Korean-capable family visible to WeasyPrint's font backend."""
    result = subprocess.run(
        ["fc-list", ":lang=ko", "-f", "%{family}\n"],
        check=True, capture_output=True, text=True,
    )
    families = {name.strip() for line in result.stdout.splitlines() for name in line.split(",")}
    for name in KOREAN_FAMILIES:
        if name in families:
            return name
    other = sorted(name for name in families if name and "lastresort" not in name.lower())
    if other:
        return other[0]
    raise ValueError("한글 글꼴을 찾지 못했습니다. Noto Sans CJK KR 등을 설치하세요.")


def check_references(document: HTML, source_dir: Path) -> None:
    for element in document.etree_element.iter():
        attribute = {"a": "href", "img": "src"}.get(element.tag)
        if not attribute or not (reference := element.get(attribute)):
            continue
        if reference.startswith("#"):
            continue
        url = urlsplit(reference)
        if url.scheme == "file" or (not url.scheme and not url.netloc and url.path.startswith("/")):
            raise ValueError(f"자료 파일과 그림은 원고 기준 상대 경로로 지정하세요: {reference}")
        if url.scheme or url.netloc:
            continue
        if not (source_dir / unquote(url.path)).is_file():
            raise FileNotFoundError(f"원고에서 참조한 파일이 없습니다: {reference}")


def relative_target(target: str, source_dir: Path) -> str:
    # WeasyPrint resolves local URLs for layout. PDF annotations must remain
    # portable when the report and its data are copied to another machine.
    url = urlsplit(target)
    if url.scheme != "file":
        return target
    path = os.path.relpath(unquote(url.path), source_dir)
    return urlunsplit(("", "", quote(path), url.query, url.fragment))


def render(source: Path, output: Path) -> tuple[int, str]:
    if output.suffix.lower() != ".pdf":
        raise ValueError("출력 파일은 .pdf 확장자여야 합니다.")
    source = source.resolve(strict=True)
    if output.exists() and output.samefile(source):
        raise ValueError("원고와 PDF의 출력 경로를 다르게 지정하세요.")

    font = korean_family()
    body = MarkdownIt("commonmark").enable("table").render(source.read_text(encoding="utf-8"))
    css_font = json.dumps(font, ensure_ascii=False)
    document = HTML(
        string=f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
        <title>{html.escape(source.stem.replace('_', ' '))}</title>
        <style>:root {{ --font: {css_font}, sans-serif; }} {PRINT_CSS}</style>
        </head><body>{body}</body></html>""",
        base_url=source.parent.as_uri() + "/",
    )

    check_references(document, source.parent)
    rendered = document.render()
    for page in rendered.pages:
        page.links = [
            (kind, relative_target(target, source.parent) if kind == "external" else target, rect, box)
            for kind, target, rect, box in page.links
        ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        temp_path = Path(temporary) / "report.pdf"
        rendered.write_pdf(temp_path)
        temp_path.replace(output)
    return len(rendered.pages), font


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-i", "--input", type=Path, default=DEFAULT_INPUT, help="입력 Markdown 경로")
    parser.add_argument("-o", "--output", type=Path, help="출력 PDF 경로 (기본값: 원고 옆 *.preview.pdf)")
    args = parser.parse_args()
    output = args.output or args.input.with_suffix(".preview.pdf")
    try:
        pages, font = render(args.input, output)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(f"{output} ({pages}쪽, {font})")


if __name__ == "__main__":
    main()
