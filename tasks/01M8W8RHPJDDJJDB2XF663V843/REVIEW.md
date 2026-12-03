---
task: 01M8W8RHPJDDJJDB2XF663V843
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: команда mutation-run работает у записи проекта с одним компонентом и отчётом

## Фаза A — план
Таблица покрытия полна (требования 1–4 → шаги 1–2). Раздел «Итерация 2»
и риск «запись годна, профиль не прочитан» теперь описывают ровно то, что
сделано: `_reported_component` отдаёт `None` при исходе `profile_of`, отличном
от `PROFILE_PRESENT`. «Влияние на систему» совпадает с инкрементальным diff:
`orchestrator/mutation_run.py` (+4 строки условия и докстринг) и новый
`tests/test_mutation_run_profile.py`; `suite_run`, `acceptance`,
`repo_context`, `project_profile` не тронуты. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Запись вида записи пульта (с/без `runner: pult-pytest`, `select: []`, `report_args: []`) — отказа нет, `run_command` → `["python3","-m","pytest"]` (AC-1 зелёный); `extra` в `_mutate` не тронут; AC-4 (команда, контроль зелёный, «убита») зелёный. |
| 2 | OK | Ветка компонента берётся только при прочитанном профиле, значит проверка `runner` по `profile_of` (mutation_run.py:416-419) всегда выполняется раньше неё; непрочитанный профиль даёт прежний отказ «не прочитан» из `_profile_command` (проверено исполнением, см. ниже). Мульти, отчёт, не pytest, непустые `select`/`tools`/`install`/`report_args` — AC-3 зелёный. |
| 3 | OK | `profile_refusal`, `run_command` публичны, `_profile_refusal` — синоним. |
| 4 | OK | Правка только в `mutation_run.py`; `suite_run` не меняется. |

## Замечания

Нет замечаний уровня blocker/major/minor к коду.

Наблюдение (не замечание): `tests/test_mutation_run_profile.py::test_read_component_profile_with_own_runner_refuses`
по свойству почти совпадает со случаем `runner_pytest_own` долгоживущего
`tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py::test_ac3_unsupported_entry_keeps_refusal`
(та же запись с `weakening_scope`/`mutation_claim_scope` и `runner: pytest-own` → отказ «не поддержан»;
отличие — равенство вместо вхождения). Здесь он работает как контроль к
первому тесту файла: показывает, что после нового условия прочитанный путь
по-прежнему отказывает текстом «не поддержан», а не «не прочитан». Вреда нет,
отдельной итерации не стоит; при следующей правке файла его можно убрать.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/mutation_run.py:393-394 | Ветка записи-компонента не учитывала исход `profile_of` «не прочитан»: проверка раннера пропускалась, отказ «не прочитан» терялся | — | Закрыто: `_reported_component` возвращает `None`, если профиль не `PROFILE_PRESENT`; `profile_refusal` и `run_command` уходят в `_profile_command` с прежним отказом. Исполнением: на записи без `weakening_scope` (без `runner` и с `runner: pytest-own`) отказ «профиль тестов проекта «proj» не прочитан …»; с мутацией (условие снято) — `''` в обоих случаях. Тест `tests/test_mutation_run_profile.py::test_unread_component_profile_refuses` её ловит (оба параметра: `assert refusal != ""`). |

## Вердикт
approved — R1-F1 закрыт, новых замечаний уровня major и выше нет.

## Проверено исполнением
- `timeout 300 python3 -m pytest tests/test_mutation_run_profile.py tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py -p no:cacheprovider -q` — 15 passed за 4.17 с (включая AC-4 на песочнице команды).
- Временная мутация к заявке нового теста, в памяти без правки файла (`python3 -`): подмена `mutation_run._reported_component` версией без условия `PROFILE_PRESENT` на записи `ENTRY` из теста. Без `runner` и с `runner: pytest-own`: на коде ветки `profile_refusal` → «профиль тестов проекта «proj» не прочитан … нет подполя 'weakening_scope'», с мутацией → `''`. Значит, утверждение `refusal != ""` теста `test_unread_component_profile_refuses` при мутации краснеет в обоих параметрах. (Прогнать pytest с мутацией в одном процессе не дал сторож: `pytest.main` внутри `python3 -` он принял за полный прогон набора.)
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` — расхождение только в `built_at_sha`, карта свежа (правка откатана `git checkout`).
- CI коммита ac7c570e зелёный (16 проверок), по данным пакета. `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py` в этом шаге не запускал: на итерации 1 он зависал в среде роли, а правка итерации 2 сужает только ветку компонента.

## Предложения системе
- review-checklist: правило «повтор долгоживущего теста — замечание» не задаёт уровень серьёзности, а гейт реестра блокирует `approved` при любой незакрытой записи, в том числе minor. Получается, что minor-замечание о безвредном дубле вынуждает либо открывать лишнюю итерацию, либо записывать его наблюдением. Стоит прописать в скиле, как поступать с minor при правиле «0 blocker/major → approved».
- Сторож «полный прогон запрещён» срабатывает на `pytest.main([<один файл>])` внутри `python3 -`, поэтому временную мутацию в памяти нельзя проверить прогоном тестового файла. Стоит различать явный список файлов.
