---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/manual_check.py, orchestrator/fsm.py, orchestrator/fsm_autogate.py, orchestrator/artel.py, tests/test_manual_check.py, tests/test_fsm.py, tests/test_fsm_autogate.py, tests/test_artel.py, tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py, tests/sandbox.py, tests/merge_outcome_sandbox.py, tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py, tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_approve_acceptance_full_suite.py, tests/test_merge_outcome_module.py, tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py, tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py, tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py, tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py, tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py, tests/test_branch_freshness_gate.py, tests/test_suite_lock.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py, tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py, tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py, tests/test_merge_after_module.py
budget_usd: 95
---

# SPEC: отметка исполнения manual-критерия — условие approve на приёмке и на гейте мержа

## Контекст
Инцидент 03.12: задача 01M8VV01D603MQRM85DR0GEBW7 смержена без исполнения
ручного критерия AC-1 (пометка планки `# AC-1: manual — …`): `approve`
Оператора провёл её `acceptance -> merge_gate -> done`, и ни один шаг не
спросил о manual-критерии — повтор урока T020. Автогейт приёмки при
manual-критерии отказывает (`orchestrator/fsm_autogate.py:392`), но ручной
путь (`orchestrator/fsm.py:1718` `_approve_acceptance`,
`orchestrator/fsm.py:1758` `_approve_merge_gate`) этого не проверяет.
Задача вводит команду Оператора `manual-check`, которая пишет в журнал
задачи итог ручной проверки по голове кодовой ветки, и делает отметку
`pass` по каждому manual-критерию планки условием `approve` на приёмке и на
гейте мержа. Отметка — заявление Оператора, не доказательство проверки:
механизм лишь не пускает `approve` без такого заявления и привязывает
заявление к текущему коду задачи (голове кодовой ветки и sha, от которых до
неё дошли только слияниями-подтяжками main).

## Требования

1. Новая открытая функция
   `fsm_autogate.acceptance_manual_numbers(conn, task_id: str, t) -> tuple[list[int], str | None]`
   — отсортированные номера manual-критериев планки задачи и причина, по
   которой планку не удалось прочитать полностью (`None` — прочитана).
   Чтение — тем же путём, что условие «а» автогейта, в таком порядке
   (решение Оператора на гейте SPEC 03.12, второе решение, №4):
   1) правило планки `_plank_rule`; правило не построено (`rule.refusal`) —
   `([], <причина правила>)`;
   2) артефактная ветка — `artifact_source.resolve`; текст
   `tasks/<id>/SPEC.md` этой ветки (`artifact_branch.show`) не прочитан
   (`None`) — `([], <причина>)`, причина содержит «SPEC.md не прочитан»;
   `guard.requires_ac_markup(<frontmatter SPEC>)` ложно — `([], None)`,
   планка не читается. Это тот же предикат законно пустой планки, что
   держат `orchestrator/pull.py:651` и `orchestrator/fsm.py:1462–1465`:
   SPEC с непустым `skip_tests` либо SPEC с `schema_version` ниже 2;
   3) тексты планки — `_plank_sources` с правилом `None` для правила по
   умолчанию и с правилом иначе; пометки — `guard.scan_ac_content`.
   Причина отказа `_plank_sources` возвращается вторым элементом вместе с
   уже прочитанными номерами. Вид `skip`, `escalate`, `ci` в номера не
   входит. Чтение закрыто на отказ (решение Оператора на гейте SPEC 03.12,
   решение 1): причина (второй элемент, непустая строка) возвращается и
   тогда, когда планка пуста, когда `ls_tree` не ответил (`None`; сейчас
   `orchestrator/fsm_autogate.py:150` молча заменяет его пустым списком) и
   когда текст хотя бы одного файла планки не прочитан (`show` вернул
   `None`; сейчас `orchestrator/fsm_autogate.py:161` такой файл молча
   пропускает) — с путём этого файла. «Планка пуста» — то же условие, по
   которому отказывает автогейт (`orchestrator/fsm_autogate.py:388`,
   `not has_files`): нет ни разовых файлов, ни прочитанных долгоживущих
   текстов (`orchestrator/fsm_autogate.py:176`). Задача с
   `tests_locked_sha`, пустым разовым каталогом и прочитанными
   долгоживущими текстами — их номера manual (или `[]`) без причины
   (второе решение гейта, №3). Поведение `_plank_sources` для автогейта и
   прочих вызывающих не меняется. `_acceptance_manual_criteria`,
   `_autogate_conditions`, запись «приёмка: что проверит approve» не
   меняются.
