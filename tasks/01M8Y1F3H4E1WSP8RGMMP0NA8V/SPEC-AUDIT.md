---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/merge_outcome_sandbox.py, tests/sandbox.py, tests/test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py, tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py, tests/test_01m45fjvgqt1k0p8hdexzx6hs7_profile_refusals.py, tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py, tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py, tests/test_01m4beg0003ch0qa1gy0pxat03_canary_suite_skip.py, tests/test_01m4begqavvwchfcw6bebb0xvt_ci_acceptance.py, tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py, tests/test_01m5c6qa6s3ry9ps4h9zj58wq0_canary_window.py, tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py, tests/test_01m6ezxvfg405y1btfdsgbks8e_pair_support.py, tests/test_01m6n7cykdamakenx60cbk7vqx_pair_open.py, tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py, tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py, tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py, tests/test_approve_acceptance_full_suite.py, tests/test_artel.py, tests/test_branch_freshness_gate.py, tests/test_fsm.py, tests/test_fsm_autogate.py, tests/test_invariants.py, tests/test_manual_check.py, tests/test_merge_after_module.py, tests/test_merge_outcome_module.py, tests/test_suite_lock.py, tests/test_x.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_autogate.py; в) защищённые пути: tests/test_invariants.py; г) budget_usd 95 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033"
spec_sha: af9be6a13bfe1b2d58277d00ae36151bb5d1de63
schema_version: 5
---

# SPEC-AUDIT: отметка исполнения manual-критерия — условие approve

Аудит седьмой редакции SPEC (blob af9be6a1 — `git rev-parse
98fc701e3:tasks/<id>/SPEC.md`, совпадает со sha миссии). Код — рабочий
каталог на пине 182b6161 (HEAD = 182b6161f, без изменений с прошлого
аудита). Решения Оператора на гейте SPEC №1–№5 и ANSWER-1 учтены как
ANSWER-n. Разница с шестой редакцией (e9bc35bd, `git diff 1a50a0e65
98fc701e3`) — ровно перенос решения №5.1: два места (требование 7, абзац
«Третья законная форма»; AC-22 (а) и строка «Ловит мутацию»). Остальной
текст SPEC байт в байт равен проверенной шестой редакции; её разбор по
разделам а–е (прошлый SPEC-AUDIT, spec_sha e9bc35bd) повторно сверен по коду
ниже.

## ТЗ и SPEC
Требования ТЗ 1–6 и критерии ТЗ AC-1–AC-17 перенесены; отступления от ТЗ
объяснены решениями гейта и ANSWER-1 (fail-closed и порядок чтения — №1.1,
№2.3, №2.4, №3.3; `pending` — №1.2, №2.4; класс «пропуск» AC-12/13 — №1.3;
AC-18–AC-20 — №1.5; AC-17 у разработчика — №3.1, №4.2; AC-21 — №2.2;
требование 7 и AC-22 — №2.1, №3.2, №3.4, №4.1, №4.4, ANSWER-1; условие
красной фазы — №4.3).

Решение №5.1 (вариант (б)) — внесено полностью:
- допуск «называет его в PLAN.md» удалён; декоратор на методе допустим
  только у перечисленных в SPEC тестов (сейчас один —
  `…merge_closing.py::ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses`),
  иначе — эскалация с именем теста и причиной (SPEC, требование 7, абзац
  «Третья законная форма»);
- AC-22 (а) дополнен: декоратор подмены `manual_check.approve_refuses`
  (`mock.patch.object`/`mock.patch`) во всех файлах перечней 1 и 2 стоит
  ровно у тестов перечня третьей формы; строка «Ловит мутацию: декоратор
  подмены у теста, не названного в SPEC» добавлена.

Отклонение 1 прошлого аудита этим снято. Противоречий между решениями
№1–№5 нет: №5.1 сужает №4.1 («с перечислением таких тестов в SPEC») и
совместимо с ним. Перечни требования 7 (72 + 12 = 84) по-прежнему совпадают с
ANSWER-1. Требований сверх ТЗ, решений и ANSWER-1 нет.

