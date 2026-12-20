---
task: 01MA86NQ8X24P0MBWG39B4HA7R
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

1. Решение Оператора от 20.12.2026 — вариант В. Уточнение ТЗ. В ручной приёмке различать штатный пропуск и невозможность подтвердить принадлежность копии. Снимаю прежнее ограничение «только чтение» для orchestrator/fsm.py только в _approve_acceptance и _acceptance_full_suite_ok. В tests/test_approve_acceptance_full_suite.py зона только для новых методов test_author в ApproveWithoutWorktreeTest до закрепления, без изменения существующих проверок, подготовки, помощников или импортов модуля. Место новых проверок самой классификации остаётся tests/test_workspace.py, класс OnTaskBranchTest. Учитывать действующие правила допуска и размещения. При несовместимости места остановиться до закрепления.

Расширение зон разрешено: orchestrator/fsm.py, tests/test_approve_acceptance_full_suite.py

Сохраняются границы и полномочия ТЗ на подготовку 10 случаев, приложение PLAN только для tests/test_invariants.py. Остальные указанные потребители остаются только для чтения. Не менять pull.py, удаление, правила публикации, чужие проекты и общие средства регистрации. Никакой смены действующих ожиданий.

Обычный контракт on_task_branch сохраняет три результата. Ещё нет рабочей копии — None, подтверждена своя на точной ветке — True, иная ветка либо недостоверная существующая копия — False. Для ручной приёмки предусмотреть строгую классификацию на том же решении. Для каждого снимка единственное решение, без попытки выдать ошибку за штатный пропуск повторным чтением. Не терять различие между доказанной иной веткой и ошибкой. Учитывать эквивалентность пути через системный псевдоним родителя, отличать подмену конечного объекта, сломанную регистрацию, detached HEAD и посторонний каталог.

