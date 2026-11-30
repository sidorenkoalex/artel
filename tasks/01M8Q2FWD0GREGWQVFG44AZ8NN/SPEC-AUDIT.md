---
task: 01M8Q2FWD0GREGWQVFG44AZ8NN
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/sandbox.py, tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py, tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py, tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py, tests/test_guard_shared_readonly_rules.py; в) защищённые пути: skills/, templates/; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032, ADR-0033."
spec_sha: dc1d402adaaabb004bd587d5d66472d38551f6f2
schema_version: 5
---

# SPEC-AUDIT: Снять механизм общей фикстуры shared_readonly, сохранив помощник отпечатка и правила размера

Код сверен по рабочему каталогу на `139095258` (тот же `origin/main`, по
которому адресованы ТЗ и SPEC). ANSWER-n.md нет, решений Оператора на
гейте SPEC нет.

## ТЗ и SPEC
ТЗ → SPEC: требования ТЗ 1–6 перенесены в SPEC (требования 1–9), почти
дословно. Мандат и «Не входит» ТЗ перенесены в SPEC.md:192-235.
- Требование ТЗ 3 (правило `scope=` остаётся, новый текст) SPEC разнёс на
  требования 3 и 4; формы, уровни, `None`/`"function"` в SPEC.md:76-81
  совпадают с тем, что проверяют тесты AC-1 сейчас
  (`tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:78-141`).
- **Отклонение а1.** Критерий AC-5 ТЗ включает «полный набор `tests/`
  зелёный». SPEC убрал это из AC-5 и записал в «Не входит» строкой «её
  держит пульт» (SPEC.md:216). Полный прогон на `verifying` у пульта
  действительно есть, но это ссуживает критерий ТЗ: именно полный набор
  ловит тесты, которые неявно зависят от удаляемого кода. Решать
  Оператору: принять перенос или вернуть фразу в AC-5.
- Требования SPEC без основы в ТЗ: нет. Строка SPEC AC-2 «в ветке не
  изменены относительно main» (SPEC.md:121-122) равносильна ТЗ «зелёные
  без правок».

## Факты против кода
Подтвердилось:
- `tests/sandbox.py`: `import signal` :73, `import pytest` :88,
  `SharedReadonly` :2302, `SharedStateError` :2305, `_snapshot_entry`
  :2347 (`os.lstat` :2350), `_snapshot_tree` :2366
  (`followlinks=False` :2371), `shared_state_snapshot` :2451 (ADR в
  строке документации — :2452), `_shared_state_changes` :2486,
  `_kill_processes` :2517, `_SharedModuleState` :2529, `shared_readonly`
  :2577, заголовок раздела :2288, `ARTEL_CLONE_IS_ROOT` :1948,
  `add_origin` :2059 (`mkdtemp`). `signal` и `pytest` в файле используются
  только механизмом (:2520, :2592-2596), значит после удаления они
  неиспользуемы. `namedtuple` остаётся в использовании (:347
  `RoleMapFixture`) — SPEC правильно не называет его кандидатом.
- `scripts/guard.py`: `_Fixture.shared` :2026-2036, константы
  :2039-2048 (`SANDBOX_IMPORT_MODULE`, `SHARED_READONLY_NAME`,
  `FIXTURES_IMPORT_MODULE`, `FIXTURES_SANDBOX_NAME` — вне механизма не
  используются, `grep` по `orchestrator/ scripts/ tests/`),
  `_imported_names` :2051 (у `orchestrator/test_lint.py:404` есть своя
  одноимённая функция, она не затрагивается), `_SharedFixture` :2080,
  `_shared_readonly_calls` :2091, `_fixture_table` :2125-2144,
  `fixture.shared` :2264, `_StyleViolation.statements` :4706-4714,
  константы :4717-4731, `PLANK_LABEL_RE` :4734, `_sandbox_class_names`
  :4750, `_SandboxRefs` :4776, `_style_violations` :4852-4876,
  `_shared_state_violations` :4974-5065 (правило `scope=` :4993-4999),
  `pytest_style_errors_from_files` :5084-5115, :5133-5134, передача
  `sandbox_sources` :4573-4575, комментарий :4569-4572, строка
  документации :4549-4553, `_size_rules_apply` :4606,
  `sandbox_sources_from_dir` :4619, `_FixtureScope.shared` :2200,
  `method_literal_keys` :6312.