## Факты против кода
Повторно подтверждено чтением рабочего каталога (пин 182b6161):
- `orchestrator/fsm.py:1718` `_approve_acceptance`, `:1724` первым —
  `_pull_main_or_escalate`; `:1758` `_approve_merge_gate`, `:1775` первым —
  `merge_after.merge_gate_refuses`.
- `orchestrator/fsm_autogate.py:150` — `ls_tree(...) or []`; `:161` —
  `show` текста файла (рядом пропуск `None`); `:176` —
  `bool(py_paths or pairs)`; `:388` — `if not has_files`; `:392` —
  `manual_ns`.
- `scripts/guard.py:802-803` — версия ниже 2 даёт `requires_ac_markup` ложь.
- `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:169` —
  `random.randrange(1 << 32)`; `:520` — `manual = self.rng.randrange(0, 3)`;
  `:507` — `test_ac2_…`; `:734` — `test_ac11_unreadable_docs_ref_refuses`.
- Атрибута `approve_refuses` в `orchestrator/` и `tests/` на базе нет
  (`grep -rn approve_refuses` находит только имена тестов
  `test_approve_refuses_…`), поэтому условие AC-22 (а) «декоратор ровно у
  перечисленных» на базе ничего не находит лишнего.
Прочие адреса (`tests_writing.py:698/1087/1376`, `tests/fixtures.py:65`,
`tests/sandbox.py` классы, `pull.py:651`, `fsm.py:1462-1465`) подтверждены
прошлым аудитом; код с тех пор не менялся (HEAD тот же). Новых утверждений о
поведении внешних инструментов в правке нет.

## Проверяемость критериев
Правка затрагивает только AC-22. Новая часть AC-22 (а) проверяема
синтаксическим деревом: декоратор с целью `manual_check.approve_refuses`
над функцией/методом в 21 файле перечней ищется по узлам декораторов, не
по тексту. Замечание автору тестов (не отклонение): искать по цели
декоратора, а не по подстроке `approve_refuses` — в перечне 1 есть тест с
именем `test_approve_refuses_when_spec_read_fails_after_missing_plank`
(`tests/test_branch_freshness_gate.py:495`), текстовый поиск дал бы ложное
срабатывание. Красная фаза AC-22 — первая строка `find_spec` (провал
проверки), безопасна. Класс-декоратор на `ArtelMergeTest`, накрывший бы
`test_ac2_…`, ловит AC-21 (настоящая `approve_refuses` вызвана хотя бы раз).

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | разбор не останавливается на первом не-слиянии / не включает его |
| AC-2 | да | отметка засчитывается только на точной голове |
| AC-3 | да | в счёт идут прошлый визит, чужой sha, не-operator, иное действие |
| AC-4 | да | решает первая отметка; fail считается отметкой; порядок частей |
| AC-5 | да | пустая цепочка пропускает при manual / отказывает без manual |
| AC-6 | да | без VISIT_ACTION не засчитывается ничего |
| AC-7 | да | нет `--first-parent`; ошибка git — пустая история |
| AC-8 | да | причина чтения не отказывает; журнал не из БД |
| AC-9 | да | в журнал пишется префикс sha, итог не обрезан |
| AC-10 | да | отметка вне приёмки, по чужой голове, не manual, пустой итог |
| AC-11 | да | команда в белом списке; признак роли после lease; порядок аргументов |
| AC-12 | да | проверка после подтяжки / нет её; `--accept-red` снимает; отказ всегда; подмена песочницы накрыла тест |
| AC-13 | да | проверка только на приёмке; флаг гейта мержа снимает |
| AC-14 | да | подсказка из разбора строки; fail выпал; шаблон вместо значений |
| AC-15 | да | skip/ci в номерах; только `test_*.py`; исключение шире `requires_ac_markup` |
| AC-16 | да | связка планка + `git rev-list` + журнал не собрана в живом пути |
| AC-17 | да | правка ослабила утверждения `test_ac2_…`; прогон при manual = 0 |
| AC-18 | да | пустая/непрочитанная планка или SPEC.md пропускает; вечный отказ законно пустой планке |
| AC-19 | да | отказ превращён в запись или пропущен |
| AC-20 | да | диспетчер принимает неверное число аргументов |
| AC-21 | да | test_ac2 проходит подменой, а не отметками; manual = 0 |
| AC-22 | да | правка утверждений/вызовов approve; удаление/пропуск; путь перечня 2 отрезан; декоратор у неназванного теста |

