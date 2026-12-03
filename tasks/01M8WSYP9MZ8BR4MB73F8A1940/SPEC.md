---
task: 01M8WSYP9MZ8BR4MB73F8A1940
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/canary.py, tests/test_canary.py
budget_usd: 25
---

# SPEC: автопроход гейта SPEC канарейкой пишет ту же деталь, что approve Оператора

## Контекст
Гейт выхода из `tests_writing` «честный FAIL_TO_PASS» ищет опору перечня
«Зелёный с рождения» по записи перехода в `tests_writing` с деталью, равной
`SPEC_GATE_PASSED_DETAIL` (`orchestrator/advance_gates/tests_writing.py:919`,
поиск — `_spec_anchor`, `tests_writing.py:950`, сравнение на равенство).
`approve` Оператора пишет именно эту деталь (`orchestrator/fsm.py:1615-1617`),
а автопроход гейта SPEC канарейкой (`orchestrator/canary.py`, `_pass_spec_gate`)
пишет свой текст «canary: гейт SPEC пройден автоматически (эквивалент
operator approve)» при любом следующем состоянии. С коммита a9909ccc задачи
пульта в границе этого гейта, опора у канареечной задачи с AC-разметкой не
находится, и канарейка красная на каждом прогоне — непригодна для сверки пина.
Метку канарейки уже несёт исполнитель записи (`CANARY_MARK_ACTOR`), текст
детали для неё не нужен.

Ожидаемое следствие (решение Оператора 3 на гейте SPEC): та же деталь
литералом входит в перечень законного первого входа цикла `auto`
(`orchestrator/auto.py:352`, `_LEGIT_FIRST_ENTRY_DETAILS`). После правки
канареечный вход в `tests_writing` становится законным первым входом для
цикла `auto` так же, как вход после `approve` Оператора (канарейка ведёт
задачу через `auto.cmd_auto`). Это выравнивание с настоящим путём, не поломка;
`orchestrator/auto.py` задача не меняет.

## Требования
1. В `orchestrator/canary.py` появляется открытая функция
   `spec_gate_detail(next_state: str) -> str`: для `"tests_writing"` она
   возвращает `SPEC_GATE_PASSED_DETAIL` — саму константу модуля
   `orchestrator/advance_gates/tests_writing.py`, не копию её текста; для
   прочих состояний — прежний текст «canary: гейт SPEC пройден автоматически
   (эквивалент operator approve)». Константа берётся импортом внутри функции,
   как в `fsm.py`: модуль гейта на уровне модуля импортирует
   `orchestrator/advance_gates/acceptance.py`, а та — `fsm` (транзитивно;
   `fsm` сам импортирует модуль гейта), модульный импорт дал бы цикл.
2. `_pass_spec_gate` пишет переход из `spec_gate` с деталью
   `spec_gate_detail(next_state)`.
3. Не меняются: гейт «честный FAIL_TO_PASS», его опора (`_spec_anchor`) и
   тексты отказов; `approve` Оператора; исполнитель записи канарейки
   (`CANARY_MARK_ACTOR`); прочие автопроходы канарейки. Существующие тесты не
   меняются.

## Критерии приёмки
Тесты AC-1 и AC-2 дописываются функциями в файл тестов модуля
`tests/test_canary.py` (ADR-0033 пп.7–8): стиль pytest, малые, фиксированные
входы, без песочницы и без git, без `parametrize`; только открытые имена
(`canary.spec_gate_detail`, `tests_writing.SPEC_GATE_PASSED_DETAIL`) —
ограничения guard для долгоживущих файлов (`_GIT_MODULES` и признаки закрытых
имён в `scripts/guard.py`). Каждый тест первой строкой утверждает наличие
`canary.spec_gate_detail` — на коде базы падает провалом проверки.

AC-1. `canary.spec_gate_detail("tests_writing")` — тот же объект, что
`orchestrator.advance_gates.tests_writing.SPEC_GATE_PASSED_DETAIL`: тест
утверждает тождество `canary.spec_gate_detail("tests_writing") is
tests_writing.SPEC_GATE_PASSED_DETAIL`, не равенство — деталь берётся из
константы гейта, а не копируется литералом. Ловит мутацию: канарейка пишет
свой текст. Ловит мутацию: текст детали скопирован литералом, а не взят из
константы гейта.
Поверхность решения: orchestrator.canary.spec_gate_detail("tests_writing") -> str

AC-2. `canary.spec_gate_detail("in_dev")` равна строке «canary: гейт SPEC
пройден автоматически (эквивалент operator approve)». Ловит мутацию: опорная
деталь пишется и при переходе мимо `tests_writing`.
Поверхность решения: orchestrator.canary.spec_gate_detail("in_dev") -> str

