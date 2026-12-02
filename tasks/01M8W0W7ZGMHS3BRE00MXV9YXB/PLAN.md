---
task: 01M8W0W7ZGMHS3BRE00MXV9YXB
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: миссии ролей без противоречий скилам

## Подход
Правка трёх мест текста в `orchestrator/role_prompt.py`, без новой логики:

- `_long_lived_author_note` переименована в публичную
  `long_lived_author_note(task_ref, long_lived, artel)` (требование 5).
  При `artel=True` — новый пункт 2а: прежний путь (новый файл с префиксом
  задачи) плюс «Второй законный путь — дописывать тестовые функции в
  существующий файл тестов модуля, названный точным путём в зонах SPEC, по
  правилам дописывания skills/test-authoring.md»; перечень отката —
  правка/переименование/удаление существующих функций, помощников, кода
  уровня модуля, прочих файлов `<каталог>/`, любая правка вне
  `tasks/<id>/` — «пульт откатит»; чекпоинт коммитит новые файлы и
  дописанные функции (как и делает `checkpoint._test_author_own_paths`).
  При `artel=False` — прежний текст байт в байт (требование 2).
  `mission_brief_package` передаёт уже вычисленный `artel` задачи.
- Пункт 2 непомеченной ветки: «напиши тест в стиле pytest в
  tasks/<id>/acceptance_tests/test_*.py, функция test_ac<n>_... —»
  (требование 3).
- Миссия аналитика: «budget_usd по классу задачи, в пределах потолка
  ролей, в обе стороны от умолчания (выше потолка — только Оператор
  командой `budget`)» (требование 4).

Эталоны трёх существующих файлов тестов поправлены ровно в пределах
мандата ANSWER-2 (пять элементов), утверждения целиком не ослаблены.

## Шаги
1. Код `orchestrator/role_prompt.py` (три места) + регенерация
   `docs/codebase-map.md`.
2. Эталоны: `tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py`
   (`MissionSandbox.point_2a` получил параметр `artel=False` по умолчанию —
   вызов в `Ac2LabelledMissionTest` для внешнего проекта не менялся;
   `old_mission` передаёт `artel` и несёт новый пункт 2; докстринг
   `Ac1OldMissionTest::test_ac1_…`),
   `tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py::Ac1ArtelMissionsUnchangedTest::test_ac1_artel_missions_keep_long_lived_paragraphs`
   (фрагменты абзаца 2а артели),
   `tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py::Ac13OldMissionTextsTest::test_ac13_missions_unchanged_for_artel_sled_and_pair`
   (эталон 2а для `kind == ARTEL`; sled и pair — прежние).
3. Проверка: долгоживущий файл задачи, три файла эталонов,
   `tests/test_spec_budget.py` — 67 passed; планка `plank-run` — 6 passed;
   ещё 16 файлов тестов миссий/брифов (`grep mission_brief_package`) —
   165 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2 |
| 2 | 1 (ветка `artel=False` не тронута), 2 |
| 3 | 1, 2 |
| 4 | 1 |
| 5 | 1 |
| 6 | 3 (AC-5 планки, прочие тесты миссий зелены) |

## Влияние на систему
Меняется только текст промптов test_author (артель: пункт 2а; все без
метки: пункт 2) и analyst. Гейты, чекпоинт, бюджет не тронуты — текст
приведён к их фактическому поведению. Ослабления тестов нет: сравнения
целиком (`startswith`/`assertIn`) сохранены, меняются лишь эталонные
строки по мандату ANSWER-2; новых тестов в общих файлах не добавлено
(AC-1…AC-4 держит долгоживущий файл test_author). Откат — revert
merge-коммита.

## Риски
- Новый текст 2а длиннее; формулировка выбрана разработчиком (ANSWER-1
  п. 2), обязательные фрагменты присутствуют.

## Предложения системе
- Окружение шага роли: `ls`/`cat` недоступны в shell (`command not
  found`), `awk` требует подтверждения — мелкая разведка идёт через Read/grep.
