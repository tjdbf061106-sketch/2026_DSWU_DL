"""Turn the Skill's Markdown report into a .docx that meets the brief.

The brief fixes two things a language model cannot set from inside Markdown:
11 pt body text and a 20 page ceiling. Asking the model to produce .docx
directly would make the format a thing it can get wrong; writing Markdown and
converting here makes the format a property of this script, the same every
time, and leaves the model the part it is actually good at.

Page count is reported, not enforced: the brief says a shorter report wins a
tie, so the number belongs in front of whoever decides what to cut.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

REPO = Path(__file__).resolve().parent.parent

BODY_PT = 11.0          # 과제 요구
LATIN_FONT = "Calibri"
HANGUL_FONT = "맑은 고딕"
CONTENT_CM = 16.0       # A4 너비에서 좌우 여백을 뺀 값
FIGURE_CM = 13.2        # 그림 폭. 본문 폭보다 좁게 둔다 — 그림 11장의
                        # 높이 합이 본문 폭 16cm 기준 110cm 가 넘어, 그대로
                        # 두면 상한 20쪽을 넘긴다.
INK_SOFT = RGBColor(0x66, 0x66, 0x66)

# 분자 구조 그림만 본문 폭을 다 씁니다. 다른 그림은 축과 숫자라 좁혀도
# 읽히지만, 구조식은 결합과 원자 기호가 작아지면 바로 못 읽게 됩니다.
WIDE_FIGURES = {"top_candidates.png"}

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def set_fonts(run, size_pt: float, bold: bool = False) -> None:
    """한글과 라틴 문자에 각각 글꼴을 지정한다.

    python-docx 의 run.font.name 은 라틴 문자에만 적용된다. 한글은 eastAsia
    속성을 따로 넣어야 하고, 넣지 않으면 Word 가 기본 글꼴로 되돌린다.
    """
    run.font.size = Pt(size_pt)
    run.font.name = LATIN_FONT
    run.bold = bold
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = rpr.makeelement(qn("w:rFonts"), {})
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), HANGUL_FONT)
    rfonts.set(qn("w:ascii"), LATIN_FONT)
    rfonts.set(qn("w:hAnsi"), LATIN_FONT)


INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\n]+\*)")


def add_rich_text(paragraph, text: str, size_pt: float) -> None:
    """**굵게**, `코드`, *기울임* 을 해석한다."""
    for piece in INLINE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**"):
            set_fonts(paragraph.add_run(piece[2:-2]), size_pt, bold=True)
        elif piece.startswith("*") and piece.endswith("*"):
            run = paragraph.add_run(piece[1:-1])
            set_fonts(run, size_pt)
            run.italic = True
        elif piece.startswith("`") and piece.endswith("`"):
            run = paragraph.add_run(piece[1:-1])
            set_fonts(run, size_pt - 0.5)
            run.font.name = "Consolas"
            run._element.get_or_add_rPr().find(qn("w:rFonts")).set(
                qn("w:ascii"), "Consolas")
        else:
            set_fonts(paragraph.add_run(piece), size_pt)


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_separator(line: str) -> bool:
    return bool(re.fullmatch(r"\|[\s:\-|]+\|", line.strip()))


def add_table(document, rows: list[list[str]]) -> None:
    table = document.add_table(rows=len(rows), cols=len(rows[0]))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r, row in enumerate(rows):
        for c, cell_text in enumerate(row):
            if c >= len(table.columns):
                continue
            cell = table.cell(r, c)
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_before = Pt(2)
            paragraph.paragraph_format.space_after = Pt(2)
            add_rich_text(paragraph, cell_text, BODY_PT - 1)
            if r == 0:
                for run in paragraph.runs:
                    run.bold = True


def add_image(document, caption: str, source: Path) -> bool:
    if not source.exists():
        print(f"  그림 없음, 건너뜀  {source}")
        return False
    width_cm = CONTENT_CM if source.name in WIDE_FIGURES else FIGURE_CM
    document.add_picture(str(source), width=Cm(width_cm))
    document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if caption:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = paragraph.add_run(caption)
        set_fonts(run, BODY_PT - 2)
        run.font.color.rgb = INK_SOFT
    return True


IMAGE = re.compile(r"!\[(.*?)\]\((.+?)\)")
LINKED_IMAGE = re.compile(r"(?<!!)\[[^\]]*\]\([^)]*\.(?:png|jpg|jpeg|svg)\)")


def linked_images(path: Path) -> list[tuple[int, str]]:
    """그림 파일을 이미지가 아니라 링크로 걸어둔 자리를 찾는다."""
    found = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for hit in LINKED_IMAGE.finditer(line):
            found.append((n, hit.group(0)))
    return found


def build(markdown_path: Path, out_path: Path) -> dict:
    text = markdown_path.read_text(encoding="utf-8")
    document = Document()

    normal = document.styles["Normal"]
    normal.font.size = Pt(BODY_PT)
    normal.font.name = LATIN_FONT
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), HANGUL_FONT)
    for section in document.sections:
        section.left_margin = section.right_margin = Cm(2.5)
        section.top_margin = section.bottom_margin = Cm(2.0)

    counts = {"heading": 0, "table": 0, "image": 0, "missing_image": 0}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        if line.startswith("```"):
            i += 1
            block = []
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            paragraph = document.add_paragraph()
            run = paragraph.add_run("\n".join(block))
            set_fonts(run, BODY_PT - 1.5)
            run.font.name = "Consolas"
            i += 1
            continue

        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", line.strip()):
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(6)
            paragraph.paragraph_format.space_after = Pt(6)
            p_pr = paragraph._p.get_or_add_pPr()
            borders = p_pr.makeelement(qn("w:pBdr"), {})
            bottom = borders.makeelement(qn("w:bottom"), {})
            bottom.set(qn("w:val"), "single")
            bottom.set(qn("w:sz"), "6")
            bottom.set(qn("w:space"), "1")
            bottom.set(qn("w:color"), "BFBFBF")
            borders.append(bottom)
            p_pr.append(borders)
            i += 1
            continue

        image = IMAGE.fullmatch(line.strip())
        if image:
            source = (markdown_path.parent / image.group(2)).resolve()
            if add_image(document, image.group(1), source):
                counts["image"] += 1
            else:
                counts["missing_image"] += 1
            i += 1
            continue

        if line.lstrip().startswith("|") and i + 1 < len(lines) \
                and is_separator(lines[i + 1]):
            rows = [split_row(line)]
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            add_table(document, rows)
            document.add_paragraph()
            counts["table"] += 1
            continue

        heading = re.match(r"(#{1,4})\s+(.*)", line)
        if heading:
            level = len(heading.group(1))
            paragraph = document.add_paragraph()
            paragraph.paragraph_format.space_before = Pt(14 if level <= 2 else 10)
            paragraph.paragraph_format.space_after = Pt(4)
            add_rich_text(paragraph, heading.group(2),
                          {1: 16.0, 2: 13.5, 3: 12.0}.get(level, BODY_PT))
            for run in paragraph.runs:
                run.bold = True
            counts["heading"] += 1
            i += 1
            continue

        bullet = re.match(r"\s*[-*]\s+(.*)", line)
        if bullet:
            paragraph = document.add_paragraph(style="List Bullet")
            add_rich_text(paragraph, bullet.group(1), BODY_PT)
            i += 1
            continue

        numbered = re.match(r"\s*\d+\.\s+(.*)", line)
        if numbered:
            paragraph = document.add_paragraph(style="List Number")
            add_rich_text(paragraph, numbered.group(1), BODY_PT)
            i += 1
            continue

        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(6)
        add_rich_text(paragraph, line.strip(), BODY_PT)
        i += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(out_path)
    counts["characters"] = len(text)
    return counts


PAGE_COUNT_PS = """
$w = $null
try {
  $w = New-Object -ComObject Word.Application
  $w.Visible = $false
  $d = $w.Documents.Open('%s', $false, $true)
  $d.ComputeStatistics(2)
  $d.Close($false)
} catch { 'ERR' } finally {
  if ($w) { $w.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($w) }
}
"""


def measure_pages(path: Path) -> int | None:
    """Word 에게 쪽수를 묻는다. 세어보는 것과 어림잡는 것은 다르다.

    문자 수로 어림한 값은 이 보고서에서 12.1 쪽이 나왔고 실제는 18 쪽이었다.
    그림 하나가 차지하는 자리를 글자로 환산할 방법이 없어서, 상한이 20 쪽인
    과제에서 6 쪽을 틀리는 추정은 쓸모가 없다. Word 가 있으면 Word 에게 묻고,
    없으면 모른다고 답한다 -- 틀린 숫자보다 없는 숫자가 낫다.
    """
    if sys.platform != "win32":
        return None
    import subprocess
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             PAGE_COUNT_PS % str(path).replace("'", "''")],
            capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    for line in out.stdout.splitlines():
        if line.strip().isdigit():
            return int(line.strip())
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="report/final_report.md")
    parser.add_argument("--output", default="report/final_report.docx")
    args = parser.parse_args()

    source = REPO / args.input
    if not source.exists():
        print(f"입력이 없습니다: {args.input}")
        print("Skill 을 따라 보고서를 먼저 작성하세요.")
        return 1

    counts = build(source, REPO / args.output)
    pages = measure_pages(REPO / args.output)

    # 그림이 하나도 없으면 변환은 성공해도 보고서는 실패한 것입니다. 채점
    # 기준이 matplotlib 시각화를 30점 항목으로 못박고 있고, 그림을 링크로만
    # 걸어두면 .docx 에는 파란 글씨만 남습니다. 느낌표 하나 차이라 설명으로는
    # 반복해서 틀리므로, 여기서 막습니다.
    linked = linked_images(source)
    if counts["image"] == 0:
        print(f"{args.input}  →  변환 중단")
        print()
        print("  본문에 삽입된 그림이 없습니다.")
        if linked:
            print(f"  그림 파일을 링크로만 걸어둔 곳이 {len(linked)}군데 있습니다:")
            for line_no, text in linked[:5]:
                print(f"    {line_no}행  {text[:66]}")
            print()
            print("  링크가 아니라 이미지로 넣어야 .docx 에 그림이 들어갑니다.")
            print("  앞에 느낌표를 붙이고, 괄호 안 설명은 캡션이 됩니다:")
            print()
            print("    아니오  [experiment/figures/model_cost.png](../experiment/figures/model_cost.png)")
            print("    예      ![모델 비용 대비 성능](../experiment/figures/model_cost.png)")
        else:
            print("  skill/report_instructions.md 의 그림 목록에서 골라 넣으십시오.")
        return 1

    print(f"{args.input}  →  {args.output}")
    print(f"  본문 {BODY_PT:g}pt, 한글 {HANGUL_FONT}")
    print(f"  제목 {counts['heading']}개, 표 {counts['table']}개, "
          f"그림 {counts['image']}개")
    if counts["missing_image"]:
        print(f"  경고: 없는 그림 {counts['missing_image']}개를 건너뛰었습니다")
    if pages is None:
        print("  쪽수를 재지 못했습니다 (Word 없음). 제출 전에 직접 확인하십시오.")
        return 0

    print(f"  실제 {pages}쪽 / 상한 20쪽", end="")
    if pages > 20:
        print("  — 초과")
        print()
        print("  줄여야 합니다. skill/report_instructions.md 의 '문장을 줄이는 법'을")
        print("  따라 본문을 덜어내고 다시 변환하십시오.")
        return 1
    if pages > 16:
        print("  — 남은 여유가 적습니다")
        print("  내용을 더할 거라면 먼저 줄일 곳을 찾으십시오. 채점 기준은")
        print("  같은 점수면 짧은 보고서를 우선합니다.")
    else:
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
