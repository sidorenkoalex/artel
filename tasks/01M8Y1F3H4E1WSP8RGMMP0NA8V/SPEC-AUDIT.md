---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/merge_outcome_sandbox.py, tests/sandbox.py, tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py, tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py, tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py, tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py, tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py, tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py, tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py, tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py, tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_approve_acceptance_full_suite.py, tests/test_artel.py, tests/test_branch_freshness_gate.py, tests/test_fsm.py, tests/test_fsm_autogate.py, tests/test_invariants.py, tests/test_manual_check.py, tests/test_merge_after_module.py, tests/test_merge_outcome_module.py, tests/test_suite_lock.py, tests/test_x.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_autogate.py; в) защищённые пути: tests/test_invariants.py; г) budget_usd 95 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033"
spec_sha: e9bc35bd45894ce2dd6c59106df6ebe630ff199d
schema_version: 5
---

# SPEC-AUDIT: отметка исполнения manual-критерия — условие approve

Аудит шестой редакции SPEC (sha содержимого e9bc35bd, сверено
`git hash-object`). Код — рабочий каталог на пине 182b6161. Решения
Оператора на гейте SPEC №1–№4 и ANSWER-1 учтены как ANSWER-n: отклонения,
которые они прямо снимают, не поднимаются. Основной предмет этого круга —
перенос решений №4.1–№4.4 и их следствия.

## ТЗ и SPEC
Требования ТЗ 1–6 и критерии ТЗ AC-1–AC-17 перенесены. Расхождения с ТЗ
объяснены решениями гейта и ANSWER-1 (порядок чтения и fail-closed — №1.1,
№2.3, №2.4, №3.3; `pending` — №1.2, №2.4; класс «пропуск» AC-12/13 — №1.3;
AC-18–AC-20 — №1.5; AC-17 у разработчика — №3.1; AC-21 — №2.2; требование 7 и
AC-22 — №2.1, №3.2, №3.4, ANSWER-1).

Решения четвёртого гейта:
- №4.1 — внесено: исключение в требовании 5 (декоратор на
  `test_ac11_unreadable_docs_ref_refuses`), третья форма в требовании 7,
  проверка в AC-22 (а). **Расхождение:** решение говорит «та же форма
  допустима для любого теста перечней … — с перечислением таких тестов в
  SPEC», а SPEC (требование 7, абзац «Третья законная форма») разрешает
  разработчику применить её к другому тесту перечней, назвав его в PLAN.md.
  Перечень формы тем самым открыт и не проходит гейт SPEC; AC-22 (а)
  проверяет место декоратора только для `test_ac11_…`. Отклонение 1.
- №4.2 — внесено: AC-17 одной функцией, первая строка `find_spec`, затем (а)
  и (б); слов «засчитывает по (б)» нет.
- №4.3 — внесено: условие красной фазы называет AC-1–AC-14, AC-19, AC-20 и
  явно тесты AC-11 в `tests/test_artel.py`, AC-12/AC-13 в `tests/test_fsm.py`.
- №4.4 — внесено: AC-22 (а) по каждому тесту перечней, `test_ac2_…`
  исключён (его держит AC-17).

Перечни требования 7 совпадают с ANSWER-1 поимённо: 72 = 17+9+9+6+6+5+4+4+3+2+2+1+1+1+1+1,
перечень 2 — 12; итого 84 в AC-22 (б). Требований сверх ТЗ и решений нет.

## Факты против кода
Подтверждено чтением рабочего каталога:
- `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:169` —
  `self.seed = random.randrange(1 << 32)` в `DocsSandbox.setUp`; `:520` —
  `tests, manual = self.rng.randrange(1, 5), self.rng.randrange(0, 3)`;
  `:474` — `class ArtelMergeTest(MergeSandbox)`; `:507` — `test_ac2_…`;
  `:734` — `test_ac11_unreadable_docs_ref_refuses` того же класса;
  `:357-370` — `cli` зовёт `artel.main()` в процессе (подмена атрибута модуля
  действует); `:372-383` — `approve` стенда, до трёх вызовов. Импорт
  `from unittest import mock` — `:67` (декоратору нужен ещё импорт
  `manual_check`, правка вне функций, требованием 5 не запрещена).
- `orchestrator/fsm.py:1718/1724` (`_approve_acceptance`, подтяжка первой),
  `:1758/1775` (`_approve_merge_gate`, `merge_after.merge_gate_refuses`
  первой), `:1941` (`confirm_fixation` до таблицы), `:1965-1975` (таблица,
  флаги через `partial`), `:309` (`pull.evaluate` в
  `_pull_main_or_escalate`), `:1462-1465` (предикат skip_tests/версия < 2).