После прежних начальных проверок до возможного использования при подтяжке main и заново после неё перед выбором дерева для полного набора отказывать на недостоверной копии. Не полагаться на первый снимок после изменения. Утрата уже подтверждённой своей ветки в ходе проверки свежести также отказ, включая исчезновение либо смену ветки. При появлении своей подтверждённой копии выполнить штатную полную проверку с PLAN. Если копия штатно отсутствует либо достоверно стоит на другой ветке и своя не утрачена, сохранить прежний именованный пропуск. Гарантия касается входа приёмки и выбора дерева. При отставании от main сохраняется отдельный риск очистки и слияния в достоверно иную ветку при самой подтяжке. Это записано для отдельной работы. Не обещать атомарности с конкурентной подменой, пересмотра реализации pull и защиты всех других команд.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| orchestrator/fsm.py, штатный пропуск | Подставленный False, явная запись о пропуске и допустимый переход, orchestrator/fsm.py:1760 | остаётся | tests/test_approve_acceptance_full_suite.py:184 | Сохранить сценарий и текстовую диагностику, различать ошибку и иную ветку |
| orchestrator/fsm.py, своя ветка | Красная проверка блокирует приёмку, orchestrator/fsm.py:1775 | остаётся | tests/test_approve_acceptance_full_suite.py:96 | Сохранить отказ и состояние |
| orchestrator/fsm.py, своя ветка | Успешный прогон переводит в merge_gate, orchestrator/fsm.py:1847 | остаётся | tests/test_approve_acceptance_full_suite.py:130 | Без изменения |
| orchestrator/fsm.py, контролируемое принятие красного прогона | Явное основание и журнал, orchestrator/fsm.py:1754 | остаётся | tests/test_approve_acceptance_full_suite.py:146 | Сохранить прежнюю обработку результатов. Не принимать флагом ошибки принадлежности, наложения PLAN и NOT_STARTED |
| orchestrator/fsm.py, принятие зелёного | Основание флага не записывается при зелёном, orchestrator/fsm.py:1754 | остаётся | tests/test_approve_acceptance_full_suite.py:164 | Без изменения |
| orchestrator/fsm.py, вход до проверки свежести | Новое требование — отказ при недостоверной копии, не выдавать пропуск за проверку, orchestrator/fsm.py:1835 | остаётся | не покрыто | ок при условии: отдельный AC на отказ до pull, без прогона, публикации и перехода, с причиной в журнале и сообщении, с флагом и без него |
| orchestrator/fsm.py, повторная сверка | Новое требование — не потерять проверку PLAN при сбое или утрате своей копии, orchestrator/fsm.py:1771 | остаётся | не покрыто | ок при условии: отдельный AC на отказ после pull с теми же последствиями и обоими значениями флага, без ложного пропуска |
| orchestrator/fsm.py, появившаяся копия | Полное дерево с приложениями PLAN обязательно для своей копии, orchestrator/fsm.py:1775 | остаётся | не покрыто | ок при условии: AC на переход к своей копии и невозможность принять отказ наложения PLAN через --accept-red |
| tests/test_approve_acceptance_full_suite.py, добавление методов | Сохранность имеющихся проверок, в частности tests/test_approve_acceptance_full_suite.py:184 | остаётся | tests/test_approve_acceptance_full_suite.py:184 | Только добавление новых проверок реакции команды, не изменять старые методы. Не подменять проверяемое решение в сквозном различающем случае |
| orchestrator/fsm.py | Отметки ручной приёмки проверяются до подтяжки, orchestrator/fsm.py:1830 | остаётся | tests/test_fsm.py:64 | Не менять |
| orchestrator/fsm.py | Конфликт подтяжки переводит в escalated, orchestrator/fsm.py:1835 | остаётся | tests/test_branch_freshness_gate.py:422 | Не менять |
| orchestrator/fsm.py | Изменённый файл удерживает приёмку, orchestrator/fsm.py:1841 | остаётся | tests/test_long_lived_transitions.py:468 | Не менять |
| orchestrator/fsm.py | Совпадение манифеста проходит свой гейт, orchestrator/fsm.py:1841 | остаётся | tests/test_long_lived_transitions.py:490 | Не менять |
| orchestrator/fsm.py | Подсказка о флаге после красного прогона, orchestrator/fsm.py:1816 | остаётся | tests/test_approve_acceptance_full_suite.py:118 | Не менять |
| orchestrator/fsm.py | Флаг не снимает NOT_STARTED, orchestrator/fsm.py:1795 | остаётся | tests/test_suite_lock.py:214 | Не менять |
| orchestrator/fsm.py | Отказ наложения PLAN блокирует приёмку, orchestrator/fsm.py:1775 | остаётся | tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py:679 | Не менять |
| orchestrator/fsm.py | Приёмка не проходит при отказе Git при наложении, orchestrator/fsm.py:1775 | остаётся | tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py:731 | Не менять |
| orchestrator/fsm.py | Свежая проверка заменяет сохранённую, orchestrator/fsm.py:1847 | остаётся | tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py:298 | Не менять |
| orchestrator/fsm.py | Сохранён порядок отправки перед чтением CI, orchestrator/fsm.py:1847 | остаётся | tests/test_acceptance_branch_publication.py:437 | Не менять |
| orchestrator/fsm.py | Неподтверждённый коммит, отказ без побочных эффектов, orchestrator/fsm.py:1847 | остаётся | tests/test_acceptance_branch_publication.py:486 | Не менять |
| orchestrator/fsm.py, Отсутствие | Проверка копии, orchestrator/fsm.py:1760 | остаётся | не покрыто | ок при условии: AC на следующий исход — при None без утраты своей ветки прежний именованный пропуск и допустимый переход |
| orchestrator/fsm.py, Иная ветка | Проверка копии, orchestrator/fsm.py:1760 | остаётся | не покрыто | ок при условии: AC на следующий исход — распознать действительную иную ветку отдельно от ошибок, сохранить именованный пропуск при свежей базе и без потери подтверждённой своей ветки |
| orchestrator/fsm.py, Утрата | Новое требование к проверке копии, orchestrator/fsm.py:1760 | остаётся | не покрыто | ок при условии: AC на следующий исход — после утраты своей копии удержать приёмку без пропуска, в том числе с флагом |

Вывод. Мандат ограничен двумя названными зонами. Включить обязательные проверки из строк с условиями в критерии SPEC, до закрепления их пишет test_author. Не повторять уже проверенные свойства. Проверить, что старый mock on_task_branch из setUp не скрывает различающий вход. Указать результат каждой новой проверки на базе и соблюсти лимиты сценариев.

