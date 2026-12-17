"""Сохранение старых маршрутов сравнением с чистой базой ветки.

Группа: разовый
Зелёный с рождения: AC-13 явно сохраняет старые маршруты, паузу и бюджетное продолжение прежнего визита.
"""
import io
import json
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE
from _process import run


def test_ac13_routes_match_clean_base_and_keep_visit():
    """Один сценарий исполняется отдельными процессами на базе и коде задачи.

    Старые схемы, канарейка, внешний профиль, оба состояния QUESTIONS,
    деление, отсутствие ТЗ и техническое продолжение имеют те же исходы.
    Ловит мутацию: новый guard блокирует старую схему или создаёт визит на
    resume; состояние либо число входов расходится с чистой базой.
    """
    here = Path(__file__).resolve().parent
    archive = run(["git", "archive", DIFF_BASE], CODE_ROOT)
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(base, filter="data")
        for name in ("_legacy.py", "_a2.py"):
            (base / name).write_bytes((here / name).read_bytes())
        # -c оставляет cwd первым адресом импорта: пакет пульта берётся
        # именно из соответствующей копии, а сценарий — из планки.
        code = "import runpy,sys; sys.path.insert(1,sys.argv[1]); runpy.run_module('_legacy',run_name='__main__')"
        baseline = json.loads(run([sys.executable, "-c", code, str(base)], base))
        current = json.loads(run([sys.executable, "-c", code, str(here)], CODE_ROOT))
    assert current == baseline
    assert current == {
        "schema_1": "spec_audit", "schema_2": "spec_audit", "schema_4": "spec_audit",
        "no_tz": "spec_gate", "canary": "spec_audit", "external": "spec_audit",
        "questions_unanswered": "escalated", "questions_answered": "spec_audit",
        "division": ["killed", 2, ["spec_writing", "spec_writing"]],
        "resume": ["spec_audit", 0, True], "budget": ["spec_audit", 0, True],
        "resume_freshness": True, "budget_freshness": True,
    }