2. Новый модуль `orchestrator/manual_check.py`. Модуль `fsm_autogate` он
   импортирует на уровне модуля и зовёт `fsm_autogate.acceptance_manual_numbers`
   через атрибут модуля, `head_chain` — через имя своего модуля (тесты
   подменяют их через атрибут). Состав:
   - `MARK_ACTION = "manual-check: отметка критерия"` — действие записи
     журнала; `VISIT_ACTION = "state -> acceptance"` — начало визита приёмки.
   - `mark_detail(number: int, result: str, sha: str, summary: str) -> str` —
     `AC-<number> <result> по sha <sha>: <summary>`.
   - `chain(rev_list: str) -> list[str]` — разбор вывода
     `git rev-list --first-parent --parents <ветка>` (строка: sha коммита,
     затем sha родителей): sha с первой строки по порядку, пока коммит
     строки — слияние (два родителя и больше); первый коммит не-слияние
     включается, и разбор останавливается. Пустой вывод — `[]`.
   - `head_chain(task_id: str, branch: str) -> list[str]` — `chain` от вывода
     `gitcmd.in_repo(workspace.task_repo(task_id), "rev-list", "--first-parent", "--parents", "--max-count=100", branch)`;
     git не ответил (`None` или ненулевой код) — `[]`.
   - `refusal(manual_ns: list[int], steps: list, chain: list[str]) -> str | None`
     — чистая функция решения. `steps` — записи журнала по порядку (поля
     `actor`, `action`, `detail`). Учитываются только записи с действием
     `MARK_ACTION` и исполнителем `operator`, с sha из `chain`; прочие
     записи (в том числе «lease взят»/«lease снят») в расчёт не входят. Есть
     запись `VISIT_ACTION` — учитываются только отметки после последней
     такой записи; нет — все отметки задачи. Для каждого номера из
     `manual_ns` берётся последняя учтённая отметка. `manual_ns` пуст —
     `None` (без обращения к `chain`). `chain` пуст — «голова кодовой ветки
     не прочитана — отметки manual-критериев не сверены». Иначе причина
     собирается из частей через «; »: сначала для каждого критерия с
     последней отметкой `fail` — «manual-критерий AC-<n> отмечен fail по sha
     <sha>: <итог>», затем, если есть критерии без отметки, —
     «manual-критерии без отметки pass на голове <chain[0]>: AC-<n>, AC-<m>».
     Нет ни одной части — `None`.
   - `pending(conn, task_id: str, t) -> tuple[list[int], str, str | None]`
     (решение Оператора на гейте SPEC 03.12, решение 2) — единый источник
     состояния отметок: (отсортированные номера manual-критериев планки без
     последней учтённой по правилу `refusal` отметки `pass` — критерий с
     последней отметкой `fail` в них входит; полный sha головы `chain[0]`
     или пустая строка; причина чтения планки). Читает
     `fsm_autogate.acceptance_manual_numbers`, `store.task_steps(conn, task_id)`
     и `head_chain(task_id, t["branch"])`. Причина чтения есть —
     `([], "", <причина>)` без чтения головы; manual-критериев нет —
     `([], "", None)` без чтения головы; цепочка пуста — (все номера
     manual-критериев, `""`, `None`).
   - `approve_refusal(conn, task_id: str, t) -> str | None` — причина чтения
     есть — «manual-критерии планки не прочитаны: <причина>»; номеров
     manual-критериев нет — `None` без чтения головы; иначе — текст
     `refusal(номера manual-критериев, журнал, цепочка)`. Строку причины
     `approve_refusal` никто не разбирает.
   - `pending` и `approve_refusal` строятся одним внутренним помощником
     (второе решение гейта, №4; имя — на выбор разработчика): он один раз
     читает номера manual-критериев, журнал и цепочку и даёт номера без
     `pass`, голову и причину чтения; `pending` возвращает их,
     `approve_refusal` собирает из того же прочтения текст отказа.
   - `approve_refuses(conn, task_id: str, t) -> bool` — причину берёт
     вызовом `approve_refusal(conn, task_id, t)`, а номера и голову
     подсказки (только при причине) — вызовом `pending(conn, task_id, t)`;
     обе функции зовутся по имени модуля `manual_check`, не через
     внутренний помощник напрямую, чтобы тесты подменяли их через атрибут
     модуля. При причине: запись журнала исполнителем `operator`, действие
     «approve отклонён», деталь — причина; печать «[<id>] approve отклонён:
     <причина>» и подсказок с подставленными значениями (полный id задачи,
     номер каждого критерия без отметки `pass` и полный sha головы — оба из
     `pending`, не из разбора строки причины): по
     строке «  исполни критерий и отметь: artel.py manual-check <id> AC-<n>
     <sha> pass "<итог>"» на каждый такой критерий (шаблоном остаётся только
     текст итога) и «  либо верни задачу: artel.py reject <id> "<причина>"»;
     при пустой цепочке или причине чтения планки — только подсказка о
     `reject`. Возврат `True`. Причины нет — ничего не пишет, `False`.
   - `cmd_manual_check(task_id: str, ac: str, sha: str, result: str, summary: str, session_id: str | None = None) -> None`
     — команда Оператора. Признак роли (`runner.in_role_environment()`)
     проверяется первым, ДО взятия блокировки задачи: отказ «[<id>]
     manual-check: отказ — команда недоступна процессу роли», в журнал не
     пишется ничего, в том числе «lease взят». Дальше — через
     `lease.run_task_command`. Отказы — `SystemExit` с текстом «[<id>]
     manual-check: отказ — <причина>», без записи `MARK_ACTION`, в таком
     порядке: состояние не `acceptance` и не `merge_gate` — «применима только
     в acceptance и merge_gate (сейчас <состояние>)»; `ac` не вида
     `AC-<номер>` — «критерий задаётся как AC-<номер>»; `result` не `pass` и
     не `fail` — «итог — pass или fail»; `summary.strip()` пуст — «итог
     проверки пуст»; причина чтения планки — «manual-критерии планки не
     прочитаны: <причина>»; номер не из `acceptance_manual_numbers` —
     «AC-<n> не manual-критерий планки (manual: AC-…)», при пустом списке —
     «(manual-критериев нет)»; `head_chain` пуст — «голова кодовой ветки не
     прочитана»; `sha` короче 7 символов или не начало головы `chain[0]` —
     «отметка для другой головы: <sha> — текущая голова <голова>». Успех —
     запись журнала исполнителем `operator`, действие `MARK_ACTION`, деталь
     `mark_detail(n, result, <полный sha головы>, summary.strip())`; печать
     «[<id>] AC-<n> отмечен <result> по sha <голова>».
3. `fsm`: первым действием `_approve_acceptance` (до подтяжки main) и первым
   действием `_approve_merge_gate` (до зависимостей мержа) —
   `if manual_check.approve_refuses(conn, task_id, t): return`. Задача
   остаётся в своём состоянии. Флаги `approve` (`--accept-red`,
   `--fixes-main`, `--fresh-suite`, `--during-canary`) отказ не снимают.
   Импорт модуля — внутри функций, если модульный импорт даёт цикл.
4. `artel.py`: модуль `manual_check` — в модульном импорте рядом с прочими
   модулями команд; ключ `manual-check` в таблице диспетчера —
   `manual_check.cmd_manual_check` с ровно пятью позиционными аргументами
   `<id> AC-<n> <sha> pass|fail "<итог>"`, иное число — «Использование:
   manual-check <id> AC-<n> <sha> pass|fail "<итог>"»; строка в блоке
   «Команды:» справки и абзац о команде в докстринге рядом с абзацем о
   `verify-ok`. В белый список ролей (`_ROLE_ALLOWED_COMMANDS`) команда не
   входит.
5. Правка существующего теста
   `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`:
   до вызова `approve` стенда добавляются вызовы команды пульта
   `manual-check <id> AC-<n> <голова кодовой ветки задачи> pass "<итог>"` —
   по одному на каждую пометку manual планки (AC-90 … AC-<89+manual>; при
   нуле пометок вызовов нет). Голова кодовой ветки читается git-помощником
   самого стенда; успешный выход каждого вызова утверждается. Меняется
   только это. Не меняются: сборка задачи и планки, случайные числа и их
   диапазоны, вызов `approve`, все утверждения теста (в том числе строка
   RETRO «{tests} тест(ов), {manual} manual, 0 skip»), прочие функции файла
   — кроме декоратора подмены на `ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses`
   по требованию 7 (четвёртое решение гейта SPEC, №1).
   Правку делает разработчик на `in_dev`, вместе с приспособлением по
   требованию 7, под мандатом Оператора (слово Оператора 03.12 «Даю
   мандат»; ANSWER с матрицей и независимой проверкой — до гейта
   неослабления) — третье решение гейта SPEC, №1. Шаг `tests_writing`
   этот файл не трогает: запись `M` по файлу не из
   `guard.module_test_files` гейт выхода из `tests_writing` отклоняет
   (`orchestrator/advance_gates/tests_writing.py:698`). Правленая функция в
   перечень долгоживущих тестов задачи не включается.
6. Не меняются: автогейт приёмки и его отказ при manual-критерии, запись
   «приёмка: что проверит approve», сводка `acceptance.summary`, канарейка
   (`orchestrator/canary.py` `_pass_acceptance_gate`), пометки
   `skip`/`escalate`/`ci`, профиль `verify` и его команды, `reject`, прочие
   проверки `approve` и их порядок после новой. Существующие тесты вне
   требований 5 и 7 не меняются.