Независимая проверка: документы 8a95da0983b50f9a7a15761217dd913cc9e8df06 и код 890d1cae. По замечаниям уточнены границы подтяжки, флага и случаев пропуска. Обосновать число изменённых и новых функций-сценариев и вариантов по существу, включая наследование, помощников, реальные Git-процессы и десять адаптируемых случаев. Не полагаться на неполноту статического счётчика. Если нужно превышение обычного предела, в SPEC мотивировать минимальный точный предел для решения на гейте SPEC. Этот ответ сам по себе предел не увеличивает. Где допускается, использовать разовые свидетельства однократных фактов.

2. Обновлённый D1 по фактической базе приведён ниже. Для проверки совместимости использован временный вариант, не обязательная реализация. Доказательство не подменяет проверку самой поставки на приёмке.

## №4а. D1, вариант В, 20 декабря

Исполнитель — сессия при Операторе, по отдельному разрешению. Версия Пульта на проверенном пине 2ad8627a7ba9ce31ab957c54721d04a7b965741d. Оба сравниваемых дерева кода и тестов взяты с фактической базы задачи 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Это отдельный локальный опыт, пин не сдвигался. Предыдущее доказательство из ТЗ на 13 000 тестов с диффом SHA256 1cd40fbdd8469d1eb76f3c52f14bc67c1e5c63f14771d471539e7a988cb93c4f не переносится на базу задачи. На 890d1cae исходный вариант также отдельно проходил весь набор, но пропускал проверку PLAN при добавленном отказе чтения общего каталога. Для этого ответа использована ровно та же чистая база 890d1cae из полного парного опыта и полный новый опыт с расширенным условием в workspace.py и fsm.py. Подготовка всех десяти случаев побайтно прежняя, SHA256 блока правки стендов 041bb6cdc594fb3b68afd800d00efaf6ef1713fea23b166f2b5c98021017481e. Временное наложение в копии включает подготовку из tests/test_invariants.py для проверки эффекта PLAN. Ни готового PLAN, ни зафиксированной планки пока нет.

Раздельные локальные клоны git clone -q --no-local --single-branch --branch task/01ma86nq8x24p0mbwg39b4ha7r-4a-prinadlezhnost-rabochey-ko из клона проекта. git branch -m main, git rev-parse HEAD равен базе. Origin заменён локальным bare-репозиторием, отдельный HOME, GIT_CONFIG_NOSYSTEM=1, роли и внешние сервисы не запускались. В опыте git apply probe.diff. До и после каждой части сверены git diff HEAD и git show-ref. Приложен фактический git diff HEAD, SHA256 31d68cecc3d3ca4ca661d09815036816491fb79f4199780d0234ae220d7a5589. Чистая база с пустым диффом.
Команды через .artel/venv/bin/python3. На каждом дереве python3 -m pytest -q -p no:cacheprovider --collect-only tests/ и то же для каждого @partN.txt, списки файлов по scripts.ci_suite_parts.select(tree,N,4). Четыре части по очереди под общим замком python3 orchestrator/artel.py suite-lock --reason "D1-own 890d1cae <base/probe> N/4" -- <запуск в изолированном клоне>. Внутри python3 -m pytest @partN.txt -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 --junitxml=partN.xml. При занятом замке ожидание до начала, отказ не засчитывался как прогон.

