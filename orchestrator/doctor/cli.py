"""Пакет orchestrator/doctor -- команда doctor: all_checks, cmd_doctor, cmd_alert_ack, cmd_alert_ack_bulk.

Коллаборанты читаются лениво через фасад doctor (см. докстринг
orchestrator/doctor/__init__.py) -- не импортируются напрямую.
"""
import sys

from orchestrator import doctor


# --- команда doctor -------------------------------------------------------

def full_suite_timeout_check(name: str) -> doctor.Check:
    """Действующий предел полного прогона проекта в строке doctor.

    Запись с несколькими компонентами — `skip` до G1б; профиль, который
    не прочитан, — `fail` с причиной: строка, а не исключение, роняющее
    всю команду (SPEC 01M58PG72PG64GS790XM2EWS61, требование 1)."""
    from orchestrator import project_profile
    check_name = f"full-suite-timeout-{name}"
    if doctor.repo_context.profile_of(name).multi:
        return doctor.Check(check_name, "skip",
                            f"проект {name}: {doctor.targets.MULTI_COMPONENT_PENDING}")
    try:
        seconds, source = project_profile.full_suite_limit(name)
    except doctor.targets.TargetsError as exc:
        return doctor.Check(check_name, "fail",
                            f"проект {name}: предел полного прогона не "
                            f"определён — {exc}")
    return doctor.Check(
        check_name, "ok",
        f"проект {name}: предел полного прогона tests/ {seconds} с "
        f"(источник: {source})")


def project_support_check(name: str) -> doctor.Check:
    """Строка `project-support-<проект>` (SPEC 01M5W27CY7K7NR9347NKD8F0NX,
    требование 6): ведёт ли пульт задачи проекта — `fail` с причиной
    `targets.unsupported_reason`, иначе `ok`."""
    check_name = f"project-support-{name}"
    reason = doctor.targets.unsupported_reason(name)
    if reason is not None:
        return doctor.Check(check_name, "fail",
                            f"проект {name}: {reason} — new, run, auto и "
                            f"approve его задач отказывают")
    return doctor.Check(check_name, "ok",
                        f"проект {name}: хостинг и гейт мержа исполняются")


def targets_local_layer_check() -> doctor.Check:
    """Строка `targets-local-layer` (SPEC 01M5SCGSQN0AT0B07H7M9803RA,
    требование 8): где лежат записи внешних проектов. Зовётся только после
    годного `targets.load()` — сломанный слой уже дал `targets-yaml`."""
    name = "targets-local-layer"
    path = doctor.targets.local_path()
    try:
        repo, local = doctor.targets.layers()
    except doctor.targets.TargetsError as exc:
        return doctor.Check(name, "fail", str(exc))
    warnings = []
    for entry in repo:
        if entry == doctor.config.DEFAULT_TARGET:
            continue
        if local is not None and entry in local:
            warnings.append(f"запись {entry} есть в обоих слоях, действует "
                            f"локальная; убери её из targets.yaml: doc-commit "
                            f"targets.yaml, затем pin-update")
        else:
            warnings.append(f"запись {entry} в targets.yaml репозитория — "
                            f"перенеси: artel.py targets-migrate {entry}")
    if warnings:
        return doctor.Check(name, "warn", "; ".join(warnings))
    if local is None:
        return doctor.Check(name, "ok", f"локальный слой {path}: файла нет, "
                                        f"внешних записей в targets.yaml нет")
    return doctor.Check(name, "ok",
                        f"локальный слой {path}: записи {', '.join(local)}")


