"""Протокол базы и результата на отдельном локальном стенде AC-6.

Группа: разовый
Красен до реализации: безопасная правка с markers.py отклоняется; опасный skip может закрепиться.
"""

import io
import sys
import tokenize
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE, branch_diff, changed_paths
from _manual_stand import Stand

from orchestrator import amend, gitcmd, store
from scripts import guard


@pytest.fixture
def base_amend():
    """Код команды именно базы, с теми же внешними зависимостями стенда."""
    source, reason = gitcmd.show(DIFF_BASE, "orchestrator/amend.py", repo=CODE_ROOT)
    if source is None:
        raise RuntimeError(reason)
    name = "orchestrator.amend_base_manual_probe"
    module = types.ModuleType(name)
    module.__file__ = f"{DIFF_BASE}:orchestrator/amend.py"
    sys.modules[name] = module
    try:
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        yield module
    finally:
        del sys.modules[name]


@pytest.mark.parametrize("from_branch", [False, True])
@pytest.mark.parametrize("scenario", [
    "safe", "two", "two_reverse", "conflict", "conflict_reason",
    "conflict_reason_reverse", "lost_test", "kept_test", "new_manual",
    "drop_candidate", "replace_candidate", "drop_reference", "replace_reference",
    "unconfirmed", "missing3", "shadow", "long", "shared", "shared_long",
    "shared_literal", "long_collect_failure", "long_run_failure",
])
def test_ac6_base_and_result_protocol(real_git, monkeypatch, tmp_path, base_amend,
                                     scenario, from_branch):
    """Новый лок сохраняет ручные обязанности; отказ оставляет фиксацию и ссылки прежними.

    Ловит мутацию: проверка только кода успеха пропускает старый лок, изменённый
    markers.py, потерю manual при фактическом разборе и запись до отказа.
    Разовые варианты держат R1/R2/R3, отсутствие подтверждения и D4 без test-файлов.
    """
    changed = changed_paths()
    readonly = {"scripts/guard.py", "orchestrator/fsm.py", "orchestrator/fsm_autogate.py",
                "orchestrator/manual_check.py", "skills/test-authoring.md"}
    assert not readonly.intersection(changed)
    # Прежние тесты не меняются: единственный новый модуль назван в зонах SPEC.
    assert not [p for p in changed if p.startswith("tests/")
                and p != "tests/test_amend_manual_markers.py"]
    result_sha = gitcmd.head_sha(CODE_ROOT)
    diff = gitcmd.in_repo(CODE_ROOT, "diff", "--", "orchestrator/amend.py").stdout
    protocol = {"base_sha": DIFF_BASE, "result_sha": result_sha,
                "branch_diff": branch_diff(), "uncommitted_diff": diff,
                "scenario": scenario, "from_branch": from_branch}
    log = tmp_path / f"{scenario}-{'branch' if from_branch else 'disk'}.json"
    # Каждый вариант сравнивает базу с результатом; прежний зелёный отказ
    # отдельно от положительного контроля не доказывает исправление AC-6.
    control = Stand(real_git, monkeypatch, "safe", from_branch, task="T903")
    baseline = control.call(base_amend)
    protocol["base"] = baseline
    control.save(log, protocol)
    assert baseline["code"] != 0 and "AC-2" in baseline["output"], baseline
    assert baseline["before"] == baseline["after"], baseline
    protocol["base_manual"] = control.obligations()
    assert protocol["base_manual"]["manual"] == [2]
    assert protocol["base_manual"]["pending"] == [2]
    positive = control.call(amend)
    protocol["positive_control"] = positive
    protocol["positive_manual"] = control.obligations()
    control.save(log, protocol)
    assert positive["code"] == 0, positive["output"]
    assert positive["before"]["locked"] != positive["after"]["locked"]
    assert positive["after"]["locked"] == positive["after"]["docs"]
    assert positive["after"]["locked_files"][control.prefix + "markers.py"] == control.original["markers.py"]
    assert positive["after"]["locked_files"][control.prefix + "test_ac1.py"] == control.candidate["test_ac1.py"]
    assert protocol["positive_manual"]["manual"] == [2]
    assert protocol["positive_manual"]["pending"] == [2]
    assert protocol["positive_manual"]["reason"] is None
    assert protocol["positive_manual"]["pending_reason"] is None
    stand = Stand(real_git, monkeypatch, scenario, from_branch)
    if scenario in ("shadow", "shared_literal"):
        source = (stand.candidate["test_ac1.py"] if scenario == "shadow"
                  else stand.code[stand.shared])
        comments = [token.string for token in tokenize.generate_tokens(io.StringIO(source).readline)
                    if token.type == tokenize.COMMENT]
        assert not any("AC-" in comment for comment in comments), comments
        # Обычный путь ещё не записал кандидата. Только для наблюдения разбора
        # временно выставляем его ссылку, затем возвращаем ровно прежнюю голову.
        before = stand.snapshot()
        if not from_branch:
            stand.commit_docs(stand.candidate, stand.spec)
            if scenario == "shared_literal":
                stand.write_code(stand.shared, stand.code[stand.shared], commit=True)
        observed = stand.obligations()
        protocol["candidate_manual"] = observed
        if not from_branch:
            real_git.git("update-ref", stand.ref, before["docs"])
            if scenario == "shared_literal":
                real_git.git("-C", str(stand.work), "reset", "--soft", before["code"])
                real_git.git("-C", str(stand.work), "reset", "--", stand.shared)
            store.record_fixation(stand.conn, stand.task)
        lost = 2 if scenario == "shadow" else 4
        assert lost not in observed["manual"] and lost not in observed["pending"], observed
        assert observed["reason"] is None and observed["pending_reason"] is None, observed
        assert stand.snapshot() == before
    result = stand.call(amend)
    protocol["result"] = result
    protocol["manual"] = stand.obligations()
    stand.save(log, protocol)
    successful = scenario in ("safe", "two", "two_reverse", "kept_test", "long", "shared", "shared_long")
    if successful:
        assert result["code"] == 0, result["output"]
        assert result["after"]["locked"] != result["before"]["locked"], result
        assert result["after"]["locked"] == result["after"]["docs"], result
        assert stand.row()["state"] == "in_dev"
        locked_files = result["after"]["locked_files"]
        marker = locked_files[stand.prefix + "markers.py"]
        assert marker == stand.original["markers.py"]
        expected = [2, 4] if scenario in ("two", "two_reverse", "shared", "shared_long") else [2]
        assert protocol["manual"]["manual"] == expected, protocol["manual"]
        assert protocol["manual"]["pending"] == expected, protocol["manual"]
        assert protocol["manual"]["reason"] is None
        assert protocol["manual"]["pending_reason"] is None
        if stand.layout == "plank":
            assert locked_files[stand.prefix + "test_ac1.py"] == stand.candidate["test_ac1.py"]
        else:
            functions_text = locked_files[stand.prefix + guard.LONG_LIVED_FUNCTIONS_MANIFEST_NAME]
            expected_functions = {}
            for path, source in stand.code.items():
                found, reason = guard.long_lived_function_digests(path, source.encode())
                assert reason == "" and found is not None
                expected_functions.update(found)
            assert functions_text == guard.render_long_lived_functions_manifest(expected_functions)
            if stand.layout.startswith("shared"):
                assert not any(Path(path).name.startswith("test_") for path in locked_files)
            assert stand.prefix + guard.LONG_LIVED_MODULE_CODE_MANIFEST_NAME in locked_files or stand.layout == "long"
        if not from_branch or stand.layout != "plank":
            details = "\n".join(row["detail"] for row in store.task_steps(stand.conn, stand.task)
                                if row["action"] == amend.AMEND_ACTION)
            # Для общей/долгой from-branch базы журнал не обещает сводку прогона.
            if not from_branch:
                assert "passed" in details, details
    else:
        assert result["code"] != 0, result
        assert result["before"] == result["after"], result
        if scenario in ("conflict", "conflict_reason", "conflict_reason_reverse"):
            assert "AC-2" in result["output"] and "конфликт" in result["output"].lower(), result
        elif scenario == "missing3":
            assert "AC-3" in result["output"], result
        elif scenario in ("shadow", "shared_literal"):
            expected_number = "AC-2" if scenario == "shadow" else "AC-4"
            assert expected_number in result["output"], result
            if scenario == "shadow":
                assert "test_ac1.py" in result["output"], result
            assert "ручн" in result["output"].lower() or "manual" in result["output"], result
        elif scenario == "lost_test":
            assert "AC-2" in result["output"] and "тест" in result["output"].lower(), result
        elif scenario in ("long_collect_failure", "long_run_failure"):
            assert "сбор" in result["output"].lower() or "прогон" in result["output"].lower() or "разбир" in result["output"].lower(), result
        else:
            assert "AC-2" in result["output"] or "markers.py" in result["output"], result
    assert store.lease_row(stand.conn, stand.task) is None