Сверка идентификаторов collect-only с кратностью полного состава, объединения четырёх частей и всех выполненных записей JUnit по каждой части и обоим деревьям успешна. На каждом 13 126 passed, 5 skipped. Общие падения [], только база [], только опыт [], ошибки []. Пропущенные случаи не доказывают проверяемые свойства. Результаты и причины пропусков ниже.
probe full 13131
1 2742 log 2740 passed, 2 skipped, 1689 subtests passed in 255.29s (0:04:15)
2 3461 log 3461 passed, 3479 subtests passed in 359.81s (0:05:59)
3 3510 log 3508 passed, 2 skipped, 1611 subtests passed in 313.80s (0:05:13)
4 3418 log 3417 passed, 1 skipped, 2667 subtests passed in 253.68s (0:04:13)
base full 13131
1 2742 log 2740 passed, 2 skipped, 1688 subtests passed in 245.91s (0:04:05)
2 3461 log 3461 passed, 3479 subtests passed in 360.49s (0:06:00)
3 3510 log 3508 passed, 2 skipped, 1612 subtests passed in 307.93s (0:05:07)
4 3418 log 3417 passed, 1 skipped, 2667 subtests passed in 241.77s (0:04:01)
same collection and completed case counts, including repetitions.
probe-only
base-only
both
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc точный источник /proc есть только на Linux
skip tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc точный источник /proc есть только на Linux
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci] в реестре forge нет хостинга без job_test_report
skip tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI
probe.diff 47926af4ff63b28f1473c17f986f4d3fb5953ae5061648a0eae80009a3e4c3d5
probe/applied.diff 31d68cecc3d3ca4ca661d09815036816491fb79f4199780d0234ae220d7a5589
base/applied.diff e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
suite.py be07268526670d4d5dcc6a1354fccbe5b295d05059f68aef6518ff9950d1dfae

Ограничения. Разбиение не проверяет единый запуск с другим порядком и взаимодействие между частями. Счётчики подтестов pytest не являются отдельными идентификаторами collect-only. Счётчики успешных подтестов по сравнению с базой расходятся на +1 в первой части и −1 в третьей, причина на всём дереве не установлена. Числа приведены по частям, из совпадения основных тестов не следует тождество всех подтестов.
Для дополнительной сверки python3 check-files.py 890d1cae… выполняет на каждом дереве pytest.main с -q -s -p no:cacheprovider -p no:xdist --tb=short и перечисленными файлами, python3 compare-files.py сравнивает счётчики записей pytest_runtest_logreport фазы call. В отдельном парном прогоне восьми файлов (четыре файла стендов, tests/test_workspace.py, tests/test_approve_acceptance_full_suite.py и два новых файла тестов из №561 и №562) совпали все 479 тестов по ID и успешным исходам и 1257 подтестов по идентификаторам, контексту, статусу и кратности.

Отдельно python3 direct.py 890d1cae… и python3 control-fsm.py 890d1cae… в локальных копиях без публикаций. Для on_task_branch использованы временная регистрация Git, символическая ссылка на родительский каталог, отдельный репозиторий, неподтверждённые сведения о корне и общем каталоге, простая директория и внесённые ошибки чтения. Результаты:
base absent codex/test None
base valid codex/test True
base valid codex/other False
base detached codex/test False
base independent codex/test None
base alias True
base read-error None
base common-mismatch True
base root-mismatch True
base plain None
base missing-reg None
probe absent codex/test None
probe valid codex/test True
probe valid codex/other False
probe detached codex/test False
probe independent codex/test False
probe alias True
probe read-error False
probe common-mismatch False
probe root-mismatch False
probe plain False
probe missing-reg False