## Зоны
Правка зон не меняет: поле `zones` то же, все 21 файл перечней, обе
общие песочницы, модуль, `fsm.py`, `fsm_autogate.py`, `artel.py`, четыре
файла модулей тестов и стенд закрытия покрыты. Защищённых путей в зонах
нет; `tests/test_invariants.py` — только чтение с эскалацией. Новое
правило («третья форма у другого теста — эскалация») зон не расширяет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `_approve_acceptance` — новая первая проверка | подтяжка, перечень долгоживущих, полный набор — `orchestrator/fsm.py:1724` и ниже | да, порядок прежний после новой | AC-12 (класс «пропуск»), тесты перечней требования 7 | принято SPEC |
| `_approve_merge_gate` — новая первая проверка | зависимости мержа и тело гейта — `orchestrator/fsm.py:1775` | да | AC-13 (класс «пропуск»), тесты перечней | принято SPEC |
| `test_ac2_closing_retro_…` — вызовы `manual-check` | RETRO закрытия: исход, стоимость, счётчики — `tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:507` и ниже | да, утверждения не меняются | сам тест; AC-17, AC-21 | мандат «Даю мандат» 03.12 |
| `test_ac11_unreadable_docs_ref_refuses` — декоратор подмены | отказ мержа при нечитаемой ссылке — `…merge_closing.py:734` | да | сам тест; AC-22 (а)(б) | решения №4.1, №5.1 |
| 83 теста перечней — подготовка | их собственные пути `approve` (ANSWER-1) | да | AC-22 (а) — утверждения и вызовы approve равны базе, декоратор только у названных; (б) — все зелёные, настоящая проверка не вернула True | мандат «Мандат и зоны (а)» |
| `_plank_sources` — для прочих не меняется | автогейт приёмки — `orchestrator/fsm_autogate.py:137-176, 388` | да | существующие тесты `tests/test_fsm_autogate.py` | требование 1 |

Строк «остаётся, не покрыто» нет. Раздела «Меняемое поведение» нет и не
нужно: литералы существующих утверждений не меняются.

## Пути обхода гейтов
- Открытый перечень третьей формы (прошлое отклонение) закрыт:
  декоратор у неназванного теста теперь ловит AC-22 (а), а нужда в нём ведёт
  к эскалации.
- Подмена в песочнице, накрывшая тесты задачи, — закрыта требованием 7 и
  утверждением AC-12 о `__module__`/`__qualname__`; накрывшая `test_ac2_…`
  (в том числе декоратором класса `ArtelMergeTest`) — AC-21.
- Иных путей буквального исполнения в обход смысла не найдено.

## Вердикт
`pass`. Отклонений нет: решение гейта №5.1 перенесено полностью
(SPEC, требование 7, абзац «Третья законная форма»; AC-22 (а)), прочий
текст SPEC равен проверенной шестой редакции, факты о коде подтверждены на
неизменном пине 182b6161, критерии проверяемы и безопасны в красной фазе.
Замечание без статуса отклонения: AC-22 (а) искать декоратор по цели в
синтаксическом дереве, не по подстроке (`tests/test_branch_freshness_gate.py:495`).