- `SCOPE_ADR` — `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py:23`;
  f-строка ожидания :97 и регулярное выражение :118-119 строятся от неё.
- `pytest_style_errors_from_files(…, sandbox_sources=…)` вызывают только
  удаляемые тесты; `orchestrator/` (`preflight.py:203,221`,
  `amend.py:301,349,762,1130,1136,1402,1409,1466`,
  `advance_gates/tests_writing.py:525,662`) передаёт `sandbox_sources`
  только в `long_lived_errors_from_files`, так что требование 5 этих
  мест не задевает.
- Удаляемые имена механизма вне его файлов: в `orchestrator/`,
  `skills/`, `templates/`, `.github/` нет; в `docs/` — только ADR
  0032/0033 (вне задачи) и `docs/codebase-map.md` (перегенерируется).

Не подтвердилось:
- **Отклонение б1.** Требование 3 (SPEC.md:58): «часть `assertion_changes`
  (:2470-2480)». `assertion_changes` начинается на `scripts/guard.py:2979`,
  а строки :2470-2480 — тело `_changed_fixture_names` (:2445), его зовёт
  `weakened_helpers` (:2415, вызов :2428). Код механизма там занимает
  :2470-2477 **и** :2484-2485 (`changed |= {s.name for s in
  base_shared …}`). Последний кусок диапазон SPEC не называет. Удалишь
  буквально :2470-2480 — получишь `NameError` на `base_shared` (найдётся
  сразу), но имя функции в SPEC указано неверно. Ошибка перенесена из
  факта 6 ТЗ.
- **Отклонение б2 (мелкое).** SPEC.md:27: `link_artel_clone_to_root` —
  `tests/sandbox.py:1550`; на деле :1552.
- Утверждение ТЗ/SPEC о поведении ОС (обход по ссылкам упирается в
  предел числа ссылок, а не зависает) проверено опытом 30.11 в
  настоящей `RealGitSandbox` (временный каталог): после глобальной
  подмены `os.lstat = os.stat` обход падает с
  `OSError [Errno 62] Too many levels of symbolic links` на глубине 32
  звена `repo`, а не зависает. Утверждение верно. Но см. в1: форма
  мутации меняет исход.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | частично | «`_shared_state_changes` всегда `[]`» — да, все 17 красные; «локальный origin не в отпечатке» — да, если `origin_push` сверяет имя «ссылка refs/heads/main репозитория <origin>», а не просто непустоту: push меняет и `refs/remotes/origin/main` корня; «путь и размер без содержимого» (в `_snapshot_entry`) — да, `worktree_same_length`/`untracked_same_length`; «`os.stat` вместо `os.lstat`» в `_snapshot_entry` — **нет** при утверждённой форме (в1); `followlinks=True` или ссылки не записываются — да |
| AC-2 | да | Изменение поведения `shared_state_snapshot`/`_shared_state_changes`, которое ломает проверку «doctor ничего не пишет» или 6 случаев `..._snapshot.py:136`; правка любого из двух файлов (сверка с main) |
| AC-3 | да | «правило `scope=` снято» — `test_ac1_wide_scope_literal_refused`, `test_ac1_non_literal_scope_refused_with_expression` красные; «отказ на любой `scope=`» — `test_ac1_function_scope_not_refused` красный; старый текст отказа — первые два красные |
| AC-4 | да | «размер к файлам планки» — `test_ac6_plank_file_…` и пара `size_line_on_plank_file`; «сегмент `acceptance_tests/` в середине пути снимает размер» — `test_ac6_long_lived_file_…` и пара `inner_acceptance_tests_segment_loses_size` (прогнал на main: 38 тестов AC-1/6/7 зелёные) |
| AC-5 | да | Оставленное имя механизма или неудалённый файл требования 6. Проверка `grep` по отслеживаемому дереву ветки |