def target_failure_errors_check() -> doctor.Check:
    """Строка `target-failure-errors` (SPEC 01M6KBD9FC36WARWSY9Z0JDMG5,
    требование 9): компоненты в границе отчёта с пустым `failure_errors` —
    честный FAIL_TO_PASS на выходе `tests_writing` им откажет, — одна строка
    на все проекты, до работы test_author. Только записи с `components`:
    `test_profile` вне границы отчёта."""
    from orchestrator import project_profile
    from orchestrator.advance_gates import acceptance as gate_acceptance
    name = "target-failure-errors"
    try:
        declared = doctor.targets.load()
    except doctor.targets.TargetsError as exc:
        return doctor.Check(name, "skip", f"записи проектов не загрузились: {exc}")
    hints, broken = [], []
    for project, entry in declared.items():
        if entry.get(doctor.targets.COMPONENTS_FIELD) is None:
            continue
        try:
            profiles = project_profile.component_profiles(project)
        except doctor.targets.TargetsError as exc:
            broken.append(f"{project}: {exc}")
            continue
        for profile in profiles:
            if (gate_acceptance.in_outcome_bounds(profile)
                    and not profile.failure_errors):
                hints.append(f"target-set {project} description.components."
                             f"{profile.component}.failure_errors "
                             f"'[AssertionError]'")
    if hints:
        return doctor.Check(
            name, "warn",
            "компоненты в границе отчёта без failure_errors — выход "
            "tests_writing откажет честным FAIL_TO_PASS; задай: "
            + "; ".join(hints + broken))
    if broken:
        return doctor.Check(name, "skip", "; ".join(broken))
    return doctor.Check(name, "ok", "у компонентов в границе отчёта "
                                    "failure_errors задан")


