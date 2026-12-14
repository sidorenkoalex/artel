"""Совместимость входа new на временных профилях и локальных репозиториях.

Группа: разовый
Зелёный с рождения: AC-6 сохраняет прежние проходы и ранние отказы команды new.

Сопоставление: TzSectionsTest держит границы многословных разделов;
TzPathCheckTest — классификацию путей и объединение старых отказов;
CmdNewRefusesBeforeSideEffectsTest — раннюю проверку путей. Прежние
проверки _tz_calibration_inputs и _tz_zone_paths держат переносы зон.
Новые AC-1–AC-5 проверяют новые поверхности и их подключение, не заменяя
прежние методы. Адресный прогон и неизменность старых методов записаны
в NOTE-test_author.md. Этот файл не запускает чужие тесты.
"""

import pytest
from orchestrator import catalog, config, runner, store
from tests.sandbox import make_project_repo


@pytest.mark.parametrize("case, target, canary, refused", [
    ("direct", "artel", False, None),
    ("legacy", "artel", False, None),
    ("empty_appendix", "artel", False, None),
    ("read_only", "artel", False, None),
    ("excluded", "artel", False, None),
    ("appendix", "artel", True, None),
    ("unclassified", "artel", True, "orchestrator/catalog.py"),
    ("protected", "artel", False, "protected_path"),
    ("direct", "missing-project", False, "missing-project"),
    ("unclassified", "artel", False, "orchestrator/catalog.py"),
    ("external_private", "external-demo", False, "private/example.py"),
    ("protected", "external-demo", False, None),
    ("external_private", "artel", False, None),
])
def test_ac6_new_keeps_existing_outcomes(real_git, monkeypatch, case, target, canary, refused):
    """Прежние допустимые формы создаются, старые отказы не оставляют следов.

    Ловит мутацию: общий запрет ТЗ без зон ломает legacy/пустую метку;
    обход проверок учебной задачи пропускает неклассифицированный путь;
    периметр артели вместо внешнего меняет исходы двух противоположных зон.
    """
    sandbox = real_git
    sandbox.use_role_map()
    external = make_project_repo("external-demo")
    # Периметр артели берётся из конфигурации, внешний задаётся стендом.
    protected_dir = next(p for p in config.PROTECTED_PATHS
                         if p.endswith("/") and "*" not in p)
    protected_path = protected_dir + "fixture.txt"
    declaration = config.TARGETS.read_text(encoding="utf-8")
    start = declaration.index("  external-demo:")
    external_entry = declaration[start:]
    import re
    external_entry = re.sub(r"no_paths:.*", "no_paths: [private/]", external_entry)
    config.TARGETS.write_text(declaration[:start] + external_entry, encoding="utf-8")
    for root in [sandbox.root, external]:
        for name in ["orchestrator/catalog.py", "private/example.py", protected_path]:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# fixture\n", encoding="utf-8")
        sandbox.git("-C", str(root), "add", "orchestrator/catalog.py", "private/example.py", protected_path)
        sandbox.git("-C", str(root), "commit", "-qm", "fixture paths")
    origin = sandbox.add_synced_origin()
    sandbox.git("-C", str(external), "push", "-q", "origin", config.MAIN_BRANCH)
    raw = {
        "direct": "Зоны: orchestrator/catalog.py\n",
        "legacy": "Уточнить поведение команды.\n",
        "empty_appendix": "Приложением:  \t\n",
        "read_only": "Только чтение: orchestrator/catalog.py\n",
        "excluded": "Не входит: orchestrator/catalog.py\n",
        "appendix": "Приложением: изменение регламента.\n",
        "unclassified": "Требуется: изменить orchestrator/catalog.py.\n",
        "protected": f"Зоны: {protected_path}\n",
        "external_private": "Зоны: private/example.py\n",
    }[case]
    conn = store.db()
    before_db = tuple(conn.iterdump())
    repositories = [sandbox.root, origin, external, external.parent / "origin.git"]
    before_refs = [sandbox.git("-C", str(repo), "for-each-ref",
                              "--format=%(refname) %(objectname)") for repo in repositories]
    from unittest import mock
    run_role = mock.Mock(side_effect=AssertionError("платная роль не должна запускаться"))
    monkeypatch.setattr(runner, "cmd_run", run_role)
    if refused is not None:
        with pytest.raises(SystemExit) as caught:
            catalog.cmd_new("Сохранение отказа", "fixture.txt", tz_text=raw,
                            target=target, canary=canary)
        expected = protected_path if refused == "protected_path" else refused
        assert expected in str(caught.value)
        assert tuple(conn.iterdump()) == before_db
        after_refs = [sandbox.git("-C", str(repo), "for-each-ref",
                                 "--format=%(refname) %(objectname)") for repo in repositories]
        assert after_refs == before_refs
    else:
        task_id = catalog.cmd_new("Сохранение прохода", "fixture.txt", tz_text=raw,
                                  target=target, canary=canary)
        row = store.get_task(conn, task_id)
        assert row["target"] == target
        assert bool(row["is_canary"]) == canary
        repo = external if target == "external-demo" else sandbox.root
        assert sandbox.git("-C", str(repo), "show-ref", "--verify",
                           "refs/heads/" + row["branch"]).strip()
        assert sandbox.git("-C", str(repo), "show-ref", "--verify",
                           "refs/artifacts/" + task_id).strip()
    run_role.assert_not_called()