7. Приспособление существующих тестов (решение Оператора на гейте SPEC
   03.12, второе решение, №2.1; перечень — ANSWER-1 от 04.12: прогон полного
   набора `tests/` с моделью новой проверки на пине cba6a881). Каждый тест
   обоих перечней ниже приспосабливается к новой проверке `approve` одним
   способом без изменения утверждений: подмена
   `manual_check.approve_refuses` → `False` в общей песочнице
   (`tests/sandbox.py`, `tests/merge_outcome_sandbox.py`) или в подготовке
   стенда файла; либо планка и SPEC стенда, при которых проверка законно
   пропускает (главная причина отказа модели — «SPEC.md не прочитан», 84 из
   96 вызовов: стенды не кладут `tasks/<id>/SPEC.md` в артефактную ветку;
   «планка пуста» — 10; «долгоживущие не прочитаны» — 2). Выбор способа для
   каждого теста — за разработчиком. Условия:
   - Меняются только подготовка (песочница, `setUp`, фикстуры, помощники
     стенда, декоратор подмены на методе по третьей форме ниже); утверждения тестов (операторы `assert` и вызовы `assert*`),
     вызовы `approve` и их аргументы не меняются, тесты не удаляются, не
     пропускаются и не переименовываются.
   - Тесты второго перечня (тест зелёный, но отказ новой проверки
     наступает раньше пути, ради которого тест написан) приспосабливаются
     обязательно: без этого их путь молча перестаёт исполняться.
   - Подмена в общей песочнице не действует на тест, который исполняет
     настоящую проверку: `ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
     (требование 5 — он проходит за счёт вызовов `manual-check`, не подмены)
     и разовый тест AC-16; тест песочницы вправе исполнить настоящую
     проверку.
   - Третья законная форма (четвёртое решение гейта SPEC, №1) — подмена
     `manual_check.approve_refuses` → `False` декоратором
     `mock.patch.object` на самом тестовом методе (только на нём), для теста
     перечней, которому не подходят ни общая песочница, ни планка/SPEC
     стенда. Тело метода, его утверждения и вызовы `approve` не меняются.
     Декоратор подмены на методе допустим только у тестов, перечисленных
     здесь, и больше нигде в файлах перечней (пятое решение гейта SPEC,
     №1). Понадобится третья форма у другого теста — разработчик
     эскалирует с именем теста и причиной, по которой две другие формы не
     подходят; решение Оператора — на этой эскалации. Перечень формы:
     - `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses`
       (`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:734`): он в
       том же классе `ArtelMergeTest`, что `test_ac2_…` (требование 5), и
       проверяет отказ при нечитаемой ссылке документов — планка/SPEC
       стенда невозможны, а подмена в `MergeSandbox.setUp`/`make_task` или в
       `tests/sandbox.py` накрыла бы `test_ac2_…`. В этом файле
       `MergeSandbox.setUp`, `make_task` и прочие функции не трогаются,
       `test_ac2_…` подмены не получает.
   - Подмена в общей песочнице не накрывает тесты самой задачи:
     `tests/test_manual_check.py` целиком и тесты критериев AC-12, AC-13,
     AC-14 (они на фикстуре `tmp_root`, а она даёт `TmpRootTest` —
     `tests/fixtures.py:65`); эти тесты снимают подмену явно в своей
     подготовке (третье решение гейта SPEC, №2; восстанавливает часть
     решения №2.1). Подмена поэтому — замена атрибута модуля
     `manual_check.approve_refuses`, которую тест снимает до своих подмен
     (способ снятия — на выбор автора тестов, например перезагрузкой
     модуля `importlib.reload`); AC-12 утверждает, что в тесте задачи
     `manual_check.approve_refuses` — настоящая функция модуля.
   - Правку делает разработчик на `in_dev` вместе с кодом проверки: на коде
     базы атрибута `manual_check.approve_refuses` нет, и подмена до кода
     невозможна.
   - `tests/test_invariants.py` в перечне нет — модель его тесты не краснит.
     Если реализация всё же краснит его тесты — эскалация с перечнем таких
     тестов (правка `tests/test_invariants.py` — только Оператором).
   - Три теста `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py`,
     красные в прогоне и без модели (окружение рабочей копии), к задаче не
     относятся и не приспосабливаются.

   Перечень 1 — краснеющие тесты (72, по файлам):
   - `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py` (17):
     `test_ac11_both_needs_both_sources_green[green-unknown-unknown]`,
     `test_ac11_both_needs_both_sources_green[red-unknown-unknown]`,
     `test_ac7_red_ci_job_is_honest_red_accepted_by_flag` с вариантами
     `[failed-error]`, `[failed-failed]`, `[success-error]`,
     `[success-failed]`; `test_ac8_unknown_ci_job_refused_by_flag_and_autogate`
     с вариантами `[allow_failure]`, `[canceled_clean]`, `[canceled_failed]`,
     `[failed_clean]`, `[failed_no_report]`, `[manual]`, `[no_job]`,
     `[report_empty]`, `[report_none]`, `[running]`, `[skipped]`.
   - `tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py` (9):
     `MergeGuardAfterSnapshotTest::test_ac1_clean_snapshot_merges_as_before`,
     `MergeGuardAfterSnapshotTest::test_ac1_guard_violation_after_snapshot_refuses_before_push`,
     `MergeGuardAfterSnapshotTest::test_ac1_guard_warnings_do_not_stop_merge`,
     `MergeWaitsForMainCiTest::test_ac4_green_after_running_is_reported_green`,
     `MergeWaitsForMainCiTest::test_ac4_red_is_reported_with_failed_checks`,
     `MergeWaitsForMainCiTest::test_ac4_unfinished_ci_is_reported_after_15_to_20_minutes`,
     `NextMergeRefusedOnRedMainTest::test_ac5_fixes_main_lifts_the_check_only_for_named_task`,
     `NextMergeRefusedOnRedMainTest::test_ac5_red_main_refuses_next_merge`,
     `RedMergeThenDocCommitTest::test_ac6_red_merge_then_doc_commit_keeps_main_red`.
   - `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py` (9):
     `test_ac1_after_merge_reads_new_head_once_without_pause`,
     `test_ac2_next_merge_waits_running_main_until_green`,
     `test_ac3_running_then_red_main_refuses_merge`,
     `test_ac4_running_main_past_limit_refuses_counted_from_wait_start`,
     `test_ac5_fixes_main_skips_waiting_and_records_reason`,
     `test_ac6_unknown_main_passes_without_wait`,
     `test_ac7_wait_moves_from_after_merge_to_next_merge`,
     `test_ac8_gh_failure_during_wait_passes_at_once`,
     `test_ac9_docs_ref_synced_when_main_wait_polls`.
   - `tests/test_approve_acceptance_full_suite.py` (6):
     `ApproveAcceptRedFlagTest::test_flag_is_not_needed_and_not_recorded_on_a_green_suite`,
     `ApproveAcceptRedFlagTest::test_flag_with_reason_passes_and_journals_the_reason`,
     `ApproveRedFullSuiteTest::test_green_suite_passes_to_merge_gate`,
     `ApproveRedFullSuiteTest::test_red_suite_refuses_and_keeps_the_task_in_acceptance`,
     `ApproveRedFullSuiteTest::test_refusal_names_the_flag_as_the_way_out`,
     `ApproveWithoutWorktreeTest::test_missing_worktree_skips_the_run_with_a_named_record`.
   - `tests/test_merge_outcome_module.py` (6):
     `test_ac14_test_profile_and_multi_component_keep_prior_results`,
     `test_ac2_finding_without_mandate_escalates_merge`,
     `test_ac3_prepare_failures_keep_merge_gate_without_push`,
     `test_ac7_base_is_merge_base_with_fetched_main_not_diff_base`,
     `test_ac7_canary_from_db_and_in_dev_base_is_diff_base`,
     `test_ac7_doc_only_lag_runs_gate_with_merge_base`.
   - `tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py` (5):
     `CiAcceptanceTest::test_ac1_matching_green_ci_skips_local_suite`,
     `CiAcceptanceTest::test_ac2_accepted_ci_is_recorded_on_transition_and_card`,
     `CiAcceptanceTest::test_ac3_different_tree_runs_local_suite_with_one_line_reason`,
     `CiAcceptanceTest::test_ac5_ci_no_answer_runs_local_suite_with_reason`,
     `CiAcceptanceTest::test_ac6_fresh_suite_always_runs_locally`.
   - `tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py` (4):
     `MergeGateDoneDependenciesTest::test_ac8_done_dependencies_merge_through_busy_window`,
     `MergeGateDoneDependenciesTest::test_ac8_without_field_merges_as_before`,
     `MergeGateKilledDependencyTest::test_ac7_killed_dependency_names_mandate_channel`,
     `MergeGateUnfinishedDependencyTest::test_ac6_unfinished_dependency_refuses_before_merge_window`.
   - `tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py` (4):
     `ApproveReuseTest::test_ac11_fresh_flag_replaces_saved_result`,
     `ApproveReuseTest::test_ac1_approve_reuses_autogate_failure`,
     `ApproveReuseTest::test_ac2_approve_refusal_names_original_result`,
     `ApproveReuseTest::test_ac3_accept_red_uses_same_failure_and_records_reason`.
   - `tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py` (3):
     `test_ac4_merge_gate_follows_main_line_status` с вариантами
     `[finished_failure-red]`, `[finished_success-green]`,
     `[unfinished-running]`.
   - `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py` (2):
     `ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor`,
     `MergeGateReadsProjectTest::test_ac6_project_ref_unsynced_refuses_merge_gate`.
   - `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py` (2):
     `test_ac4_changed_function_refused_at_every_boundary` с вариантами
     `[удалена функция-expected1]` и `[удалён файл-expected2]` (в
     идентификаторе pytest кириллица экранирована `\uXXXX`).
   - `tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py` (1):
     `UnresolvedContextTest::test_ac9_merge_approve_refused_context_unresolved`.
   - `tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py` (1):
     `AutogateSkipTest::test_ac3_disabled_flag_runs_suite_on_ordinary_path`.
   - `tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py` (1):
     `test_ac5_merge_gate_still_refuses_unsynced_ref`.
   - `tests/test_branch_freshness_gate.py` (1):
     `BranchFreshnessGateTest::test_approve_refuses_when_spec_read_fails_after_missing_plank`.
   - `tests/test_suite_lock.py` (1):
     `ApproveNotStartedTest::test_accept_red_does_not_pass_a_run_that_never_started`.

   Перечень 2 — зелёные тесты, в которых отказ новой проверки наступил
   раньше их собственного пути (12):
   - `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::MergeGateReadsProjectTest::test_ac6_pult_ref_state_does_not_decide_merge_gate`;
   - `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::NoFixationRepoTest::test_ac1_no_path_creates_fixation_repo_of_project`;
   - `tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py::RemoteAndBaseResolutionTest::test_ac7_unreadable_entry_pull_and_merge_do_not_touch_pult_origin`;
   - `tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py::CiAcceptanceTest::test_ac4_bad_ci_or_stale_branch_runs_local_suite`;
   - `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses`;
   - `tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py::CanaryWindowTest::test_ac12_external_task_and_other_set_do_not_hold_merge`;
   - `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py::test_ac12_ci_mode_never_runs_local_suite`
     с вариантами `[green]`, `[red]`, `[unknown]`;
   - `tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py::test_ac2_github_target_human_actions_refuse[approve]`;
   - `tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py::test_ac1_github_people_actions_not_refused_without_gh_and_network[approve]`;
   - `tests/test_merge_after_module.py::test_ac3_merge_gate_of_dependent_does_not_refuse_on_parent`.

## Критерии приёмки

Общие условия тестов (из ТЗ): функции в файлах тестов модулей (ADR-0033
пп.7–8) — `tests/test_manual_check.py` (новый), `tests/test_fsm_autogate.py`
(дописывается), `tests/test_fsm.py` (новый), `tests/test_artel.py` (новый);
стиль pytest, малые, фиксированные входы, без `parametrize`; только открытые
имена; без импорта `orchestrator.gitcmd`/`orchestrator.artifact_branch` и
вызовов git в этих файлах. Git и соседние модули подменяются `monkeypatch`
через атрибуты модулей: `manual_check.gitcmd` (`in_repo`),
`fsm_autogate.artifact_branch` (`ls_tree`, `show`),
`manual_check.fsm_autogate` (`acceptance_manual_numbers`), `manual_check`
(`head_chain`, `approve_refusal`, `pending`), `manual_check.store` (`task_steps`),
`artel.manual_check` (`cmd_manual_check`). Такая подмена —
не проверка git: что git отвечает так, как ждёт разбор, проверяет только
разовый AC-16. БД — фикстура `tmp_root` (`tests/fixtures.py`) с
`store.create_schema(store.db())` и задачей проекта по умолчанию. Условие
красной фазы (четвёртое решение гейта SPEC, №3; гейт отклоняет падение на
базе не провалом проверки — `orchestrator/advance_gates/tests_writing.py:1087`):
каждый тест критериев AC-1–AC-14, AC-19 и AC-20, в том числе тесты AC-11 в
`tests/test_manual_check.py` и в `tests/test_artel.py`, тесты AC-12 и AC-13
в `tests/test_fsm.py` и тест AC-20 в `tests/test_artel.py`, первой строкой
утверждает
`assert importlib.util.find_spec("orchestrator.manual_check") is not None` и
импортирует `orchestrator.manual_check` (и обращается к
`artel.manual_check`) только в теле теста после неё; тест `tests/test_fsm_autogate.py` первой
строкой утверждает `hasattr(fsm_autogate, "acceptance_manual_numbers")` — на
коде базы тесты падают провалом проверки, не ошибкой сбора. Записи журнала
считаются только с действием `MARK_ACTION`. Sha — фиксированные строки из
40 шестнадцатеричных знаков: H (голова), M (слияние), X, W.

AC-1. (`tests/test_manual_check.py`) `manual_check.chain("H M X\nM X Y\nX W\nW V\n")`
(подставлены 40-значные sha; H и M — слияния) возвращает `[H, M, X]`; один
коммит без родителей — `[R]`; голова — не слияние, `"X W\nW V\n"` — `[X]`;
пустая строка — `[]`. Ловит мутацию: разбор не останавливается на первом
не-слиянии (W в списке); первое не-слияние не включается (X нет); берутся
все строки.
Поверхность решения: orchestrator.manual_check.chain(rev_list: str) -> list[str]

AC-2. (`tests/test_manual_check.py`) `refusal([1, 3], steps, [H, X])`, где в
`steps` после записи `VISIT_ACTION` стоят отметки исполнителя `operator` с
действием `MARK_ACTION` и деталями `mark_detail(1, "pass", X, "…")` и
`mark_detail(3, "pass", H, "…")`, возвращает `None`. Ловит мутацию: отметка
действует только на точной голове, а не на sha, от которого до головы дошли
слияниями.
Поверхность решения: orchestrator.manual_check.refusal(manual_ns: list[int], steps: list[dict], chain: list[str]) -> str | None

AC-3. (`tests/test_manual_check.py`) `refusal([1, 3], steps, [H, X])` равна
«manual-критерии без отметки pass на голове H: AC-1, AC-3» (H — полный sha)
для каждого из `steps`: пустой журнал; отметки `pass` обоих стоят ДО
последней записи `VISIT_ACTION`; отметки по sha W (не в цепочке); отметки с
исполнителем `developer`; запись исполнителя `operator` с другим действием
(«lease взят») и деталью `mark_detail(1, "pass", H, "…")`. Ловит мутацию: в
счёт идут отметки прошлого визита приёмки, другой головы, не Оператора или
записи с другим действием.
Поверхность решения: orchestrator.manual_check.refusal(manual_ns: list[int], steps: list[dict], chain: list[str]) -> str | None

AC-4. (`tests/test_manual_check.py`) после `VISIT_ACTION` отметка `pass` AC-1
по H, затем `fail` AC-1 по H с итогом «не воспроизвелось» —
`refusal([1], steps, [H])` равна «manual-критерий AC-1 отмечен fail по sha H:
не воспроизвелось»; после ещё одной отметки `pass` AC-1 по H — `None`. При
последней отметке `fail` AC-1 и отсутствии отметки AC-2 `refusal([1, 2], …)`
равна части про fail, «; » и части «manual-критерии без отметки pass на
голове H: AC-2» в этом порядке. Ловит мутацию: решает первая отметка, а не
последняя; `fail` считается отметкой.
Поверхность решения: orchestrator.manual_check.refusal(manual_ns: list[int], steps: list[dict], chain: list[str]) -> str | None

AC-5. (`tests/test_manual_check.py`) `refusal([], [], [])` — `None`;
`refusal([1], [], [])` — «голова кодовой ветки не прочитана — отметки
manual-критериев не сверены». Ловит мутацию: пустая цепочка без
manual-критериев отказывает; пустая цепочка при manual-критерии пропускает.
Поверхность решения: orchestrator.manual_check.refusal(manual_ns: list[int], steps: list[dict], chain: list[str]) -> str | None

AC-6. (`tests/test_manual_check.py`) в `steps` нет ни одной записи
`VISIT_ACTION`, есть отметка `operator` `MARK_ACTION` `pass` AC-1 по H —
`refusal([1], steps, [H])` равна `None`; без этой отметки — «manual-критерии
без отметки pass на голове H: AC-1». Ловит мутацию: без записи входа в
приёмку не засчитывается ни одна отметка (задача, заведённая сразу на
`merge_gate`, не проходит никогда) или пропускается без отметки.
Поверхность решения: orchestrator.manual_check.refusal(manual_ns: list[int], steps: list[dict], chain: list[str]) -> str | None

AC-7. (`tests/test_manual_check.py`) `manual_check.head_chain(id, branch)` с
подменёнными через атрибуты `manual_check.gitcmd.in_repo` (возврат с
`returncode` 0 и выводом из AC-1) и `manual_check.workspace.task_repo`
возвращает `[H, M, X]`, а аргументы вызова `in_repo` содержат `"rev-list"`,
`"--first-parent"`, `"--parents"` и имя ветки; при возврате `None` и при
`returncode` 1 — `[]`. Ловит мутацию: без `--first-parent` (в цепочку
попадают коммиты main); ошибка git трактуется как пустая история без отказа
выше.
Поверхность решения: orchestrator.manual_check.head_chain(task_id: str, branch: str) -> list[str]

AC-8. (`tests/test_manual_check.py`) `approve_refusal(conn, id, t)` с
подменёнными через атрибуты `manual_check.fsm_autogate.acceptance_manual_numbers`
и `manual_check.head_chain`: при `([], None)` — `None`, и `head_chain` не
вызывается (подмена бросает исключение); при `([], "перечень не прочитан")`
— «manual-критерии планки не прочитаны: перечень не прочитан»; при
`([1], None)` с цепочкой `[H]` и журналом задачи в БД, где после
`VISIT_ACTION` записана отметка `pass` AC-1 по H (`store.journal`), — `None`;
без отметки — «manual-критерии без отметки pass на голове H: AC-1». Ловит
мутацию: причина чтения планки не отказывает; журнал не читается из БД.
Поверхность решения: orchestrator.manual_check.approve_refusal(conn, task_id: str, t: dict) -> str | None

AC-9. (`tests/test_manual_check.py`) задача в `acceptance` (`store.insert_task`),
подменены через атрибуты `acceptance_manual_numbers` → `([1], None)` и
`head_chain` → `[H]`; `cmd_manual_check(id, "AC-1", H[:7], "pass", "  проверил вручную  ")`
пишет ровно одну запись журнала с действием `MARK_ACTION`: исполнитель
`operator`, деталь `mark_detail(1, "pass", H, "проверил вручную")` (полный
sha, итог без крайних пробелов); затем `approve_refusal` — `None`. Ловит
мутацию: записывается префикс sha из аргумента — отметка не сверится с
цепочкой.
Поверхность решения: orchestrator.manual_check.cmd_manual_check(task_id: str, ac: str, sha: str, result: str, summary: str) -> None

AC-10. (`tests/test_manual_check.py`, отдельная функция на каждый отказ) при
подготовке AC-9 `cmd_manual_check` бросает `SystemExit` с текстом «[<id>]
manual-check: отказ — <причина>» из требования 2, и записей с действием
`MARK_ACTION` нет, для каждого случая: задача в `in_dev` («применима только
в acceptance и merge_gate (сейчас in_dev)»); `ac` = «1» («критерий задаётся
как AC-<номер>»); `result` = «ok» («итог — pass или fail»); итог из пробелов
(«итог проверки пуст»); `ac` = «AC-2» («AC-2 не manual-критерий планки
(manual: AC-1)»); `sha` = X[:7] и `sha` = H[:6] («отметка для другой
головы: <sha> — текущая голова H»). Ловит мутацию: отметка ставится вне
приёмки, по чужой голове, по критерию не из планки, с пустым итогом.
Поверхность решения: orchestrator.manual_check.cmd_manual_check(task_id: str, ac: str, sha: str, result: str, summary: str) -> None

AC-11. (`tests/test_manual_check.py` и `tests/test_artel.py`) фикстура
`tmp_root`, признак роли снят `isolate_keychain_and_role` (`tests/sandbox.py`)
и выставлен тестом заново (`monkeypatch.setenv` с `config.ARTEL_ROLE_ENV`),
где он нужен. С признаком роли прямой вызов `manual_check.cmd_manual_check`
бросает `SystemExit` с «недоступна процессу роли», и в журнале задачи нет ни
одной записи — ни `MARK_ACTION`, ни «lease взят»; `artel.main()` с
`sys.argv` `["artel.py", "manual-check", id, "AC-1", H, "pass", "итог"]`
бросает `SystemExit` с «недоступна процессу роли», а подменённая через
атрибут `artel.manual_check.cmd_manual_check` не вызвана. Без признака роли
`artel.main()` с теми же аргументами вызывает подменённую `cmd_manual_check`
ровно с `(id, "AC-1", H, "pass", "итог")`. Ловит мутацию: команда в белом
списке ролей; признак роли проверяется только диспетчером или после взятия
блокировки; аргументы передаются не в том порядке.
Поверхность решения: orchestrator.manual_check.cmd_manual_check(task_id: str, ac: str, sha: str, result: str, summary: str) -> None

AC-12. (`tests/test_fsm.py`) критерий подключения `approve` в состоянии
`acceptance`, класс исхода — отказ: задача в `acceptance`, подменены через
атрибуты `manual_check.approve_refusal` → «причина-проверки»,
`manual_check.pending` → `([], "", None)`,
`fsm.confirm_fixation` → `True`, `pull.evaluate` — подмена, бросающая
исключение. Подмена `manual_check.approve_refuses` общей песочницы (если
есть) снята в подготовке теста (требование 7), и до вызова `approve` тест
утверждает, что `manual_check.approve_refuses` — настоящая функция модуля,
а не подмена: `manual_check.approve_refuses.__module__ ==
"orchestrator.manual_check"` и `manual_check.approve_refuses.__qualname__
== "approve_refuses"` (то же утверждение — в функции класса исхода
«пропуск»). После `fsm.cmd_approve(id)` и после
`fsm.cmd_approve(id, accept_red="основание")` задача остаётся в
`acceptance`, вывод содержит «approve отклонён: причина-проверки», в журнале
— запись «approve отклонён» с деталью «причина-проверки», `pull.evaluate` не
вызван (подтяжка main не начата — ветка задачи и ссылка документов не
тронуты). Класс исхода — пропуск (отдельная функция теста): подменена
`manual_check.approve_refusal` → `None`, `pull.evaluate` — подмена,
записывающая вызов и прерывающая обработку исключением-маркером; после
`fsm.cmd_approve(id)` (исключение-маркер перехвачено тестом) `pull.evaluate`
вызван, записи журнала «approve отклонён», чья деталь начинается с
«manual-критери», нет. Ловит мутацию: проверка стоит после подтяжки main
или не стоит вовсе; `--accept-red` её снимает; проверка отказывает всегда
или пишет запись отказа без причины; подмена песочницы накрыла тесты
задачи, и они проходят без проверки.
Поверхность решения: orchestrator.manual_check.approve_refuses(conn, task_id: str, t: dict) -> bool

AC-13. (`tests/test_fsm.py`) критерий подключения `approve` в состоянии
`merge_gate`, класс исхода — отказ: задача в `merge_gate`, подменены
`manual_check.approve_refusal` → «причина-проверки», `manual_check.pending`
→ `([], "", None)`, `fsm.confirm_fixation` → `True`,
`merge_after.merge_gate_refuses` — подмена, бросающая исключение.
После каждого из `fsm.cmd_approve(id)`, `fsm.cmd_approve(id, fixes_main="основание")`,
`fsm.cmd_approve(id, during_canary="основание")`,
`fsm.cmd_approve(id, fresh_suite=True)` задача в `merge_gate`, вывод содержит
«approve отклонён: причина-проверки», запись журнала «approve отклонён» с
деталью «причина-проверки» есть, `merge_gate_refuses` не вызван. Класс
исхода — пропуск (отдельная функция теста): подменена
`manual_check.approve_refusal` → `None`, `merge_after.merge_gate_refuses`
— подмена, записывающая вызов и прерывающая обработку
исключением-маркером; после `fsm.cmd_approve(id)` (исключение-маркер
перехвачено тестом) `merge_gate_refuses` вызван, записи журнала «approve
отклонён», чья деталь начинается с «manual-критери», нет. Ловит мутацию:
проверка только на приёмке (задача, принятая до выпуска изменения или
вернувшаяся на гейт мержа после смены головы, мержится без отметки); флаг
гейта мержа снимает проверку; проверка отказывает всегда или пишет запись
отказа без причины.
Поверхность решения: orchestrator.manual_check.approve_refuses(conn, task_id: str, t: dict) -> bool

AC-14. (`tests/test_manual_check.py`) `approve_refuses(conn, id, t)` при
подменённых через атрибуты `manual_check.fsm_autogate.acceptance_manual_numbers`
→ `([1, 2], None)`, `manual_check.store.task_steps` → журнал, где после
`VISIT_ACTION` стоит только отметка исполнителя `operator` с действием
`MARK_ACTION` и деталью `mark_detail(2, "fail", H, "не воспроизвелось")`,
и `manual_check.head_chain` → `[H]` (сама `approve_refusal` не
подменяется) возвращает `True` и печатает: строку подсказки `manual-check`
с полным id задачи, «AC-1» и полным H; такую же строку с «AC-2»; строку
`reject` с полным id; в выводе нет «<id>» и «<sha». `pending(conn, id, t)`
на тех же подменах равна `([1, 2], H, None)`. Ловит мутацию: подсказка
собрана разбором строки причины; критерий с отметкой fail выпал из
подсказки; подсказка печатается шаблоном, и её нельзя скопировать.
Поверхность решения: orchestrator.manual_check.approve_refuses(conn, task_id: str, t: dict) -> bool

AC-15. (`tests/test_fsm_autogate.py`, докстринг теста содержит «Группа:
долгоживущий») `fsm_autogate.acceptance_manual_numbers(conn, id, t)` для
задачи проекта по умолчанию без `tests_locked_sha` (БД — фикстура
`tmp_root`; профиль проекта — по образцу существующих тестов файла,
менеджер контекста `declared_artel_profile` из `tests/sandbox.py`),
подменены `artifact_source.resolve` → `("artifact/<id>", True)`,
`fsm_autogate.artifact_branch.ls_tree` → два файла каталога приёмочных
тестов задачи `test_a.py` и `helper.py` (полные пути строит тест),
`fsm_autogate.artifact_branch.show` → тексты: в `test_a.py` —
`# AC-3: manual — …` и `# AC-2: skip — …`, в `helper.py` —
`# AC-1: manual — …` и `# AC-4: ci — …`, для `tasks/<id>/SPEC.md` — SPEC
с `schema_version: 5` и без `skip_tests` во frontmatter (при версии ниже 2
`guard.requires_ac_markup` ложно, `scripts/guard.py:802`, и верная
реализация законно вернула бы `([], None)`), — возвращает `([1, 3], None)`.
Ловит мутацию: в номера попадают `skip`/`ci`; читаются только файлы
`test_*.py`; исключение пустой планки шире `requires_ac_markup`.
Поверхность решения: orchestrator.fsm_autogate.acceptance_manual_numbers(conn, task_id: str, t: dict) -> tuple[list[int], str | None]