def all_checks(conn) -> list[doctor.Check]:
    """Требование 1: прогон всех проверок doctor.

    Проверки исполнителя роли (CLI найден, версия CLI, секрет, дом
    роли) приходят из `preflight()` провайдера КАЖДОЙ agent-роли (SPEC
    01M2ZNTHSNFYSTF904P6SZTPYF, требование 6): склейка без дублей — в
    `doctor.provider_preflight_checks`, порядок строк в выводе остаётся
    прежним (CLI, версия, токены ролей, git-идентичность, диск, дом
    роли). Версия CLI отсутствует в склейке, если CLI не нашёлся, —
    то же условие, что стояло здесь явным `if` до задачи, теперь внутри
    `preflight()` провайдера.

    Четыре сегодняшних имени разбираются поимённо — ради ПОРЯДКА строк,
    в котором они перемежаются общими проверками пульта; всё, что
    провайдер назвал иначе, печатается следом за ними, а не пропадает
    (REVIEW.md итерации 1, R1-F4): проверка секрета второго провайдера
    под своим именем (`api-key`) обязана дойти до Оператора, иначе
    `doctor` зеленел бы при отсутствующем ключе.
    """
    provider_checks = doctor.provider_preflight_checks()
    checks = [doctor.check_role_providers()]
    # Каталог моделей и локальный слой (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD,
    # требование 11) — сразу за строкой цепочек ролей, до проверок CLI:
    # без разрешимой цепочки ни один агентный шаг не стартует, и причина
    # обязана стоять рядом с самой цепочкой, а не в конце списка.
    checks.append(doctor.check_models_catalog())
    checks.append(doctor.check_models_local())
    # Записи `role_models:` (SPEC 01M3PYMQ6N4SCAJ9WWTTKH6XNG, требование
    # 2) — сразу за слоем, которому принадлежат: роль, идущая мимо яруса,
    # читается рядом с ярусами, а не в конце списка.
    checks.extend(doctor.check_role_models())
    # Действующий тариф моделей (SPEC 01M300A14KRHCFB0DQXVCBJEKF,
    # требование 8) — сразу за слоями, по которым он и разрешается:
    # протухшая цена и смена модели мимо тарифа читаются вместе с
    # цепочкой роли, а не в конце списка, где их не связать с ней глазом.
    checks.append(doctor.check_model_tariff_freshness())
    checks.append(doctor.check_model_tariff_vs_model_change(conn))
    # Согласованность «провайдер роли ↔ провайдер её модели» и наличие
    # CLI востребованных провайдеров (REVIEW.md итерации 1, R1-F1) —
    # перед строками самих CLI: пара, разошедшаяся между `roles.yaml` и
    # ярусом локального слоя, до этой строки не была видна в `doctor`
    # вовсе, а шаг по ней уходил бы в чужой CLI за деньги.
    checks.append(doctor.check_model_provider_cli())
    checks.extend(provider_checks.pop("cli-found", []))
    checks.extend(provider_checks.pop("cli-version", []))
    checks.extend(provider_checks.pop("token", []))
    checks.append(doctor.check_git_identity())
    checks.append(doctor.check_disk_space())
    checks.extend(provider_checks.pop("role-home-reference", []))
    for remaining in provider_checks.values():
        checks.extend(remaining)
    checks.append(doctor.check_backup_age(conn))
    checks.append(doctor.check_task_counters(conn))
    checks.append(doctor.isolation_smoke())
    # Смоки изоляции провайдеров, у которых он свой (SPEC
    # 01M32NH6P053978AER66P0X4GN, требование 12) — сразу за общим: у них
    # один предмет («достаёт ли шаг то, чего не должен»), и читать их
    # Оператору удобнее рядом.
    checks.extend(doctor.provider_isolation_smokes())
    # Секреты чужих провайдеров в окружении шага (REVIEW.md итерации 1,
    # R1-F4) — рядом со смоками изоляции: предмет тот же («в шаге лежит
    # то, чего там быть не должно»), но лечится он не кодом шага, а
    # сужением общего белого списка манифеста.
    checks.append(doctor.check_foreign_provider_secrets())
    # Граница git роли (SPEC 01M6JJ4J4NBV2Y1Q4XHE3C3FVT, требование 7) —
    # тот же предмет «чего шаг достать не должен».
    checks.append(doctor.check_role_git_boundary())
    checks.append(doctor.live_smoke(conn))

    try:
        declared = doctor.targets.load()
    except doctor.targets.TargetsError as exc:
        checks.append(doctor.Check("targets-yaml", "fail", str(exc)))
        declared = {}
    else:
        checks.append(targets_local_layer_check())
    for name, entry in declared.items():
        checks.append(project_support_check(name))
        checks.append(full_suite_timeout_check(name))
        checks.append(doctor.check_target_layout(name))
        checks.append(doctor.check_target_wrapper(name))
        checks.append(doctor.check_target_wrapper_worktrees(name))
        checks.append(doctor.check_base_branch(name, entry))
        # Срок токена хостинга (SPEC 01M5WCXBR9K8CN586W1AP3ZN6Q, требование
        # 2) — следом за сверкой базы: предмет тот же, API хостинга; у
        # хостинга без срока токена строки нет.
        expiry = doctor.check_token_expiry(conn, name, entry)
        if expiry is not None:
            checks.append(expiry)
        # Клон, пуш, CI, защита ветки, токен, no_paths и project_skills
        # записи проекта (SPEC 01M545EDTHS47HSB59AKC1EZ9C, требования 5-7)
        # — рядом с base-branch: предмет тот же, хостинг проекта.
        checks.extend(doctor.project_entry_checks(name, entry))
        # Автор коммитов пульта против владельца токена (SPEC
        # 01M6RB74H9BDTJAA5D2S4QPK1E, требование 4) — следом за строкой
        # токена: предмет тот же, учётная запись токена.
        checks.extend(doctor.project_checks.commit_author_checks(name, entry))
        # Версии инструментов, карта путей CI и каталоги компонентов
        # (SPEC 01M58PG72PG64GS790XM2EWS61, требования 2-8) — следом за
        # строками записи: предмет тот же, клон проекта.
        checks.extend(doctor.project_checks.component_checks(name, entry))
        # Запись раннера `compose` (SPEC 01M6PAJ61DP2R2CMM71PJ8W0KF,
        # требование 15) — следом: предмет тот же, клон проекта.
        checks.extend(doctor.project_checks.compose_record_checks(name))
        # Дрейф конвенций проекта (SPEC 01M5T18K1YFBYA7MM1BBRV869A,
        # требование 8) — следом: предмет тот же, база клона проекта.
        checks.extend(doctor.check_project_conventions(name))
        # Объём исходников справочника ядра против пределов чтения (SPEC
        # 01M8WG2WDARPD4T1A32PAVNYN4, требование 5) — следом: предмет тот
        # же, коммит базы клона проекта.
        checks.extend(doctor.check_core_reference_volume(conn, name, entry))
        checks.extend(doctor.recovery_check(conn, name))
    # Одна строка на все проекты, вне ветки годного `targets.load()`: при
    # сломанном слое она есть со `skip` (SPEC 01M6KBD9FC36WARWSY9Z0JDMG5,
    # требование 9).
    checks.append(target_failure_errors_check())

    checks.extend(doctor.check_orphans(conn))
    # Забытые стенды Compose (SPEC 01M6PAJ61DP2R2CMM71PJ8W0KF, требование
    # 14) — рядом с сиротами, но вне `check_orphans` и вне ветки годного
    # `targets.load()`: при сломанном слое строка есть с `warn`.
    checks.append(doctor.check_compose_stands(conn))
    # Файлы БД пульта в рабочих копиях задач (SPEC
    # 01M4FYTB8QWJNHYCP35K8QC4E3, требование 6) — рядом с сиротами: тот же
    # предмет «в области проектов лежит то, чего там быть не должно».
    checks.append(doctor.check_worktree_db_files())
    # Наблюдаем журнал до возможного рекона незавершённого шага в check_leases.
    checks.extend(doctor.check_idle_after_zone(conn))
    checks.extend(doctor.check_leases(conn))
    checks.extend(doctor.check_merge_lock(conn))
    checks.extend(doctor.check_merge_queue(conn))
    checks.extend(doctor.check_hung_test_runs(conn))
    checks.extend(doctor.check_zone_waits(conn))
    checks.extend(doctor.check_branch_freshness(conn))
    # Кодовые ветки незакрытых задач против origin (SPEC
    # 01M8NKD6GPKEXYKSN6N7GSSGPY, требование 1) — после свежести ветки:
    # её `fetch` подтягивает базу, от которой считается `ahead`.
    checks.extend(doctor.check_task_branch_sync(conn))
    checks.extend(doctor.check_artifact_ref_sync(conn))
    checks.append(doctor.check_root_pin())
    checks.append(doctor.check_pin_unpushed())
    # Цвет CI main (SPEC 01M3SF7DPFGEZ7VYEGGXGTX49E, AC-3) — рядом с пином:
    # `pin-update` сверяет тот же цвет, и читать их Оператору вместе.
    checks.append(doctor.check_main_ci())
    # Циклы на коде старше пина (SPEC 01M3Y75GCRESC2KDS9VPRJK4PS,
    # требование 3) — рядом со строками самого пина: сдвиг пина и живой
    # цикл на прежнем коде читаются вместе.
    checks.append(doctor.check_stale_cycles(conn))
    checks.append(doctor.check_git_hooks())
    checks.append(doctor.check_codex_background_hooks())
    checks.append(doctor.check_observations(conn))
    checks.extend(doctor.check_clone_hooks())
    checks.append(doctor.check_role_log_pool_leak(conn))
    checks.append(doctor.check_canary_pool_drift())
    # Наборы ролей канарейки (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5, требование
    # 9) — рядом с остальными строками канарейки: битая ссылка набора
    # обнаруживается иначе только на самом прогоне, то есть после того, как
    # за неё заплачено попыткой.
    checks.append(doctor.check_canary_sets())
    checks.append(doctor.check_canary_trigger(conn))
    # Давность трудного класса канарейки (SPEC 01M91E2HJ8ZD6YMBJQRVQWZZN1) —
    # сразу за триггером: обе строки отвечают на «когда прогонять».
    checks.append(doctor.check_canary_escalation_template(conn))
    # Реестр живого прогона (SPEC 01M5FA4NR91PCF47SZT6V0Q9HS, требование
    # 4) — рядом со строками канарейки: только чтение, уборка — под --fix.
    checks.append(doctor.check_canary_live())
    checks.append(doctor.check_pending_notes())
    # Строки бэклога «в задаче» с завершённой задачей (SPEC
    # 01M8MXC9Q0BZDRSMPPKQQ31A9N) — рядом с удержанными записями `note`:
    # её подсказка `note --flush` ссылается на них же.
    checks.append(doctor.check_backlog_task_rows(conn))
    checks.extend(doctor.check_token_repo_scope())
    checks.extend(doctor.stack.check_stack())
    checks.extend(doctor.check_map_growth(conn))
    checks.append(doctor.check_machine_load())
    # Предел процессов шага роли (SPEC 01M6KB0FS809DG55K9A20CYKJE,
    # требование 6) — рядом с нагрузкой машины: оба о запасе машины.
    checks.append(doctor.check_role_nproc())
    checks.extend(doctor.check_suite_duration(conn))
    # Цена набора против пределов CI и локального прогона (SPEC
    # 01M6Y44ZPXPQCNYDXQG6FMZPK5, требование 7) — рядом со скоростью
    # набора: предмет тот же, длительность полного прогона.
    checks.extend(doctor.check_suite_cost(conn))
    return checks


