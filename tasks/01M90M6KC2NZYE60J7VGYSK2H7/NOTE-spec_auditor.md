# Записка spec_auditor

## Выяснено
- Круг 2: SPEC sha 018ee56b совпадает с миссией; решения гейта 1–9 перенесены (SPEC.md:169–171, 215–230, 312–318, 439–446, 463–468, 488–496, 531–536, 541–547, 580–606, 623–628, 640–644).
- Опыт: TOOL_ID 4 свободен, повторный use_tool_id(4) — ValueError «tool 4 is already in use»; DEBUGGER/COVERAGE/PROFILER/OPTIMIZER = 0/1/2/5 (константы, в рантайме get_tool все None); realpath("<string>") при chdir в tmp/orchestrator = tmp/orchestrator/<string>; tmp_path pytest уже realpath; qualname лямбды в методе C.m.<locals>.<lambda>, CO_OPTIMIZED у тела модуля/класса нет. Литерал AC-12 — шесть знаков ASCII (repr проверен).
- Новые пробелы ловли (были и в круге 1, не названы): AC-15 — последовательность AC-13 без logfinish/setup, мутация «map без переменной» не ловится; test_outcome «только setup passed» → None не закреплено; два определения с одним именем; годность прочего без записи контроля; оба фильтра ENV_IDS+ENV_PATHS.
- Сканы пакета (dead_definitions, bare_python3, terminal_literal, sleep_guard) новые модули не задевают.

## Не сработало
- `cd … && git` и `cd /tmp && timeout` отклоняются — python3 -c с абсолютными путями.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict concerns.

## Чего не хватило
- нет.