AC-3. (критерий подключения, разовый: тест в документах задачи
`acceptance_tests/`) Автопроход гейта SPEC канарейкой (`_pass_spec_gate`)
из состояния `spec_gate` — единственного состояния, где он принимает это
решение, — проверяется по обоим исходам:
- SPEC с AC-разметкой: задача переходит в `tests_writing`, деталь этой записи
  перехода в журнале равна выводу `canary.spec_gate_detail("tests_writing")`,
  и поиск опоры гейта «честный FAIL_TO_PASS» (`_spec_anchor` модуля
  `orchestrator/advance_gates/tests_writing.py`) её находит;
- SPEC без AC-разметки: задача переходит в `in_dev`, деталь этой записи
  перехода в журнале равна выводу `canary.spec_gate_detail("in_dev")` и не
  равна `SPEC_GATE_PASSED_DETAIL`.

Форма: временная БД и репозиторий песочницы `tests.sandbox` (как
`tests/test_canary.py::SpecGateArtifactSourceTest`), не `state.db` пульта и
не настоящий репозиторий. Ловит мутацию: `spec_gate_detail` есть, а
`_pass_spec_gate` её не зовёт. Ловит мутацию: опорная деталь пишется при
любом `next_state`, в том числе при переходе в `in_dev`.
Строки поверхности нет: решение (выбор детали) принимает функция AC-1/AC-2,
этот критерий — её подключение к записи перехода в БД; он разовый (не
долгоживущий тест), поэтому опора на закрытые имена в нём допустима по ТЗ.

## Оценка объёма и деление
Сработавшие сигналы (по отказу guard): «затронут инвариантный механизм»
(текст SPEC называет пути, упомянутые в `docs/invariants.md`, — модуль гейта
`tests_writing` и `fsm.py`; они только читаются, не меняются) и, как
следствие, «прогноз диффа не дан».

Прогноз диффа: 3 КиБ — одна функция и одна изменённая строка в
`orchestrator/canary.py`, две тестовые функции в `tests/test_canary.py`.

Обоснование монолита: правка — одна функция и её единственный вызов в одном
модуле (2 файла зоны, 3 критерия); часть «функция без вызова» не чинит
канарейку (AC-3 красный), часть «вызов без функции» невозможна. Резать нечего.

## Не входит
- Поиск опоры по исполнителю записи или по префиксу детали.
- Прочие автопроходы канарейки (приёмка, гейт мержа).
- Повтор канарейки на 97c8d1f3 — после слияния и `pin-update`.
- Правка `orchestrator/` вне `orchestrator/canary.py` — только чтение (ТЗ).
- Правка `scripts/guard.py` и `tests/sandbox.py` — только чтение (ТЗ).
- Правка `orchestrator/auto.py` (перечень законного первого входа) —
  следствие принято как ожидаемое, см. «Контекст».
- Правка существующих тестов — ТЗ, требование 3.

## Решения Оператора на гейте SPEC
- Решение 1 (тождество в AC-1): сверено с кодом —
  `orchestrator/advance_gates/tests_writing.py:919`, константа модуля;
  проверяется AC-1 (утверждение `is`) на функции, без песочницы.
- Решение 2 (AC-3 по обоим исходам, деталь = вывод функции, безопасная
  форма): сверено с кодом — `orchestrator/canary.py:1376-1379`, один вызов
  `store.set_state` для `tests_writing` и `in_dev`; проверяется AC-3 против
  временного дублёра (временная БД и репозиторий `tests.sandbox`).
- Решение 3 (следствие для `auto`): сверено с кодом —
  `orchestrator/auto.py:352-355`, литерал детали в
  `_LEGIT_FIRST_ENTRY_DETAILS`; записано в «Контекст», файлов не меняет,
  отдельного критерия нет (AC-3 без изменений). Уточнения по замечанию 4
  аудита — требование 1 (транзитивный импорт `fsm`) и «Не входит».

## Материалы
- ТЗ: `tasks/01M8WSYP9MZ8BR4MB73F8A1940/TZ.md`.
- `orchestrator/advance_gates/tests_writing.py:919` (константа), `:950`
  (`_spec_anchor`); `orchestrator/fsm.py:1615-1617` (`approve`, импорт внутри
  функции); `orchestrator/canary.py` (`_pass_spec_gate`, `_spec_gate_next_state`).
- Бюджет: ТЗ называет рамку $20, но планка калибровки не ниже $25
  (`config.BUDGET_CALIBRATION_FLOOR_USD`, класс «до 5 критериев, до 3 файлов»)
  — поставлено $25.