LABELS = {"ok": "ok", "warn": "WARN", "fail": "FAIL", "skip": "skip"}


def cmd_doctor(restore: bool = False, fix: bool = False) -> None:
    """`doctor [--restore] [--fix]`: все проверки (`all_checks`); под
    `--fix` — сначала починки (игнорируемые файлы ссылок документов живых
    задач, досылка в origin коммита закрытия и ссылок документов
    незакрытых задач, мёртвые группы lease, зависшие тесты, локальный слой моделей,
    хуки защиты main), затем проверки — те же строки уже видят результат
    починок. Уборки сирот-веток `artifact/*` больше нет: ветка документов
    упразднена (ADR-0021 п.3), их разовую уборку в origin делает Оператор
    (часть в этапа 1).
    """
    conn = doctor.store.db()
    # Стоп-кран волны, часть 2 (01M1THKRK8HPXA7Y2SRB0RFTN2, требование 3):
    # первым пунктом вывода, раньше остальных проверок — Оператор обязан
    # увидеть блокирующую причину, из-за которой `run`/`auto` self сейчас
    # отказывают, до любой другой диагностики.
    wave_breaker_alerts = doctor.runner.wave_breaker_alerts_open(conn)
    if wave_breaker_alerts:
        print("СТОП-КРАН ВОЛНЫ ОТКРЫТ — run/auto self не начинают новый "
             "агентный шаг:")
        for a in wave_breaker_alerts:
            print(f"  #{a['id']} {a['message']}")
        print(f"  `artel.py alert-ack <id> \"...\"` снимет блокировку\n")
    if restore:
        print("Recovery-сверка после восстановления .artel/ из бэкапа:")
        # SPEC 01M1NSR5M5THYRC0RFWPMVE2DW, требование 3/AC-6: тот же
        # вход восстановления пула, что `catalog.cmd_init()`.
        pool_restore_msg = doctor.pool_seal.restore_pool_if_missing(conn)
        if pool_restore_msg:
            print(pool_restore_msg)
    if fix:
        print("Уборка игнорируемых файлов ссылок документов живых задач:")
        doctor._fix_ignored_artifact_files(conn)
        # Клоны проектов — раньше досылки закрытых ссылок (SPEC
        # 01M446WV7S94FTZGJCGMPJ667F, требование 4): досылка идёт в origin
        # клона, а свежий клон приносит с собой ссылки документов.
        doctor._fix_project_clones()
        # Коммит закрытия, не дошедший до origin (ADR-0021 п.3): у закрытой
        # задачи переходов больше нет, досылает его только `--fix` — до
        # `all_checks`, чтобы строка сверки ссылок видела результат.
        doctor._fix_unsent_closed_refs(conn)
        # Ссылки документов незакрытых задач, не дошедшие до origin (SPEC
        # 01M8NKD6GPKEXYKSN6N7GSSGPY, требования 4-5): отправка после записи
        # не повторяется, а у остановленного цикла новых записей нет; при
        # `conn=None` досылка ничего не делает.
        doctor._fix_unsent_open_refs(conn)
        doctor._fix_dead_lease_groups(conn)
        doctor._fix_hung_test_runs(conn)
        doctor._fix_orphan_temp_dirs()
        # Забытые стенды Compose (SPEC 01M6PAJ61DP2R2CMM71PJ8W0KF,
        # требование 14); при `conn=None` починка ничего не делает.
        doctor._fix_compose_stands(conn)
        # Мёртвые записи и метки реестра живой канарейки (SPEC
        # 01M5FA4NR91PCF47SZT6V0Q9HS, требование 4) — до `all_checks`:
        # строка `canary-live` того же прогона видит уже убранный реестр.
        doctor._fix_canary_live()
        # Автопоиск автора коммитов проектов GitLab (SPEC
        # 01M6RB74H9BDTJAA5D2S4QPK1E, требование 2) — до `all_checks`:
        # строка `project-commit-author` того же прогона видит записанное.
        print("Автор коммитов проектов по владельцу токена:")
        doctor.project_checks.fix_commit_authors()
        # Локальный слой моделей (SPEC 01M3009Y9AGGY6ZCFA7H1HJ1TD,
        # требование 7) — до `all_checks` ниже, чтобы проверка
        # «models-local» в том же прогоне уже видела положенный шаблон
        # (тот же приём, что у хуков защиты main ниже).
        doctor.fix_models_local()
        # Хуки защиты main (SPEC 01M2XMCC837R5CX9M58VARK85G, требование 4)
        # — до `all_checks` ниже, чтобы проверка «git-hooks» в том же
        # прогоне уже видела включённую защиту (AC-11).
        doctor._fix_git_hooks()
    checks = doctor.all_checks(conn)
    for c in checks:
        print(f"  [{doctor.LABELS[c.status]}] {c.name}: {c.detail}")

    triggers = doctor.alerts.open_alerts(conn, "trigger")
    if triggers:
        print("\nОткрытые триггеры (docs/triggers.md) — ack обязан нести решение:")
        for a in triggers:
            print(f"  #{a['id']} [{a['target'] or '-'}] {a['source']}: {a['message']}")

    failed = [c for c in checks if c.status == "fail"]
    if failed:
        print(f"\nDOCTOR: провалов {len(failed)} — чини по причинам выше")
        sys.exit(1)
    print("\nDOCTOR: ок")


