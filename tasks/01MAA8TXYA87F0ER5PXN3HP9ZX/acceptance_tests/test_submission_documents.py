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


def run_git(root, *args, check=True):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
    proc = subprocess.Popen(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=15)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise
    if not check and proc.returncode == 1:
        return err
    assert proc.returncode == 0, (args, out, err)
    return out if check else None


def install_plan(root, appendices, allowed):
    """Обычная копия plank-run и уже совмещённое дерево гейта дают одни байты."""
    root = root.resolve()
    source = Path(CODE_ROOT).resolve()
    touched = {name for appendix in appendices for name in appendix.paths}
    assert touched == set(allowed), (touched - set(allowed), set(allowed) - touched)

    def snapshot(directory):
        result = {}
        for name in allowed:
            path = directory / name
            assert path.resolve() == path and path.is_file(), path
            result[name] = path.read_bytes()
        return result

    head = run_git(source, "rev-parse", "--verify", "HEAD").decode().strip()
    actual = snapshot(source)
    # HEAD закрепляем один раз. Отдельный apply_check каждой части против
    # HEAD потерял бы зависимости между последовательными приложениями.
    original = {name: run_git(source, "cat-file", "blob", f"{head}:{name}") for name in allowed}

    def restore():
        for name, data in original.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def apply_series(parts, *flags):
        for number, appendix in parts:
            patch = root.parent / f"appendix-{number}.diff"
            patch.write_bytes(appendix.diff.encode("utf-8"))
            error = run_git(root, "apply", "--check", *flags, str(patch), check=False)
            if error is not None:
                return number, error
            run_git(root, "apply", *flags, str(patch))
        return None

    restore()
    series = list(enumerate(appendices, 1))
    failure = apply_series(series)
    if failure is not None:
        # Уже принятый в HEAD комплект доказываем целиком. У зависимых
        # приложений обратный порядок важен так же, как прямой.
        restore()
        reverse = apply_series(reversed(series), "--reverse")
        assert reverse is None, (failure, reverse)
        replay = apply_series(series)
        assert replay is None and snapshot(root) == original, (failure, replay)
    expected = snapshot(root)
    assert actual == original or actual == expected, (
        "Смешанное или постороннее содержимое защищённых файлов",
        [name for name in allowed if actual[name] != original[name]],
        [name for name in allowed if actual[name] != expected[name]])
    assert snapshot(source) == actual, "Защищённые файлы изменились во время проверки"
    assert run_git(source, "rev-parse", "--verify", "HEAD").decode().strip() == head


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
        install_plan(tree, appendices, allowed)
        probe = tree / "document_probe.py"
        shutil.copyfile(Path(__file__).with_name("_document_probe.py"), probe)
        _process([sys.executable, str(probe)], tree)