Ручная приёмка проверена вызовом _approve_acceptance в изоляции с заменами проверки ручных отметок, подтяжки, журнала, перехода, снятия черновика и с принудительным отказом наложения PLAN. Каждый из десяти входов проверен без флага и с основанием --accept-red. main означает число обращений к подставленной подтяжке, plan — к наложению, moved — к set_state, publish — к undraft_mr, а не отправку HEAD. changed меняет ожидаемую ветку, lost/new подставляют другой путь. В broken_before/after чистая база не выполняет нового чтения и доходит до отказа PLAN. Не доказаны реальная подтяжка, фактическое переключение Git, публикация, гонки или успешная приёмка с настоящим PLAN. Ниже результаты:
base broken_before flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
base broken_after flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
base absent flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base independent flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base detached flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base another flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base good flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
base lost flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base new flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
base changed flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base broken_before flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
base broken_after flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
base absent flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base independent flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base detached flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base another flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base good flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
base lost flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
base new flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
base changed flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
probe broken_before flag False main 0 plan 0 moved 0 publish 0 record approve отклонён
probe broken_after flag False main 1 plan 0 moved 0 publish 0 record approve отклонён
probe absent flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
probe independent flag False main 0 plan 0 moved 0 publish 0 record approve отклонён
probe detached flag False main 0 plan 0 moved 0 publish 0 record approve отклонён
probe another flag False main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
probe good flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
probe lost flag False main 1 plan 0 moved 0 publish 0 record approve отклонён
probe new flag False main 1 plan 1 moved 0 publish 0 record approve отклонён
probe changed flag False main 1 plan 0 moved 0 publish 0 record approve отклонён
probe broken_before flag True main 0 plan 0 moved 0 publish 0 record approve отклонён
probe broken_after flag True main 1 plan 0 moved 0 publish 0 record approve отклонён
probe absent flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
probe independent flag True main 0 plan 0 moved 0 publish 0 record approve отклонён
probe detached flag True main 0 plan 0 moved 0 publish 0 record approve отклонён
probe another flag True main 1 plan 0 moved 1 publish 1 record полный набор не проверен — worktree не заведён
probe good flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
probe lost flag True main 1 plan 0 moved 0 publish 0 record approve отклонён
probe new flag True main 1 plan 1 moved 0 publish 0 record approve отклонён
probe changed flag True main 1 plan 0 moved 0 publish 0 record approve отклонён

