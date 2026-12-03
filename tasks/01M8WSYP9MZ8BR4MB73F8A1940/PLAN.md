---
task: 01M8WSYP9MZ8BR4MB73F8A1940
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: автопроход гейта SPEC канарейкой пишет ту же деталь, что approve Оператора

## Подход
В `orchestrator/canary.py` — открытая функция `spec_gate_detail(next_state)`:
для `"tests_writing"` возвращает саму константу
`advance_gates.tests_writing.SPEC_GATE_PASSED_DETAIL` (импорт внутри функции,
как в `fsm.py:1615`, — модульный импорт дал бы цикл через `acceptance` →
`fsm`), для прочих состояний — прежний текст канарейки. `_pass_spec_gate`
(`canary.py:1376`) пишет переход с деталью `spec_gate_detail(next_state)`.
Метку канарейки по-прежнему несёт исполнитель `CANARY_MARK_ACTOR`.

## Шаги
1. `orchestrator/canary.py`: функция `spec_gate_detail` перед
   `_pass_spec_gate`; вызов её в `store.set_state` вместо литерала; карта
   кода `python3 scripts/codebase_map.py`. Проверка — долгоживущие AC-1/AC-2
   в `tests/test_canary.py` (написаны test_author, не правятся) и планка
   AC-3 (`plank-run`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 (ничего вне `_pass_spec_gate` не меняется) |

## Влияние на систему
Гейт «честный FAIL_TO_PASS» (`_spec_anchor`), `approve` Оператора, прочие
автопроходы канарейки не меняются. Канареечный вход в `tests_writing`
становится законным первым входом цикла `auto` (`_LEGIT_FIRST_ENTRY_DETAILS`,
`auto.py:352`) — ожидаемое выравнивание с путём `approve` (решение 3 SPEC).
Тесты не ослабляются. Откат — revert одного коммита.

## Риски
Цикл импорта при модульном импорте — снят импортом внутри функции.

## Предложения системе
