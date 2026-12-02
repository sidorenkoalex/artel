---
task: 01M8W0W7ZGMHS3BRE00MXV9YXB
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: миссии ролей без противоречий скилам

## Фаза A: план
- Таблица покрытия PLAN закрывает требования 1–6; шаги (код, эталоны, проверка) — единицы размера MR.
- Подход (правка текста + публичная функция с признаком артели) согласован с архитектурой: признак `artel` уже вычислен в `mission_brief_package` (`orchestrator/role_prompt.py:50`) и передаётся в `long_lived_author_note` (`:105`).
- «Влияние на систему» совпадает с diff: `orchestrator/role_prompt.py`, три файла эталонов из мандата ANSWER-2, карта кода. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `role_prompt.py:291-304`: ветка `artel` несёт все пять обязательных фрагментов, запрета «Существующие файлы tests/ не трогай» нет; перечень отката полный (функции, помощники, код уровня модуля, прочие файлы `<каталог>/`, правка вне `tasks/<id>/`). Текст согласован с `checkpoint._test_author_own_paths` (`checkpoint.py:405-423`: файл модуля из зон — только у артели, прочая правка откатывается). |
| 2 | OK | Ветка `artel=False` не тронута; AC-2 сверяет байт в байт с эталоном базы. |
| 3 | OK | `role_prompt.py:89-91`: «тест в стиле pytest … функция test_ac<n>_...», «unittest»/«метод test_ac» ушли. |
| 4 | OK | `role_prompt.py:69-71`: «потолка ролей», «в обе стороны», «командой `budget`»; «только вниз» в `orchestrator/` больше нет (grep). |
| 5 | OK | Публичная `long_lived_author_note(task_ref, long_lived, artel)`; закрытое имя в коде не осталось (grep по orchestrator/tests/scripts — только упоминания в докстрингах теста задачи как эталона базы). |
| 6 | OK | Прочие миссии не тронуты: AC-5 планки зелёный, diff `role_prompt.py` — ровно три места. |

## Сверка правки тестов с мандатом ANSWER-2
- `tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py`: изменены только `MissionSandbox.point_2a` (параметр `artel=False`, ветка артели), `old_mission` (передача `artel`, строка пункта 2) и докстринг `Ac1OldMissionTest::test_ac1_…` — все три в мандате; сравнение `startswith` целиком сохранено; вызов в `Ac2LabelledMissionTest` (внешний проект) остаётся с прежним эталоном.
- `tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py`: только фрагменты абзаца 2а артели в `Ac1ArtelMissionsUnchangedTest::test_ac1_…`, проверка вхождения та же, фрагментов не меньше.
- `tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py`: в `Ac13OldMissionTextsTest::test_ac13_…` эталон 2а переопределён только для `kind == ARTEL`; sled и пара — прежние тексты. Утверждений вне пяти названных элементов diff не трогает.
- Долгоживущий файл задачи: AC-1…AC-4 в стиле pytest, заявки «Ловит мутацию» наблюдаемы (AC-1 различает artel=True/False в тексте задания через `other not in text`; AC-2 — равенство байт в байт и пустая строка при `None`; AC-3/AC-4 — оба вида проекта). Группа «долгоживущий» соответствует свойствам кода. AC-5 — в планке с «Зелёный с рождения:» по ANSWER-1 п.1.

## Замечания
Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8w0w7zgmhs3bre00mxv9yxb_role_missions.py tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py tests/test_spec_budget.py` — 67 passed, 85 subtests passed.
- `artel.py plank-run 01M8W0W7ZGMHS3BRE00MXV9YXB` — 6 passed, код выхода pytest 0.
- `grep -rn "_long_lived_author_note\|только вниз" orchestrator tests scripts` — в коде нет; остались только докстринги (тест задачи — описание эталона базы, `tests/test_spec_budget.py:128` — вне требования по SPEC).
- `git diff a6cacf4a3 -- docs/codebase-map.md` — карта несёт `long_lived_author_note` (регенерирована).
- Прочитан `orchestrator/checkpoint.py:381-440` — сверка обещания миссии с фактическим правилом чекпоинта (дописывание в файл модуля из зон только у артели).

## Предложения системе