Полный дифф диагностической копии:
```diff
diff --git a/orchestrator/fsm.py b/orchestrator/fsm.py
index 10ac9419..f9ff3315 100644
--- a/orchestrator/fsm.py
+++ b/orchestrator/fsm.py
@@ -1729,7 +1729,7 @@ def _approve_spec_gate(conn, task_id: str, t, state: str, sid: str,
 
 def _acceptance_full_suite_ok(conn, task_id: str, t,
                               accept_red: str | None,
-                              fresh_suite: bool = False) -> bool:
+                              fresh_suite: bool = False, *, previously_own=False) -> bool:
     """Прогон полного набора tests/ в worktree ветки задачи на `approve`
     из `acceptance` (SPEC 01M3FQ3JVC3DGGM33XCX8TC7ME, требования 6-8);
     `True` — приёмку можно проводить дальше.
@@ -1757,9 +1757,18 @@ def _acceptance_full_suite_ok(conn, task_id: str, t,
     уходят основание Оператора, имена упавших тестов и итоговая строка
     pytest — что именно приняли и на каком основании (требование 8).
     """
-    wt_root = (workspace.path(task_id)
-              if workspace.on_task_branch(task_id, t["branch"]) is True
-              else None)
+    try:
+        verified = workspace.on_task_branch(task_id, t["branch"], strict=True)
+    except workspace.UntrustedCopy as exc:
+        store.journal(conn, task_id, "operator", "approve отклонён", str(exc))
+        print(f"[{task_id}] approve отклонён: {exc}")
+        return False
+    if previously_own and verified is not True:
+        detail = "потеряна собственная копия после проверки свежести"
+        store.journal(conn, task_id, "operator", "approve отклонён", detail)
+        print(f"[{task_id}] approve отклонён: {detail}")
+        return False
+    wt_root = workspace.path(task_id) if verified is True else None
     if wt_root is None:
         detail = (f"worktree задачи не заведён или стоит не на ветке "
                   f"{t['branch']} — прогон полного набора tests/ пропущен")
@@ -1829,6 +1838,12 @@ def _approve_acceptance(conn, task_id: str, t, state: str, sid: str,
     from . import manual_check
     if manual_check.approve_refuses(conn, task_id, t):
         return
+    try:
+        verified = workspace.on_task_branch(task_id, t["branch"], strict=True)
+    except workspace.UntrustedCopy as exc:
+        store.journal(conn, task_id, "operator", "approve отклонён", str(exc))
+        print(f"[{task_id}] approve отклонён: {exc}")
+        return
     # Сверка свежести ветки до гейта (SPEC T051, требования 1, 4):
     # тот же узел, что и на входе в review — approve не выносит на
     # merge_gate срез, который мог устареть, пока задача ждала приёмки.
@@ -1844,7 +1859,7 @@ def _approve_acceptance(conn, task_id: str, t, state: str, sid: str,
     # Полный набор tests/ — ПОСЛЕ подтяжки main (SPEC
     # 01M3FQ3JVC3DGGM33XCX8TC7ME, требование 6): гонять его до неё значило
     # бы проверять срез, которого на merge_gate уже не будет.
-    if not _acceptance_full_suite_ok(conn, task_id, t, accept_red, fresh_suite):
+    if not _acceptance_full_suite_ok(conn, task_id, t, accept_red, fresh_suite, previously_own=verified is True):
         return
     store.set_state(conn, task_id, "merge_gate", "operator",
                     expected_state=state, detail="приёмка пройдена")
diff --git a/orchestrator/workspace.py b/orchestrator/workspace.py
index afa8773a..08adb1ad 100644
--- a/orchestrator/workspace.py
+++ b/orchestrator/workspace.py
@@ -491,18 +491,54 @@ def _inherited_excludes(wt_path: Path, exclude: Path) -> str:
     return text if text.endswith("\n") or not text else text + "\n"
 
 
-def on_task_branch(task_id: str, branch: str,
-                   target: str | None = None) -> bool | None:
-    """True/False — рабочая копия существует и стоит/не стоит на ветке
-    задачи; `None` — ещё не заведена (сверять не с чем, AC-8 T045)."""
+class UntrustedCopy(Exception):
+    pass
+
+
+def on_task_branch(task_id: str, branch: str, target: str | None = None,
+                   *, strict: bool = False) -> bool | None:
     target = target or task_target(task_id)
     wt_path = path(task_id, target)
-    if not _registered(repo(target), wt_path):
-        return None
-    res = gitcmd.in_repo(wt_path, "rev-parse", "--abbrev-ref", "HEAD")
-    if res is None or res.returncode != 0:
-        return None
-    return res.stdout.strip() == branch
+    clone = repo(target)
+
+    def reject():
+        if strict:
+            raise UntrustedCopy("не подтверждена принадлежность рабочей копии")
+        return False
+
+    try:
+        registered = _registered(clone, wt_path)
+        try:
+            wt_path.lstat()
+        except FileNotFoundError:
+            return reject() if registered else None
+        if not registered or wt_path.is_symlink():
+            return reject()
+        for root in (clone, wt_path):
+            info = gitcmd.in_repo(root, "rev-parse", "--path-format=absolute",
+                                  "--git-common-dir", "--show-toplevel")
+            if info is None or info.returncode != 0:
+                return reject()
+            common, top = info.stdout.splitlines()
+            if (Path(common).resolve(strict=True) != (clone / ".git").resolve(strict=True)
+                    or Path(top).resolve(strict=True) != root.resolve(strict=True)):
+                return reject()
+        real = wt_path.resolve(strict=True)
+        link = (real / ".git").read_text().rstrip("\n")
+        if not link.startswith("gitdir: "):
+            return reject()
+        admin = (real / link[8:]).resolve(strict=True)
+        if admin.parent != (clone / ".git" / "worktrees").resolve(strict=True):
+            return reject()
+        reverse = (admin / "gitdir").read_text().rstrip("\n")
+        if (admin / reverse).resolve(strict=True) != real / ".git":
+            return reject()
+        ref = gitcmd.in_repo(wt_path, "symbolic-ref", "-q", "HEAD")
+        if ref is None or ref.returncode != 0 or not ref.stdout.startswith("refs/heads/"):
+            return reject()
+        return ref.stdout.rstrip("\n") == "refs/heads/" + branch
+    except (ValueError, RuntimeError, OSError):
+        return reject()
 
 
 def remove(task_id: str, target: str | None = None) -> str:
diff --git a/tests/test_auto_cycle.py b/tests/test_auto_cycle.py
index d8077668..f31ea07e 100644
--- a/tests/test_auto_cycle.py
+++ b/tests/test_auto_cycle.py
@@ -490,6 +490,7 @@ class AutoStopsWhereTheOperatorIsNeededTest(AutoCycleTest):
         Операторе вместо возврата в `in_dev` к шагу developer — задача не
         доходит до `acceptance` за четыре агентских шага.
         """
+        _registered_task_fixture(self)
         self.patch_object(ci, "verifying_status",
                           lambda branch, repo=None: (ci.VERIFYING_GREEN,
                                           "CI коммита aaaaaaaa зелёный (2 проверок)"))
@@ -1827,5 +1828,33 @@ class PreAdvanceMandateRefusalRepeatTest(AutoCycleTest):
         self.assertIsInstance(first, auto.Stop)
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_invariants.py b/tests/test_invariants.py
index 96b7be93..c56b1569 100644
--- a/tests/test_invariants.py
+++ b/tests/test_invariants.py
@@ -1148,6 +1148,10 @@ class FreshVerdictGuardsAcceptanceTest(FsmTest):
     tests/test_review_freshness.py.
     """
 
+    def setUp(self):
+        super().setUp()
+        _registered_task_fixture(self)
+
     def test_every_return_to_dev_requires_a_new_verdict(self):
         """Требование 2.2: путь SPEC → ревью → приёмка → возврат → ревью."""
         self.write_spec("ready")
@@ -1689,6 +1693,8 @@ class CountersNeverResetTest(FsmTest):
         patcher = patch_sleep(runner, lambda _: None)
         patcher.start()
         self.addCleanup(patcher.stop)
+        if self._testMethodName == "test_no_transition_of_the_full_cycle_resets_a_counter":
+            _registered_task_fixture(self)
 
     def counters(self) -> dict:
         row = self.task_row()
@@ -2723,6 +2729,34 @@ class StdlibOnlyImportsInvariantTest(unittest.TestCase):
             f"{clean_violations}")
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
 
diff --git a/tests/test_review_freshness.py b/tests/test_review_freshness.py
index 6099fb49..bf648756 100644
--- a/tests/test_review_freshness.py
+++ b/tests/test_review_freshness.py
@@ -258,6 +258,7 @@ class ReviewFreshnessScenarioTest(unittest.TestCase):
         применим к `acceptance` — та же проверка «возврат требует нового
         вердикта», без необходимости зеленить CI веткой.
         """
+        _registered_task_fixture(self)
         self.write_review("approved", 1)
         self.capture(fsm.cmd_advance, self.TASK)
         self.assertEqual(self.task_row()["state"], "acceptance")
@@ -375,5 +376,33 @@ class MigrationTest(unittest.TestCase):
         self.assertEqual(row["reviewed_iter"], 0)
 
 
+def _registered_task_fixture(case):
+    from orchestrator import workspace as ws
+    from tests.sandbox import _REAL_RUN
+    from unittest.mock import patch
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        _REAL_RUN(["git", "init", "-q", "-b", "main", str(clone)], check=True)
+    _REAL_RUN(["git", "-C", str(clone), "worktree", "add", "-q",
+               "--orphan", "-b", branch, str(wt)], check=True)
+    previous = gitcmd.in_repo
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--abbrev-ref", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir", "--show-toplevel"),
+        ):
+            return _REAL_RUN(["git", "-C", str(root), *args], capture_output=True, text=True)
+        return previous(root, *args, **kwargs)
+    source = patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
diff --git a/tests/test_review_package.py b/tests/test_review_package.py
index 107aac39..739b8c36 100644
--- a/tests/test_review_package.py
+++ b/tests/test_review_package.py
@@ -1145,8 +1145,12 @@ class CmdRunReviewPackageTest(unittest.TestCase):
         автокоммитом PLAN.md из каталога документов — и тест покраснеет."""
         # Рабочая копия задачи в области проекта (ADR-0021 п.1, этап 2):
         # `workspace.ensure` подменена, каталог чекпоинту заводим сами.
-        workspace.path(self.TASK).mkdir(parents=True)
-        _, argv = self.run_agent("in_dev")
+        prepare = workspace.ensure
+        def create(task_id, branch):
+            workspace.path(task_id).mkdir(parents=True, exist_ok=True)
+            return prepare(task_id, branch)
+        with mock.patch.object(workspace, "ensure", create):
+            _, argv = self.run_agent("in_dev")
 
         self.assertNotIn("--- РЕВЬЮ-ПАКЕТ ---", self.prompt())
         self.assertEqual(self.journal_details("ревью-пакет собран"), [])
```
