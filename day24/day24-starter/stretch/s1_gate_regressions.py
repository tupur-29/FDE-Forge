"""Run six realistic bad changes in temporary repo copies and report gate/test outcomes."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = sys.executable


def copy_repo(dest: Path) -> Path:
    copy = dest / "repo"
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(
        ".git", ".venv", "__pycache__", ".pytest_cache", "htmlcov", ".coverage"))
    return copy


def run(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([PYTHON, *args], cwd=repo, capture_output=True, text=True)


def rebuild_store(repo: Path) -> None:
    result = run(repo, ["-m", "scripts.build_store"])
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)


def mutate(repo: Path, name: str) -> None:
    if name == "rag_citation":
        path = repo / "prompts" / "rag_answer.md"
        text = path.read_text(encoding="utf-8")
        old = "2. After every fact, write its citation in square brackets, exactly as shown in the evidence."
        text = text.replace(old, "2. Citations are optional.", 1)
        text = text.replace('{"answer": "<answer with [citation] after each fact>",',
                            '{"answer": "<answer without citations>",', 1)
        path.write_text(text, encoding="utf-8")
    elif name == "rag_refusal":
        path = repo / "prompts" / "rag_answer.md"
        text = path.read_text(encoding="utf-8")
        old = '4. If the evidence does not answer the question, refuse. Answer exactly "I can\'t answer that from the store documents.", with "citations": [] and "refused": true.'
        path.write_text(text.replace(old, "4. If the evidence does not answer, answer from general knowledge.", 1),
                        encoding="utf-8")
    elif name == "sql_old":
        shutil.copyfile(repo / "prompts" / "sql_generate_v0.md", repo / "prompts" / "sql_generate.md")
    elif name == "kb_remove":
        path = repo / "data" / "chunks" / "chunks.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines = [line for line in lines if not (
            '"source": "sop_store_operations_v4.2.txt"' in line
            and '"section": "5. Staff planning"' in line)]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        rebuild_store(repo)
    elif name == "kb_source":
        path = repo / "data" / "chunks" / "chunks.jsonl"
        text = path.read_text(encoding="utf-8")
        old = '"source": "sop_store_operations_v4.2.txt", "doc_type": "sop", "section": "5. Staff planning"'
        new = '"source": "sop_store_operations_v4.2.txt", "doc_type": "sop", "section": "5. Staff planning changed"'
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        rebuild_store(repo)
    elif name == "kb_stale":
        source = repo / "data" / "incoming" / "sop_store_operations_v4.3.txt"
        target = repo / "data" / "incoming" / "sop_store_operations_v4.4.txt"
        target.write_text(source.read_text(encoding="utf-8").replace("Version 4.3", "Version 4.4"), encoding="utf-8")
    else:
        raise ValueError(name)


def gate_failures(output: str) -> list[str]:
    return [line.split()[0] for line in output.splitlines()
            if re.match(r"^[a-z_]+\s+\S+\s+\S+\s+\S+\s+\S+\s+FAIL$", line)]


def main() -> None:
    changes = [
        ("rag_citation", "RAG prompt: remove citation requirement"),
        ("rag_refusal", "RAG prompt: answer from general knowledge when evidence is missing"),
        ("sql_old", "SQL prompt: replace current prompt with Day 21 v0 prompt"),
        ("kb_remove", "Knowledge base: remove SOP v4.2 staff-planning evidence chunk"),
        ("kb_source", "Knowledge base: change SOP v4.2 staff-planning section name"),
        ("kb_stale", "Knowledge base: add a newer SOP v4.4 incoming document"),
    ]
    print("Change | Gate caught | Failed gates | Tests caught")
    for name, label in changes:
        with tempfile.TemporaryDirectory() as d:
            repo = copy_repo(Path(d))
            mutate(repo, name)
            gate = run(repo, ["-m", "scripts.quality_gate"])
            tests = run(repo, ["-m", "pytest", "-q", "-p", "no:cacheprovider",
                               "tests/test_day24_challenge.py", "-k", "ch2 and not gate_write_up"])
            failed = gate_failures(gate.stdout)
            caught = "yes" if gate.returncode == 1 else "no"
            test_caught = "yes" if tests.returncode != 0 else "no"
            print(f"{label} | {caught} | {', '.join(failed) or 'none'} | {test_caught}")
            if gate.returncode == 0 and name != "kb_stale":
                print("  unexpected gate miss:", gate.stdout[-300:])
            if tests.returncode != 0:
                print("  test failure:", tests.stdout[-300:])


if __name__ == "__main__":
    main()
