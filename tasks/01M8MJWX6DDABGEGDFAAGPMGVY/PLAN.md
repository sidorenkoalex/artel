---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Запись проекта: поле sandbox принимает только off, пока песочницы нет

## Подход
Правило — публичная функция `orchestrator.targets.sandbox_error(entry) -> str`
на плоской записи: без ключа `sandbox` или со значением ровно `'off'` —
`""`, иначе причина `'<значение>', допустимо только 'off' — песочница не
построена: docs/deferred/untrusted-project-isolation.md` (значение через
`repr`, без `strip`/`lower`). Подключение — одно место, `targets.check`
(после проверки `ref_required`): текст `<файл>: target '<имя>': поле
'sandbox' — <причина>`. `check` зовут и чтение `targets.yaml` пульта
(`load()`/`layers()`), и `merge_local` (локальный слой после сведения),
поэтому `target-set` получает отказ из сверки `_merge_mismatches` без
правки `orchestrator/projects.py`. Прежняя проверка
`_check_local_sections` (`'policy.sandbox'` — не непустая строка) остаётся:
она срабатывает раньше `check` и сохраняет форму имени поля слоя для
значения-не-строки (AC-2 г). Умолчание в сведённую запись не
подставляется. Бюджет SPEC не пересматривается.

## Шаги
1. `orchestrator/targets.py`: `SANDBOX_DEFERRED`, `sandbox_error`, вызов в
   `check`.
2. Девять функций мандата (`ANSWER-1.md`, «Мандат»; SPEC «Меняемое
   поведение»): `policy.sandbox` → `policy.ref_required` в аргументах,
   ключах утверждений, деталях журнала и строках описания;
   `test_ac3_policy_sandbox_moves_to_top_level` — перебор только `"off"`,
   строка «Сценарий» — «только `off`». Прочие функции (`test_ac7_*`,
   `test_ac8_old_refusals_unchanged`, `test_ac8_usage_tail_refusals`,
   `test_ac5_format_refusal_names_file_entry_field`) не тронуты.
3. Регенерация `docs/codebase-map.md`.

Проверено: `python3 -m pytest` по долгоживущим файлам задачи и пяти
файлам зоны + `test_01m5scgsqn0at0b07h7m9803ra_doctor_layer.py`,
`test_01m5scgsqn0at0b07h7m9803ra_targets_migrate.py`, `test_multitarget.py`
— 256 passed; `plank-run` — 3 passed; временная мутация
`str(v).strip().lower() == "off"` в `sandbox_error` — 8 красных в
`tests/test_01m8mjwx6ddabgegdfaagpmgvy_sandbox_rule.py`, код возвращён.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 (умолчание не подставляется; `off` — строка из `yamlmini`) |
| 3 | 1 (через `merge_local` в сверке `target-set`) |
| 4 | 1 (новой проверки `doctor` нет; `doctor` читает `layers()` → `check`) |
| 5 | 1 (`projects.py` не меняется; прежняя проверка не-строки сохранена) |
| 6 | 2 |
| 7 | долгоживущие файлы test_author, не правились |

## Влияние на систему
Каждое чтение записей пульта (`load`, `layers`, `target`) теперь
отказывает записи с `sandbox` ≠ `off`. `targets.yaml` несёт `sandbox:
off` — читается; в локальном слое главной копии на 30.11 поля нет
(ANSWER-1, матрица) — сверку перед pin-update делает Оператор. Тесты не
ослаблены сверх мандата: девять функций переведены на поле без
ограничения значения, их утверждения и мутации прежние; число функций и
утверждений не убыло. Откат — revert merge-коммита.

## Риски
- Запись локального слоя Оператора с `policy.sandbox: required` после
  pin-update остановит все команды пульта на чтении записей — так и
  задумано, текст отказа называет файл, запись и поле.

## Предложения системе
- Сторож bash в шаге роли отклоняет `ls` и составные команды с `sed -i` —
  временную мутацию пришлось делать через Edit дважды; подсказка в миссии
  о допустимом способе мутации сэкономила бы попытку.