- **Отклонение в1 (существенное).** AC-1 (SPEC.md:106-113) требует, чтобы
  в варианте со ссылкой отпечаток нёс запись вида `("link", …, цель)` и
  чтобы под ссылкой не было ключей в `files`, и утверждает, что мутация
  «`_snapshot_entry` разыменовывает ссылку (`os.stat` вместо `os.lstat`)»
  делает этот вариант красным. Опыт 30.11 на настоящей `RealGitSandbox`
  с точечной мутацией (заменён только вызов в `_snapshot_entry`) дал:
  без мутации `('.artel/projects/artel/repo': ('link', 68, <корень>))`,
  с мутацией `('link', 192, <корень>)`, ключей под ссылкой 0 в обоих
  случаях. Причина: `os.path.islink` внутри зовёт свой `os.lstat`, а
  `os.walk(followlinks=False)` от `st` не зависит. Мутация меняет только
  размер, а размер форма «…» не проверяет. Тест, написанный буквально
  по AC-1, при этой мутации остаётся зелёным. Красным он станет только
  при глобальной подмене `os.lstat`: тогда ломается и `islink`, и
  обход падает с ELOOP. Это другая мутация. Чтобы критерий держал
  названную мутацию, AC-1 должен требовать запись целиком: размер равен
  `os.lstat(ссылка).st_size` (длине цели в байтах). Либо мутацию надо
  заменить на ту, которую форма ловит (`followlinks=True` в
  `_snapshot_tree` или проверка `islink` снята).
- **Отклонение в2.** Что сделает тест до кода: тест AC-1 зелёный с
  рождения (помощники уже на main), и это нормально («Зелёный с
  рождения»). Но 17 вариантов в отличие от прежнего теста идут в
  процессе самого теста, а не подпроцессом. SPEC не задаёт безопасную
  форму для вариантов, которые меняют процесс: `live_child` (`/bin/sleep
  30`), `env_*`, `cwd`, `config_attr`. Если дочерний процесс не убит и не
  собран внутри варианта, он завершится посреди соседнего теста того же
  процесса (рабочего процесса xdist). Например, проверки
  `_shared_state_changes` в
  `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py:151`:
  отпечаток процессов разойдётся, и соседний тест может мигать красным.
  Неограниченного порождения процессов или рекурсии нет. Нужна строка в
  AC-1: дочерний процесс варианта убит и собран, а окружение, каталог и
  `config` восстановлены (`monkeypatch`/уборка) в самом варианте.
- Размеры проверки: у AC-1 «средний» (настоящая песочница git плюс
  `sleep`); `test_lint._medium_findings` запрещает средним только
  подпроцессы с `artel.py`/`pytest`, `sleep` проходит. Большой размер
  нигде не заявлен. Поверхность решения: у AC-3/AC-4 — публичные имена
  guard, вход и выход простые; у AC-1, AC-2, AC-5 названа причина, почему
  поверхности нет. Отклонений по форме нет.
- **Отклонение в3 (мелкое).** У требования 8 (ADR-0032 п. 4 убрано из
  guard.py) и у части требований 2–3 (удаление `_SandboxRefs`,
  `_sandbox_class_names`, `COMMON_SANDBOX_FIXTURES`,
  `SANDBOX_ROOT_CLASSES`, `_imported_names`, `_SharedFixture`, поля
  `statements`, ссылок на ADR в `tests/sandbox.py`) критерия нет: AC-5
  проверяет только 9 имён из ТЗ. Мёртвый код останется зелёным. Кроме
  того, в коде пишется «ADR-0032 п. 4» (с пробелом, guard.py:2039, :4717,
  :4719; sandbox.py:2288, :2452), а SPEC и ТЗ пишут «п.4». Буквальная
  проверка по тексту SPEC ничего бы не нашла.

## Зоны
- Зоны SPEC (frontmatter): `tests/sandbox.py`, `scripts/guard.py`,
  `docs/codebase-map.md`, `tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py`,
  три удаляемых файла, `..._shared_state_rules.py`. Они покрывают всё,
  что требуют требования 1–9. Другие файлы, которые пришлось бы менять,
  не найдены: `tests/fixtures.py`, `orchestrator/`, `docs/invariants.md`,
  `tests/test_invariants.py` механизм и текст правила `scope=` не
  упоминают (`grep` «только через shared», «фикстура уровня»).