- `orchestrator/fsm_autogate.py:17` — `acceptance_gates` (подмена AC-18
  `fsm_autogate.acceptance_gates.long_lived_texts` возможна), `:150`
  (`ls_tree … or []`), `:161` (`text is None` пропускается молча), `:176`
  (`has_files = bool(py_paths or pairs)`), `:388` (`if not has_files`).
- `scripts/guard.py:802-803` — версия ниже 2 → `requires_ac_markup` ложно;
  `orchestrator/pull.py:651` — тот же предикат.
- `orchestrator/advance_gates/tests_writing.py:698` — запись `M` по файлу не
  из `guard.module_test_files` идёт в `_diff_entry_error`; `:1087`
  `_check_failure_kind`; `:1376-1377` — проверка вида провала по каждой
  записи критерия.
- `tests/fixtures.py:65` — `tmp_root`; `tests/sandbox.py:694`
  `isolate_keychain_and_role`, `:1206` `declared_artel_profile`, `:1881`
  `TmpRootTest`, `:2198` `RealGitSandbox(TmpRootTest)`, `:2571`
  `LightTransitionSandbox(TmpRootTest)`.
- `tests/test_fsm.py`, `tests/test_artel.py`, `tests/test_manual_check.py`,
  `orchestrator/manual_check.py` на базе нет; `tests/test_fsm_autogate.py` есть.

Опыт (вне репозиториев пульта, только чтение): гейт формы
`test_form.form_findings` на тройке «база / голова» файла стенда закрытия с
добавленными в `test_ac2_…` вызовами `manual-check` и утверждениями их
успеха, импортом `manual_check` и декоратором `mock.patch.object(manual_check,
"approve_refuses", …)` на `test_ac11_…` — находок нет (`[]`):
`self.rng.randrange` правилом случайного входа не судится
(`orchestrator/test_lint.py:355-393` судит только имена модуля `random`),
`DocsSandbox.setUp` не меняется. Правка подготовки в
`tests/test_approve_acceptance_full_suite.py` — тоже `[]`. Гейт формы
правку требований 5 и 7 не остановит.

## Проверяемость критериев
Все AC-n с правилом несут строку «Поверхность решения» либо фразу, почему
её нет (AC-16, AC-17, AC-20, AC-21, AC-22). Красная фаза: тесты AC-1–AC-14,
AC-19, AC-20 падают на базе первой строкой `find_spec` (провал проверки,
`tests_writing.py:1087`), AC-15/AC-18 — `hasattr`; AC-17/AC-22 — первой
строкой `find_spec`; AC-16 и AC-21 — поведением (на базе `approve` не
отказывает; команды `manual-check` нет). Опасных форм (рекурсия git, хуки,
меняющие команды против настоящего репозитория) нет: AC-16 — песочница
`tests/sandbox.py`, AC-17/21/22 — pytest с пределом времени в рабочей копии.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | разбор не останавливается на первом не-слиянии / не включает его |
| AC-2 | да | отметка засчитывается только на точной голове |
| AC-3 | да | в счёт идут прошлый визит, чужой sha, не-operator, иное действие |
| AC-4 | да | решает первая отметка; fail считается отметкой; порядок частей |
| AC-5 | да | пустая цепочка пропускает при manual / отказывает без manual |
| AC-6 | да | без VISIT_ACTION не засчитывается ничего |
| AC-7 | да | нет `--first-parent`; ошибка git — пустая история |
| AC-8 | да | причина чтения не отказывает; журнал не из БД; head_chain зовётся без нужды |
| AC-9 | да | в журнал пишется префикс sha, итог не обрезан |
| AC-10 | да | отметка вне приёмки, по чужой голове, не manual, пустой итог |
| AC-11 | да | команда в белом списке; признак роли после lease; порядок аргументов |
| AC-12 | да | проверка после подтяжки / нет её; `--accept-red` снимает; отказ всегда; подмена песочницы накрыла тест |
| AC-13 | да | проверка только на приёмке; флаг гейта мержа снимает |
| AC-14 | да | подсказка из разбора строки; fail выпал; шаблон вместо значений |
| AC-15 | да | skip/ci в номерах; читаются только `test_*.py`; исключение шире `requires_ac_markup` |
| AC-16 | да | связка планка + `git rev-list` + журнал не собрана в живом пути |
| AC-17 | да | правка ослабила утверждения `test_ac2_…`; прогон при manual = 0 |
| AC-18 | да | пустая/непрочитанная планка или SPEC.md пропускает; вечный отказ законно пустой планке; отказ планке из долгоживущих |
| AC-19 | да | отказ превращён в запись или пропущен |
| AC-20 | да | диспетчер принимает неверное число аргументов |
| AC-21 | да | test_ac2 проходит подменой, а не отметками; при manual = 0 |
| AC-22 | да | правка утверждений/вызовов approve, удаление/пропуск теста перечня, путь теста перечня 2 отрезан |