AC-16. (разовый, в документах задачи) песочница с настоящим git и БД пульта
(классы `tests/sandbox.py` по выбору автора тестов): задача в `acceptance`, в
планке артефактной ветки — `# AC-1: manual — …`; следующий шаг обработчиков
подменён записью вызова — `pull.evaluate` на приёмке,
`merge_after.merge_gate_refuses` на гейте мержа (живая подтяжка не нужна).
`approve` отказывает с «manual-критерии без отметки pass на голове <голова>:
AC-1», следующий шаг не вызван; `manual-check <id> AC-1 <голова> pass
"итог"` — запись; `approve` доходит до следующего шага; после
коммита-слияния поверх головы отметка действует; после нового
коммита-не-слияния на кодовой ветке задачи `approve` снова отказывает
с AC-1. Ловит мутацию: связка чтения планки, настоящего вывода `git rev-list`
и журнала не собрана в живом пути. Критерий без строки поверхности: он
проверяет сквозную последовательность действий с git и БД, решения сверх
поверхностей AC-1–AC-15 в нём нет.

AC-17. (разовый, в документах задачи — планка; требование 5) правку
`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
делает разработчик на `in_dev` под мандатом Оператора (требование 5).
Разовый тест — одна тестовая функция планки (четвёртое решение гейта
SPEC, №2; гейт красноты до кода проверяет каждую тестовую функцию
критерия — `orchestrator/advance_gates/tests_writing.py:1376`), по порядку:
первой строкой `assert importlib.util.find_spec("orchestrator.manual_check")
is not None, "модуля ещё нет"`; затем часть (а) — сравнение
синтаксического дерева этой функции в коде задачи с базой ветки: все
утверждения базы (вызовы `assert*` и операторы `assert`) на месте без
изменений, добавлены только вызовы `manual-check` и утверждения их успеха;
затем часть (б) — прогон этой функции pytest-ом с пределом времени в
рабочей копии кода с закреплённым входом, при котором `manual >= 1`
(способ закрепления — как в AC-21): функция зелёная на коде задачи.
Отдельной функции для части (а) нет. На коде базы функция красна первой
строкой провалом проверки (модуля `manual_check` на базе нет), поэтому
критерий не в разделе «Зелёный с рождения». Правленая функция в перечень
долгоживущих тестов задачи не включается. Ловит мутацию: правка ослабила
утверждения; прогон при manual = 0 проходит без отметок. Критерий без
строки поверхности: он задаёт форму правки существующего теста и
прогоняет его, а не правило кода.

AC-18. (`tests/test_fsm_autogate.py`, докстринг теста содержит «Группа:
долгоживущий») чтение планки закрыто на отказ: при подготовке AC-15
(SPEC задачи — `schema_version: 5`, если случай ниже не говорит иное)
`fsm_autogate.acceptance_manual_numbers(conn, id, t)` возвращает непустую
строку причины вторым элементом в каждом из трёх случаев (отдельная функция
на случай): `ls_tree` → `[]` (каталог приёмочных тестов пуст);
`ls_tree` → `None`; `ls_tree` → два файла, `show` для одного из них →
`(None, …)` — причина содержит путь этого файла. При SPEC задачи с
`skip_tests: <причина>` во frontmatter (текст `tasks/<id>/SPEC.md`,
возвращаемый подменённой `show`) и пустом каталоге — `([], None)`; то же
при SPEC с `schema_version: 1` без `skip_tests` и пустом каталоге —
`([], None)` без причины (предикат `guard.requires_ac_markup`, отдельная
функция).
`show` для `tasks/<id>/SPEC.md` → `(None, …)` — причина
содержит «SPEC.md не прочитан» (отдельная функция). Задача с непустым
`tests_locked_sha`, `ls_tree` → `[]` и подменённой через атрибут
`fsm_autogate.acceptance_gates.long_lived_texts` → `([("tests/test_x.py",
"# AC-5: manual — …\n")], "")` — `([5], None)` (отдельная функция). Ловит
мутацию: непрочитанная или пустая планка пропускает `approve` без
проверки; непрочитанный SPEC.md даёт пропуск; законно пустая планка SPEC
версии ниже 2 получает вечный отказ; отказ задаче с планкой
только из долгоживущих файлов; исключение пустой планки шире
`requires_ac_markup`.
Поверхность решения: orchestrator.fsm_autogate.acceptance_manual_numbers(conn, task_id: str, t: dict) -> tuple[list[int], str | None]

AC-19. (`tests/test_manual_check.py`, отдельная функция на каждый отказ) при
подготовке AC-9 `cmd_manual_check(id, "AC-1", H[:7], "pass", "итог")`
бросает `SystemExit` с текстом «[<id>] manual-check: отказ — <причина>», и
записей с действием `MARK_ACTION` нет, для каждого случая:
`acceptance_manual_numbers` → `([], "перечень не прочитан")` — «manual-критерии
планки не прочитаны: перечень не прочитан»; `acceptance_manual_numbers` →
`([], None)` — «AC-1 не manual-критерий планки (manual-критериев нет)»;
`head_chain` → `[]` — «голова кодовой ветки не прочитана». Ловит мутацию:
отказ превращён в запись или пропущен.
Поверхность решения: orchestrator.manual_check.cmd_manual_check(task_id: str, ac: str, sha: str, result: str, summary: str) -> None

AC-20. (`tests/test_artel.py`) фикстура `tmp_root`, признак роли снят
`isolate_keychain_and_role`, `artel.manual_check.cmd_manual_check` подменена
записью вызова. `artel.main()` с `sys.argv`
`["artel.py", "manual-check", id, "AC-1", H, "pass"]` (четыре позиционных
аргумента) и с `["artel.py", "manual-check", id, "AC-1", H, "pass", "итог", "лишний"]`
(шесть) выходит `SystemExit` с текстом, содержащим «Использование:
manual-check <id> AC-<n> <sha> pass|fail "<итог>"», и подменённая
`cmd_manual_check` не вызвана. Ловит мутацию: диспетчер принимает неверное
число аргументов. Критерий подключения команды к диспетчеру: решение о
числе аргументов принимает таблица диспетчера `artel.main`, отдельной
функции решения у него нет.

AC-21. (разовый, в документах задачи — планка; требование 5; второе решение
гейта, №2) разовый тест запускает pytest-ом с пределом времени в рабочей
копии кода функцию
`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
с закреплённым входом: генератор стенда (`random.randrange` зерна в
`DocsSandbox.setUp`, строка 169 файла на пине 182b6161) подменён литералом
зерна, при котором число пометок manual планки стенда (`manual`, строка 520)
не меньше 1; что при этом зерне `manual >= 1`, тест удостоверяет сам (способ
— на выбор автора тестов). Функция зелёная, и за время прогона настоящая
`orchestrator.manual_check.approve_refuses` вызвана хотя бы раз (подмена
приспособления требования 7 на эту функцию не действует; способ записи
вызова — на выбор автора тестов). До кода тест красный: команды
`manual-check` нет, утверждение успеха её вызова падает. Правка самого файла
стенда этим критерием не заказывается — подмена зерна делается только на
время разового прогона. Ловит мутацию: правка ослабила утверждения; прогон
при manual = 0 проходит без отметок; тест проходит за счёт подмены проверки
в песочнице, а не отметок. Критерий без строки поверхности: он прогоняет
существующий тест на заданном входе, а не правило кода.

