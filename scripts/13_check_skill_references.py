"""Check every file path a Skill names against what the repository holds.

The reproducibility mark asks whether Solar Pro 4 can read the Skill and write
the report from it. A path that moved makes the Skill fail quietly: the model
reads an instruction to open a file, finds nothing, and either stops or fills
the gap from its own guesses -- which is the one thing the Skill forbids.

So the paths are checked by machine rather than by eye. Run this before any
submission, and after any rename.

    python -I scripts/13_check_skill_references.py

Exits non-zero when a referenced path is missing, so it can gate a commit.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# A path inside backticks: the form every Skill here uses to name a file.
CANDIDATE = re.compile(r"`([^`\n]+)`")

# Backticks also wrap values, commands and field names. A reference is a path
# only if it looks like one, and these are the shapes that are not.
NOT_A_PATH = re.compile(
    r"^(미실행|success|representative|[0-9.]+|-{2}.*|.*\s.*)$")

SUFFIXES = {".csv", ".json", ".md", ".yaml", ".yml", ".sdf", ".pdb",
            ".py", ".png", ".ipynb", ".docx", ".pdf", ".txt"}


def looks_like_path(text: str) -> bool:
    if NOT_A_PATH.match(text):
        return False
    if text.endswith("/"):
        return True
    return Path(text).suffix.lower() in SUFFIXES


# A row of the evidence table that declares its stage unfinished. Its files
# are supposed to be absent; that is what the row says.
PENDING = re.compile(r"미실행|실행 중")


def references(path: Path) -> list[tuple[int, str, bool]]:
    found = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        pending = bool(PENDING.search(line))
        for match in CANDIDATE.finditer(line):
            text = match.group(1).strip()
            if looks_like_path(text):
                found.append((number, text, pending))
    return found


def resolve(reference: str, skill_file: Path) -> Path | None:
    """Where a reference points, allowing for the shorthand the Skills use.

    A Skill written for a reader standing in the repository root names some
    files by their bare name once the directory is clear from the sentence
    around them. That shorthand is fine for a person and ambiguous for a tool,
    so it resolves here and gets rewritten in the Skill.
    """
    direct = REPO / reference
    if direct.exists():
        return direct
    beside = skill_file.parent / reference
    if beside.exists():
        return beside
    if "/" not in reference:
        for parent in ("experiment", "experiment/screening", "docs", "scripts"):
            guess = REPO / parent / reference
            if guess.exists():
                return guess
    return None


def main() -> None:
    # This prints Korean and em dashes, and a Windows console defaults to a
    # codepage that cannot encode them. Crashing on the report of the problem
    # rather than on the problem itself would be its own small joke.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill-dir", default="skill")
    parser.add_argument("--also", nargs="*", default=[".opencode/skills"])
    parser.add_argument("--writes-to", nargs="*", default=["report/"],
                        help="prefixes the Skill creates rather than reads; a "
                             "missing path under one of these is the report "
                             "not written yet, not a broken reference")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    roots = [REPO / args.skill_dir] + [REPO / a for a in args.also]
    files = sorted({p for root in roots if root.exists()
                    for p in root.rglob("*.md")})
    if not files:
        raise SystemExit(f"no Skill files under {roots}")

    # The evidence table is where a stage's status is declared, and the other
    # Skills describe checks to run against the same files. Rather than repeat
    # the status in each of them, a path declared unfinished anywhere counts as
    # unfinished everywhere: one place to update when a stage completes.
    declared_pending = {reference
                        for file in files
                        for _, reference, is_pending in references(file)
                        if is_pending}

    broken, ok, shorthand, outputs, pending = [], [], [], [], []
    for file in files:
        for line_number, reference, is_pending in references(file):
            target = resolve(reference, file)
            where = f"{file.relative_to(REPO).as_posix()}:{line_number}"
            if target is None and (is_pending or reference in declared_pending):
                pending.append({"where": where, "reference": reference})
            elif target is None and any(reference.startswith(prefix)
                                        for prefix in args.writes_to):
                outputs.append({"where": where, "reference": reference})
            elif target is None:
                broken.append({"where": where, "reference": reference})
            elif target != REPO / reference:
                shorthand.append({"where": where, "reference": reference,
                                  "resolves_to": target.relative_to(REPO).as_posix()})
            else:
                ok.append({"where": where, "reference": reference})

    if args.json:
        print(json.dumps({"ok": len(ok), "shorthand": shorthand,
                          "outputs": outputs, "pending": pending,
                          "broken": broken}, indent=2, ensure_ascii=False))
    else:
        total = (len(ok) + len(shorthand) + len(broken) + len(outputs)
                 + len(pending))
        print(f"Skill 파일 {len(files)}개에서 경로 참조 {total}개")
        print(f"  정상        {len(ok)}")
        print(f"  만들 파일   {len(outputs)}  (보고서 출력, 아직 없는 것이 정상)")
        print(f"  실행 대기   {len(pending)}  (증거표가 미실행이라 선언한 단계)")
        print(f"  줄임말      {len(shorthand)}  (사람은 알지만 도구는 못 찾음)")
        print(f"  깨짐        {len(broken)}")
        if shorthand:
            print("\n줄임말 — 전체 경로로 적어야 합니다:")
            for item in shorthand:
                print(f"  {item['where']:48} `{item['reference']}`"
                      f"  ->  {item['resolves_to']}")
        if pending:
            print("\n실행 대기 — 해당 단계가 끝나면 생깁니다:")
            for item in pending:
                print(f"  {item['where']:48} `{item['reference']}`")
        if broken:
            print("\n깨진 참조 — 이 파일은 저장소에 없습니다:")
            for item in broken:
                print(f"  {item['where']:48} `{item['reference']}`")

    sys.exit(1 if broken else 0)


if __name__ == "__main__":
    main()