- Защищённые пути (`orchestrator/config.py:861-867`) в зонах не
  встречаются; `docs/adr/` вынесен в «Не входит». Песочница ролей не
  расширяется.
- Удаление и правка тестов (требования 6–7) требуют мандата Оператора
  на гейте SPEC (ТЗ «Мандат»; SPEC.md:221-226). Строку мандата
  «Ослабление тестов разрешено: …» по `mandate.matrix_refusals`
  (`orchestrator/advance_gates/mandate.py:633`) сопровождает матрица в
  тексте ответа. SPEC матрицу не готовит (по форме не обязан), её
  содержимое — в разделе ниже.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py::test_ac2_pollution_named_and_spreads` (удаление файла) | `_shared_state_changes` называет изменённую часть, 17 случаев (:262-368) | да | новый `tests/test_01m8q2fwd0gregwqvfg44az8nn_*.py` (AC-1) | ок при условии: новый тест сверяет имя части, у `origin_push` — путь origin |
| тот же файл, `test_ac1_reading_tests_share_one_build` | обход не разыменовывает `repo -> root` (по ТЗ, факт 5, фактически не ловилось) | да | вариант со ссылкой AC-1 — **ловит `followlinks=True`, точечную мутацию `os.stat` в `_snapshot_entry` не ловит** (в1) | ок при условии: AC-1 сверяет размер записи ссылки с `os.lstat` |
| тот же файл, AC-1/3/5/6 о сборке один раз на модуль, сторож процессов, уборка, распространение загрязнения | механизм `shared_readonly` (sandbox.py:2517-2617) | нет — механизм снимается (ADR-0033 «Последствия») | не нужно | ок: свойство снято ADR-0033 |
| `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py` (удаление) | падение конструктора помечает сборку модуля (`_SharedModuleState.construct`) | нет — снимается | не нужно | ок: снято ADR-0033 |
| `tests/test_guard_shared_readonly_rules.py` (удаление) | `weakened_helpers` называет общую фикстуру по правке `build` (guard.py:2470-2485); освобождение по присваиванию (:5133-5134); пустой `sandbox_sources` → песочницы корня для стиля (:4575) | нет — снимается вместе с механизмом | не нужно; обычные фикстуры — `tests/test_guard_pytest_fixtures.py:95`, `:141` | ок: снято ADR-0033 |
| `..._shared_state_rules.py` AC-2, AC-3, AC-4 (удаление) | правила guard о `shared_readonly` и песочницах (guard.py:4974-5065 кроме :4993-4999) | нет — снимаются | не нужно; обычные фикстуры — `tests/test_01m5n9wk9sgb7kdyjp736dp6cv_fixture_records.py:189`, `:376`; `..._fixture_gate.py:121` | ок: снято ADR-0033 |
| `..._shared_state_rules.py` AC-1 ×3 (правка текста) | отказ `scope=` шире функции (guard.py:4993-4999) | да | те же 3 теста с новым текстом (SPEC AC-3) | ок при условии: уровни, формы и выражения прежние, f-строка :97 и регулярное выражение :118 под новый текст |
| `test_ac7_each_named_mutation_flips_a_pair` (−7 пар) | 7 пар механизма (:910-918) | нет — снимаются; 4 пары остаются | 4 оставленные пары (SPEC AC-4) | ок: снято ADR-0033 |
| `pytest_style_errors_from_files(sandbox_sources=…)` (параметр снят) | перечень классов песочниц для правила «других песочниц нет» | нет — снимается | не нужно | ок |
| `long_lived_errors_from_files(sandbox_sources=…)`, `_size_rules_apply`, `PLANK_LABEL_RE`, `sandbox_sources_from_dir` | правила размера (guard.py:4556-4559, :4595-4599, :4606-4634) | да, без изменения | `tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py:719`, `tests/test_size_marks_sources.py:37`, AC-6 `..._shared_state_rules.py:753`, `:777` | ок |
| `tests/sandbox.py` `shared_state_snapshot`/`_shared_state_changes` (не меняются) | «doctor ничего не пишет» | да | `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py:149-151`; `tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py:25,42,136,163` | ок |

Существующие тесты, которые сломаются от требований: вызывают удаляемые
имена (`grep` по `tests/`) только три удаляемых файла и
`..._shared_state_rules.py` (AC-2/3/4 удаляются, AC-1 правится). Все они
в перечне мандата ТЗ. Тесты AC-6 и пары размера/`scope=` зависят только
от `SCOPE_ADR`, `NO_SIZE_MARK`, `LONG_LIVED_SAMPLE`, `random_task_id`,
`plank_label`, `size_line`, `scope_source`. Их удаление требования не
задевают. Других вызывающих у `_fixture_table`/`_FixtureScope`/
`weakened_helpers` в `tests/` с общими фикстурами нет. Раздела
«Меняемое поведение» в SPEC нет; почему — объяснено в SPEC.md:226-235,
и объяснение сходится с кодом: ожидание держит константа модуля :23,
`method_literal_keys` :6312 смотрит литералы метода и его помощников.

## Пути обхода гейтов
- **е1** (из в1): исполнитель пишет вариант со ссылкой буквально —
  `entry[0] == "link" and entry[2] == цель` — и заявляет в «Ловит мутацию»
  `os.stat`. Тест зелёный и при мутации. Если в `mutation-run` мутацию
  наложить глобально (`os.lstat = os.stat`), тест покраснеет из-за ELOOP
  в обходе, и заявка будет выглядеть подтверждённой. При этом свойство
  «запись ссылки снимается без разыменования» не держится.
- **е2**: правка текста AC-1 идёт через константу модуля `SCOPE_ADR`.
  Гейт неослабления сравнивает литералы методов и помощников первого
  уровня, а не констант модуля. Сужение `SCOPE_ADR` до слабой подстроки
  (например «запрещена») гейт по константе не увидит; увидит только по
  f-строке :97 и регулярному выражению :118. AC-3 требует полную строку
  «фикстура уровня <scope> запрещена — только уровня функции», значит
  сверять надо её целиком. Ревью стоит проверить, что новое ожидание не
  короче этой строки.
- **е3** (из в3): мёртвые `_SandboxRefs`/`_sandbox_class_names`/поле
  `statements` могут остаться, и AC-5 это пропустит.

## Вердикт
concerns. SPEC выполнима и в целом верна; мандат на удаление и правку
тестов ТЗ передаёт Оператору на гейт. Отклонения:

1. **в1/е1 (существенное).** SPEC.md:106-113 — мутация «`os.stat` вместо
   `os.lstat` в `_snapshot_entry`» не ловится формой `("link", …, цель)`
   и отсутствием ключей под ссылкой. Опыт: `('link', 68, цель)` против
   `('link', 192, цель)`, ключей под ссылкой 0; код
   `tests/sandbox.py:2350-2354`. Надо требовать размер записи, равный
   `os.lstat(ссылка).st_size`, или назвать другую мутацию
   (`followlinks=True` в `tests/sandbox.py:2371`).
2. **в2.** SPEC.md:101-114 — нет требования убить и собрать процесс
   `live_child` внутри варианта и вернуть окружение, каталог и `config`.
   Без этого возможна утечка в соседние проверки отпечатка
   (`tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py:151`).
3. **б1.** SPEC.md:58 — «часть `assertion_changes` (:2470-2480)»: на деле
   это `_changed_fixture_names` (`scripts/guard.py:2445`), и код механизма
   там :2470-2477 и :2484-2485.
4. **а1.** SPEC.md:216 — «полный набор `tests/` зелёный» из AC-5 ТЗ
   вынесен в «Не входит».
5. **в3/е3 (мелкое).** У требования 8 и у части удалений требований 2–3
   нет критерия; написание «ADR-0032 п. 4» в коде (`scripts/guard.py:2039`,
   `:4717`, `:4719`; `tests/sandbox.py:2288`, `:2452`) расходится с «п.4»
   в SPEC.md:93.
6. **б2 (мелкое).** SPEC.md:27 — `tests/sandbox.py:1550`, на деле :1552.