AC-22. (разовый, в документах задачи — планка; требование 7) первой строкой
утверждает `importlib.util.find_spec("orchestrator.manual_check") is not None`
(на коде базы модуля нет — тест красный провалом проверки). Затем:
(а) сравнение с базой — по каждому тесту перечней 1 и 2 требования 7, не
по файлу целиком (четвёртое решение гейта SPEC, №4): для каждой тестовой
функции и метода из перечней набор утверждений (операторы `assert` и вызовы
`assert*`, сравнение синтаксических деревьев) на базе и в коде задачи
совпадает, и ни один тест перечней не удалён, не переименован и не помечен
пропуском; для каждого теста перечней вызовы `approve` (`fsm.cmd_approve`,
`artel.main` с `approve`, помощник `approve` песочницы) и их аргументы в
синтаксическом дереве головы равны базе ветки — добавлена только
подготовка стенда (подмена в песочнице или подготовке, декоратор подмены
на методе по третьей форме требования 7 либо планка/SPEC стенда).
`ArtelMergeTest::test_ac2_closing_retro_carries_outcome_cost_and_counters`
из этого сравнения исключён — его правку держит AC-17. Для
`ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses` тест утверждает,
что подмена `manual_check.approve_refuses` стоит декоратором на нём самом,
а `MergeSandbox.setUp`, `MergeSandbox.make_task` и
`ArtelMergeTest::test_ac2_…` в синтаксическом дереве головы подмены
`approve_refuses` не несут; декоратор подмены
`manual_check.approve_refuses` (`mock.patch.object`/`mock.patch` с этой
целью над тестовой функцией или методом) во всех файлах перечней 1 и 2
стоит ровно у тестов перечня третьей формы требования 7 и больше ни у
одного теста (пятое решение гейта SPEC, №1); (б) pytest-прогон с пределом времени в рабочей копии кода всех
84 тестов перечней 1 и 2 — все зелёные, и ни один вызов
`orchestrator.manual_check.approve_refuses` за время прогона не вернул
`True` (способ записи вызовов — на выбор автора тестов). Ловит мутацию:
краснеющий тест «починен» правкой утверждения; приспособление изменило
утверждения теста перечня; тест перечня 2 остаётся
зелёным, но его путь отрезан отказом новой проверки; тест удалён или
пропущен; приспособление изменило вызов `approve` или его аргументы
вместо стенда; подмена накрыла test_ac2 через подготовку файла; декоратор подмены у
теста, не названного в SPEC. Критерий без строки поверхности: его предмет — состав и
исполнение существующих файлов `tests/`, а не правило кода.

