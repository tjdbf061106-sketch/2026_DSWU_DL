"""Check a Colab notebook's code cells parse, with IPython shell lines allowed.

A notebook is edited here by replacing cell text from a script, and a match on
a fragment as common as glob.glob can land on the wrong cell: that is how the
cell that attaches the GPU was overwritten with a one-line command, leaving a
notebook that still opened and ran and quietly docked on CPU. Nothing caught it
until someone read the cell list. This does.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def to_python(source: str) -> str:
    """Make a cell parseable: join line continuations, blank out shell lines."""
    lines = source.splitlines()
    joined: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        while line.rstrip().endswith("\\") and i + 1 < len(lines):
            i += 1
            line = line.rstrip()[:-1] + " " + lines[i].strip()
        joined.append(line)
        i += 1
    out = []
    for line in joined:
        stripped = line.lstrip()
        if stripped.startswith(("!", "%")):
            out.append(line[:len(line) - len(stripped)] + "pass")
        else:
            out.append(line)
    return "\n".join(out)


def main() -> int:
    path = REPO / (sys.argv[1] if len(sys.argv) > 1
                   else "notebooks/gnina_docking_colab.ipynb")
    notebook = json.loads(path.read_text(encoding="utf-8"))
    cells = [c for c in notebook["cells"] if c["cell_type"] == "code"]

    print(f"{path.relative_to(REPO)}  코드 셀 {len(cells)}개\n")

    broken = 0
    for n, cell in enumerate(cells, 1):
        source = cell["source"]
        if isinstance(source, list):
            source = "".join(source)
        first = next((l for l in source.splitlines()
                      if l.strip() and not l.strip().startswith("#")), "")
        try:
            ast.parse(to_python(source))
        except SyntaxError as error:
            broken += 1
            print(f"  [{n:2}] 문법 오류 {error.lineno}행: {error.msg}")
            print(f"       {first[:60]}")
        else:
            print(f"  [{n:2}] {first[:60]}")

    # 한 셀이 다른 셀의 내용으로 덮여 중복되는 경우를 잡는다.
    seen: dict[str, int] = {}
    duplicates = 0
    for n, cell in enumerate(cells, 1):
        body = "".join(cell["source"]).strip()
        if body in seen:
            duplicates += 1
            print(f"\n  [{n}] 과 [{seen[body]}] 의 내용이 같습니다 — 덮어쓴 흔적입니다")
        seen[body] = n

    print(f"\n문법 오류 {broken}개, 중복 셀 {duplicates}개")
    return 1 if broken or duplicates else 0


if __name__ == "__main__":
    raise SystemExit(main())
