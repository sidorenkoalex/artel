"""Приёмка совмещённого приложения пяти защищённых документов.

Группа: разовый
Красен до реализации: нет PLAN с приложением новых документов и пяти сторожей.
"""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, artifact_text
from _document_probe import DOCUMENTS
from scripts import guard


def _process(argv, cwd):
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = proc.communicate(timeout=90)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise
    assert proc.returncode == 0, (argv, stdout.decode(errors="replace"), stderr.decode(errors="replace"))
    return stdout


def test_ac14_application_guards_distinguish_missing_bodies_and_semantics():
    """Приложение исполняется на копии дерева, затем меняется по одной причине.

    Ловит мутацию: сторож принимает ready с одним rule, равенство разных
    байтов или неполный obligations; адресный TestResult остаётся успешным.
    Держит 25 удалений тел и восстановлений, восемь смысловых замен и
    независимость от порядка ключей JSON. Применяется до verifying и на
    acceptance к приложению PLAN той ревизии, с которой выложена планка.
    """
    plan = artifact_text("PLAN.md")
    assert plan, "ещё нет PLAN с приложением документов AC-14"
    allowed = tuple(DOCUMENTS) + ("tests/test_invariants.py",)
    appendices, errors = guard.plan_appendices(plan, allowed)
    assert not errors, errors
    assert appendices, "нет приложения пяти документов и сторожей"
    touched = {path for appendix in appendices for path in appendix.paths}
    assert set(allowed) <= touched, (set(allowed) - touched)
    with tempfile.TemporaryDirectory(prefix="submission-documents-") as temporary:
        tree = Path(temporary) / "tree"
        shutil.copytree(CODE_ROOT, tree, ignore=shutil.ignore_patterns(
            ".git", ".artel", "__pycache__", ".pytest_cache", "tasks"))
        for number, appendix in enumerate(appendices):
            patch = Path(temporary) / f"appendix-{number}.diff"
            patch.write_text(appendix.diff, encoding="utf-8")
            _process(["git", "apply", "--check", str(patch)], tree)
            _process(["git", "apply", str(patch)], tree)
        probe = tree / "document_probe.py"
        shutil.copyfile(Path(__file__).with_name("_document_probe.py"), probe)
        _process([sys.executable, str(probe)], tree)