## Оценка объёма и деление
Сработавшие сигналы: файлов зоны 32 (порог 5; 23 из них — приспособление
существующих тестов по требованию 7, ANSWER-1); критериев приёмки 22 (порог
10; AC-18–AC-20 добавлены решением Оператора на гейте SPEC 03.12, AC-22 —
решением №2.1 и ANSWER-1); `budget_usd` 95 (порог 60).

**Обоснование монолита** (материал для решения Оператора; решение и
строку «монолит принят Оператором …» вписывает Оператор):
- Атомарное ядро — подключение проверки в `fsm` (требование 3), команда
  `manual-check` в `artel.py` (требование 4) и правка теста закрытия
  (требование 5): после подключения проверки тест
  `test_ac2_closing_retro_carries_outcome_cost_and_counters` красен при
  одной-двух пометках manual, пока не может вызвать команду; без команды
  Оператор не может снять отказ `approve` ни одной задачи с manual-критерием
  — промежуточное состояние «проверка есть, команды нет» блокирует приёмку
  и мерж, «команда есть, проверки нет» не закрывает инцидент.
- Отрезаемая часть — модуль `orchestrator/manual_check.py` и функция
  `fsm_autogate.acceptance_manual_numbers` с их тестами (AC-1–AC-11,
  AC-14, AC-15, AC-18, AC-19) — мержима отдельно как неиспользуемый код, но вторая часть
  без неё не имеет смысла, а деление добавляет полный второй круг шагов
  (analyst, аудит, test_author, developer, ревью) к задаче приоритета 1.