def cmd_alert_ack(alert_id: str, resolution: str) -> None:
    conn = doctor.store.db()
    try:
        parsed_id = int(alert_id)
    except ValueError:
        sys.exit(f"alert-ack: '{alert_id}' — не номер алерта")
    error = doctor.alerts.ack(conn, parsed_id, "operator", resolution)
    if error is not None:
        sys.exit(f"alert-ack: {error}")
    print(f"alert #{parsed_id}: подтверждён")


def cmd_alert_ack_bulk(source: str | None, needle: str | None,
                       resolution: str | None, confirmed: bool) -> None:
    """`alert-ack --source <источник> --grep <подстрока> "<решение>" [--yes]`
    (SPEC 01M3YDHTY1Y67KB98FVSHREC4N, требования 4-7): открытые `incident`
    источника с подстрокой в тексте — перечнем без `--yes`, подтверждением
    каждого с `--yes`.

    `None` — аргумент не передан. Пустое или пробельное значение любого из
    трёх — отказ до чтения БД: пустая подстрока отобрала бы все `incident`
    источника, пустое решение закрыло бы пачку без следа «почему».

    Подтверждение — тот же `alerts.ack(..., "operator", resolution)`, что у
    одиночной формы: `ack_by` и текст решения совпадают байт-в-байт, отказ
    `ack` на одном алерте (его успели подтвердить между отбором и записью)
    не останавливает остальные, но даёт ненулевой код возврата.
    """
    for name, value in (("--source", source), ("--grep", needle),
                        ("текст решения", resolution)):
        if value is None or not value.strip():
            sys.exit(f"alert-ack: массовая форма требует непустой {name} — "
                     f'alert-ack --source <источник> --grep <подстрока> '
                     f'"<решение>" [--yes]')
    conn = doctor.store.db()
    incidents, skipped = doctor.alerts.bulk_ack_selection(conn, source, needle)
    print(f"alert-ack --source {source} --grep {needle!r}: отобрано открытых "
          f"incident: {len(incidents)}")
    if incidents:
        days = sorted(row["ts"][:10] for row in incidents)
        print(f"  диапазон дат: {days[0]} — {days[-1]}")
        print(f"  номера: {', '.join(str(row['id']) for row in incidents)}")
        for row in incidents:
            first_line = ((row["message"] or "").splitlines() or [""])[0]
            print(f"  #{row['id']} {row['ts']}  {first_line[:200]}")
    if skipped:
        kinds = {}
        for row in skipped:
            kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
        detail = ", ".join(f"{kind}: {n}" for kind, n in sorted(kinds.items()))
        print(f"  пропущено не-incident: {len(skipped)} ({detail}) — массовой "
              f"формой не подтверждаются, только одиночной alert-ack <id>")
    if not confirmed:
        print("предпросмотр: ничего не изменено; подтвердить — та же команда "
              "с --yes")
        return
    failures = []
    for row in incidents:
        error = doctor.alerts.ack(conn, row["id"], "operator", resolution)
        if error is not None:
            failures.append(error)
    print(f"подтверждено: {len(incidents) - len(failures)} из {len(incidents)}")
    if failures:
        sys.exit("alert-ack: не подтверждены — " + "; ".join(failures))
