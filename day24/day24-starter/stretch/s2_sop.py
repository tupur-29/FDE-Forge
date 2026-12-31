"""Measure SOP v4.2, v4.3 current golden set, and v4.3 proposed golden set."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STRETCH = ROOT / "stretch"
PROPOSED = STRETCH / "golden_set_v4.3.json"
PYTHON = sys.executable


def proposed_golden() -> dict:
    data = json.loads((ROOT / "eval" / "golden_set.json").read_text(encoding="utf-8"))
    questions = data["questions"]
    for q in questions:
        for e in q.get("expect", []):
            e["source"] = e["source"].replace("sop_store_operations_v4.2.txt",
                                               "sop_store_operations_v4.3.txt")
        if q["id"] == "G18":
            q["must_contain"] = ["300 expected customers"]
        if q["id"] == "G22":
            q["question"] = "Who do I tell about a till difference above 10 euros?"
    questions.extend([
        {
            "id": "G51", "question": "How far in advance must Sunday opening have written sign-off?",
            "kind": "answer", "route": "documents",
            "expect": [{"source": "sop_store_operations_v4.3.txt", "section": "2. Opening hours"}],
            "must_contain": ["fourteen days"],
        },
        {
            "id": "G52", "question": "Who must also be told about a till difference above 100 euros?",
            "kind": "answer", "route": "documents",
            "expect": [{"source": "sop_store_operations_v4.3.txt", "section": "7. Cash handling"}],
            "must_contain": ["loss-prevention team"],
        },
    ])
    data["questions"] = questions
    return data


def write_proposed() -> None:
    STRETCH.mkdir(exist_ok=True)
    PROPOSED.write_text(json.dumps(proposed_golden(), indent=2) + "\n", encoding="utf-8")


def copy_repo(dest: Path) -> Path:
    copy = dest / "repo"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", ".pytest_cache", "htmlcov", ".coverage"))
    return copy


def run(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PYTHON, *args], cwd=repo, capture_output=True, text=True)


def measure(repo: Path) -> dict:
    code = (
        "import json; "
        "from scripts.quality_gate import measure_kb,measure_rag; "
        "from rag.pipeline import TEMPLATE; "
        "print(json.dumps({'kb_coverage':measure_kb()['kb_coverage'],"
        "'kb_relevance':measure_kb()['kb_relevance'],"
        "'rag_score':measure_rag(TEMPLATE)['rag_score']}))"
    )
    result = run(repo, ["-c", code])
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return json.loads(result.stdout.strip().splitlines()[-1])


def current_v42() -> dict:
    code = (
        "import json; "
        "from scripts.quality_gate import measure_kb,measure_rag; "
        "from rag.pipeline import TEMPLATE; "
        "print(json.dumps({'kb_coverage':measure_kb()['kb_coverage'],"
        "'kb_relevance':measure_kb()['kb_relevance'],"
        "'rag_score':measure_rag(TEMPLATE)['rag_score']}))"
    )
    result = run(ROOT, ["-c", code])
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return json.loads(result.stdout.strip().splitlines()[-1])


def temp_v43(proposed: bool) -> dict:
    with tempfile.TemporaryDirectory() as d:
        repo = copy_repo(Path(d))
        update = run(repo, ["-m", "scripts.build_store", "--update",
                            "data/incoming/sop_store_operations_v4.3.txt"])
        if update.returncode:
            raise RuntimeError(update.stdout + update.stderr)
        if proposed:
            (repo / "eval" / "golden_set.json").write_text(
                PROPOSED.read_text(encoding="utf-8"), encoding="utf-8")
        return measure(repo)


def main() -> None:
    write_proposed()
    print("Case | kb_coverage | kb_relevance | rag_score")
    print("v4.2 + today's golden set |", json.dumps(current_v42()))
    print("v4.3 + today's golden set |", json.dumps(temp_v43(False)))
    print("v4.3 + proposed golden set |", json.dumps(temp_v43(True)))


if __name__ == "__main__":
    main()