- Приспособление существующих тестов (требование 7) неотделимо от
  подключения проверки: до подключения его подмене не на что действовать
  (атрибута `manual_check.approve_refuses` нет), после подключения без него
  красны 72 теста перечня 1 — ни одна часть без другой не мержима с
  зелёным набором.
  Альтернатива нарезкой: часть 1 — `orchestrator/manual_check.py`,
  `orchestrator/fsm_autogate.py`, `tests/test_manual_check.py`,
  `tests/test_fsm_autogate.py`; часть 2 (после части 1) —
  `orchestrator/fsm.py`, `orchestrator/artel.py`, `tests/test_fsm.py`,
  `tests/test_artel.py`, `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py`.
- Рамка Оператора в ТЗ — $100, задача сформулирована одной; бюджет 95 —
  класс «больше 15 критериев или 8 и более файлов» (~85) плюс механическая
  правка подготовки 23 файлов тестов по требованию 7, в пределах рамки и
  потолка ролей.

## Не входит
- Снятие отказа автогейта при manual-критерии с отметкой `pass` (автогейт
  по-прежнему отдаёт такую приёмку Оператору).
- Проверка условия «зелёные с рождения требуют приёмки с прогоном мутаций»
  (`green_birth_stop_reason`) в ручном `approve` — отдельная задача.
