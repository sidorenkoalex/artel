---
task: 01M8MJWX6DDABGEGDFAAGPMGVY
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Запись проекта: поле sandbox принимает только off, пока песочницы нет

## Фаза A — план
Таблица покрытия PLAN полна (требования 1–7). Шаги размера MR. Подход
(одно место подключения — `targets.check`, которое зовут и чтение
`targets.yaml` пульта, `targets.py:285`/`:388`, и `merge_local`,
`targets.py:556`, `local=True`) не конфликтует с архитектурой и не трогает
`orchestrator/projects.py`. «Влияние на систему» совпадает с диффом:
`orchestrator/targets.py`, девять функций мандата, карта. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `sandbox_error` (`targets.py:981-988`) — точное `== "off"`, без `strip`/`lower`; отказ в `check` (`:1047-1049`) — `target '<имя>': поле 'sandbox' — '<значение>', … песочница не построена: docs/deferred/…`. Покрыты и запись пульта, и локальный слой после сведения. |
| 2 | OK | Без ключа — `""`, умолчание не подставляется; `off` из `yamlmini` — строка (тесты AC-2 б/в, AC-3). |
| 3 | OK | `target-set … policy.sandbox required` отказывает через сверку, файл и копии нетронуты (`test_ac4_target_set_required_refused`). |
| 4 | OK | Новой проверки `doctor` нет; `doctor` читает `layers()` → `check`. |
| 5 | OK | `projects.py` не тронут; прежняя проверка `_check_local_sections` (`targets.py:605-608`) сохранена — форма `'policy.sandbox'` для не-строки. `NO_JOURNAL` для «журнал недоступен» прежний (тест зелёный). |
| 6 | OK | Дифф тестов — ровно девять функций мандата ANSWER-1 и ровно названные замены; утверждения, параметризация, «Ловит мутацию» сохранены (в `test_ac3_policy_sandbox_moves_to_top_level` перебор — `choice(["off"])`, строка «Сценарий» — «только `off`»). Функции 5.3 (`test_ac7_*`, `test_ac8_old_refusals_unchanged`, `test_ac8_usage_tail_refusals`, `test_ac5_format_refusal_names_file_entry_field`) не тронуты. Гейт неослабления — все изменения «покрыто мандатом ANSWER-1». |
| 7 | OK | Долгоживущие файлы test_author: `tests/test_01m8mjwx6ddabgegdfaagpmgvy_sandbox_rule.py`, `…_target_set_sandbox.py`; заявки «Ловит мутацию» у каждого теста, `config.TARGETS`/`PROJECTS` — во временном каталоге. |

## Замечания
Нет blocker/major/minor.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider` по двум долгоживущим файлам задачи и пяти файлам зоны (`test_projects_target_set.py`, `test_01m5scgsqn0at0b07h7m9803ra_local_layer.py`, `test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py`, `test_01m6phs9xqtppz73v80acgszjs_target_set_key.py`, `test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py`) — 186 passed.
- `artel.py plank-run 01M8MJWX6DDABGEGDFAAGPMGVY` — 3 passed, код выхода 0.
- Временная мутация 1: текст отказа без «поле 'sandbox'» (`targets.py:1049`) — 5 красных (AC-2[required], AC-3[required-load/layers], AC-4 ×2). Код возвращён.
- Временная мутация 2: правило только для локального слоя (`sandbox_error(entry) if local else ""`) — 8 красных (AC-3 запись пульта). Код возвращён, `git status` чист.
- `python3 scripts/codebase_map.py` — расхождение с закоммиченной картой только в `built_at_sha`; изменение отменено.

## Предложения системе
- Сторож bash шага ревью отклоняет составную команду с heredoc-правкой файла для временной мутации; мутацию пришлось делать через Edit — подсказка о допустимом способе в миссии ревьювера сэкономила бы попытку (то же отметил разработчик в PLAN).