Пробел AC-22 (а): место декоратора проверяется только у `test_ac11_…`;
декоратор на другом тесте перечней (разрешённый SPEC через PLAN.md)
критерием не держится — часть отклонения 1.

## Зоны
Зоны покрывают все файлы требований: модуль, `fsm.py`, `fsm_autogate.py`,
`artel.py`, четыре файла модулей тестов, стенд закрытия, обе общие
песочницы и все 21 файл перечней требования 7 (перечни 1 и 2 сверены с
полем `zones`). Защищённых путей (`config.PROTECTED_PATHS`) в зонах нет;
`tests/test_invariants.py` — только чтение с эскалацией при краснеющем
тесте. Пять файлов перечней вида `tests/test_<имя>.py` без префикса id
(`test_approve_acceptance_full_suite`, `test_branch_freshness_gate`,
`test_suite_lock`, `test_merge_outcome_module`, `test_merge_after_module`)
`guard.module_test_files` сочтёт файлами модуля задачи
(`scripts/guard.py:5031-5048`) — на `tests_writing` их никто не трогает, а на
`in_dev` гейт кода вне функций (`advance_gates/module_code.py`) судит только
файлы с функциями перечня задачи; препятствия нет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_approve_acceptance` — новая первая проверка | подтяжка main, перечень долгоживущих, полный набор — `orchestrator/fsm.py:1724-1737` | да, порядок прежний после новой | AC-12 (класс «пропуск» доходит до `pull.evaluate`), 30+ тестов перечней требования 7 | принято SPEC |
| `_approve_merge_gate` — новая первая проверка | зависимости мержа и тело гейта — `orchestrator/fsm.py:1775` | да | AC-13 (класс «пропуск»), тесты перечней | принято SPEC |
| `test_ac2_closing_retro_…` — добавлены вызовы `manual-check` | RETRO закрытия несёт исход, стоимость, счётчики — `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:530-537` | да, утверждения не меняются | сам тест; AC-17 (а)+(б), AC-21 | мандат «Даю мандат» 03.12, ANSWER до гейта неослабления |
| `test_ac11_unreadable_docs_ref_refuses` — декоратор подмены | отказ мержа при нечитаемой ссылке — `…merge_closing.py:758-763` | да | сам тест; AC-22 (а)(б) | решение №4.1 |
| 83 теста перечней (кроме test_ac2) — подготовка | их собственные пути `approve` (ANSWER-1) | да | AC-22 (а) — утверждения и вызовы approve равны базе; (б) — все зелёные, настоящая проверка не вернула True | мандат «Мандат и зоны (а)», ANSWER до гейта неослабления |
| `_plank_sources` — не меняется для прочих | автогейт приёмки — `orchestrator/fsm_autogate.py:137-176, 388` | да | существующие тесты `tests/test_fsm_autogate.py` | требование 1 |

Строк «остаётся, не покрыто» нет. Раздела «Меняемое поведение» нет —
литералы утверждений не меняются; это верно для требований 5 и 7.

## Пути обхода гейтов
- Открытый перечень третьей формы (отклонение 1): разработчик вправе
  поставить декоратор `approve_refuses → False` на любой тест перечней,
  назвав его в PLAN.md; AC-22 (б) такой тест не ловит (подменённая функция
  не вызывается и не возвращает True). Для тестов перечня 2 это и есть
  законное приспособление, но выбор «декоратор вместо планки/SPEC стенда»
  уходит из-под гейта SPEC, вопреки словам решения №4.1.
- Подмена в песочнице на уровне `TmpRootTest` накрыла бы тесты задачи —
  закрыто требованием 7 (снятие подмены) и утверждением AC-12 о
  `__module__`/`__qualname__`; накрыла бы `test_ac2_…` — закрыто AC-21
  («настоящая `approve_refuses` вызвана хотя бы раз»).
- Иных путей буквального исполнения в обход смысла не найдено.

## Вердикт
`concerns`. Отклонение одно, решаемо Оператором на гейте:

1. SPEC.md, требование 7, абзац «Третья законная форма» — «разработчик,
   применивший её к другому тесту перечней, называет его в PLAN.md» —
   расходится с решением гейта №4.1 («с перечислением таких тестов в SPEC»):
   перечень тестов с декоратором открыт и не проходит гейт SPEC, а AC-22 (а)
   проверяет место декоратора только у
   `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:734`. Варианты:
   (а) принять как есть — допуск PLAN.md считать уточнением №4.1;
   (б) убрать допуск PLAN.md — декоратор только у перечисленного в SPEC теста.

Прочие решения №1–№4 и ANSWER-1 перенесены, факты о коде подтверждены,
критерии проверяемы и безопасны в красной фазе.