- Строка о команде `manual-check` в записи «приёмка: что проверит approve» и
  в сводке `acceptance.summary`.
- Возврат задачи в `in_dev` по отметке `fail` (возврат — `reject` Оператора).
- Отчёт ручной проверки файлом в документах задачи (запись в ссылку
  документов на приёмке меняет зафиксированный sha артефактов, и `approve`
  отказал бы сверкой фиксации).
- Сверка содержимого коммитов-слияний в цепочке (принятый риск: любой
  merge-коммит после отметки, в том числе слияние с правкой кода, отметку не
  снимает; от отметок прошлых визитов защищает правило визита приёмки).
- Добавление команды в свип команд `tests/test_invariants.py` и правка
  `docs/operator-gates.md`, `docs/operator-session.md`,
  `skills/test-authoring.md` — после слияния, коммитом Оператора.
- Пометки `skip`, `escalate`, `ci`, профиль `verify`, канарейка.
- Изменения вне зон: `orchestrator/` вне файлов зоны (вызывающие
  `_approve_acceptance`, `_approve_merge_gate`, `_plank_sources`,
  `_plank_rule`, `in_repo`, `task_repo`, `journal`, `task_steps`,
  `run_task_command`, `in_role_environment`, `green_birth_stop_reason` не
  меняются), `scripts/` (в том числе `scripts/guard.py`),
  `tests/fixtures.py`, `tests/test_invariants.py` (краснеет от реализации —
  эскалация, требование 7),
  `tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` (существующий тест
  справки держит требование 4 о строке в «Команды:» без правки),
  `docs/stack.md` — только чтение. Существующие тесты вне перечней
  требования 7 и вне требования 5 не меняются.
- Повторный прогон полного набора `tests/` для пересборки перечня
  требования 7 (перечень дан ANSWER-1 по прогону на пине cba6a881).
- Тесты `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py`,
  красные и без новой проверки.
- Раздел «Меняемое поведение» не нужен: правка теста AC-17 добавляет вызовы
  и утверждения их успеха, приспособление требования 7 меняет только
  подготовку тестов; литералы существующих утверждений не меняются.
- Полный зелёный набор `tests/` и CI ветки — их держит пульт.

## Материалы
- ТЗ: `tasks/01M8Y1F3H4E1WSP8RGMMP0NA8V/TZ.md`, факты 1–12 (адреса по пину
  182b6161).
- Образец отметки ручной проверки: `orchestrator/verify.py:189` `_verify_ok`,
  `orchestrator/verify.py:159` `_refuse`, `orchestrator/verify.py:41`
  `_MIN_SHA`.
- Образец мягкого отказа `approve`: `orchestrator/fsm.py:1628`
  `_acceptance_full_suite_ok`.
- Обвязка команды: `orchestrator/lease.py:383` `run_task_command`; признак
  роли — `orchestrator/runner.py:1369` `in_role_environment`, образец в
  команде Оператора — `orchestrator/answer.py:290`; диспетчер —
  `orchestrator/artel.py:2638` `_ROLE_ALLOWED_COMMANDS`,
  `orchestrator/artel.py:2795` (`verify-ok`/`verify-fail`).
- Подтяжки main на кодовой ветке: `orchestrator/fsm_autogate.py:108`
  `_acceptance_pull_merge_commits`.
- Перечень приспосабливаемых тестов и причины отказа модели:
  `tasks/01M8Y1F3H4E1WSP8RGMMP0NA8V/ANSWER-1.md` (прогон 04.12.2026, пин
  cba6a881, 81 failed / 11995 passed).
- Примечание: в преамбуле критериев ТЗ разовый тест с настоящим git назван
  «AC-14» — по содержанию это AC-16 ТЗ; в SPEC ссылка исправлена.
