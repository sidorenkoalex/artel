---
task: 01M8ZD55CB9BZM4797HJSVXF0J
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_size_marks_sources.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac7_each_named_mutation_flips_a_pair, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py::test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal; в) пути-признаки (тесты): tests/, tests/fixtures.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_gate_paths.py, tests/test_01m6xhjh6ej8d0br5prngzay8c_size_rules.py, tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py, tests/test_other.py, tests/test_probe.py, tests/test_size_marks_sources.py, tests/test_targets.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py; г) budget_usd 70 ≥ 45; д) ТЗ ссылается на ADR: ADR-0032, ADR-0033."
spec_sha: cea98893d6f01d6acbfffe542a837c29dea24fe9
schema_version: 5
---

# SPEC-AUDIT: снять проверку метки размера

Четвёртый аудит. Проверена редакция SPEC с sha cea98893 (`git hash-object`
файла каталога документов совпал). Код — рабочий каталог на d5052404.
Опыты — скрипт под каталогом документов задачи, запуск `python3` с
пределом 120 с, без git и без записи в репозиторий; скрипт убран
командой `task-rm`.

## ТЗ и SPEC
- Требования 1–8 ТЗ перенесены в требования 1–8 SPEC без потерь. Критерии
  ТЗ сопоставлены так: AC-1 → AC-1, AC-2 → AC-2, AC-3 → AC-3, AC-4 → «Не
  входит» (это решение гейта №1.4), AC-5 → AC-4, AC-6 → AC-5. Таблица
  соответствия есть в разделе «Материалы» SPEC.
- Решения гейта SPEC в SPEC отражены:
  - №1.1 — строка мандата в «Материалах»;
  - №1.2 в редакции №2.1 — AC-2: `getsource(_rule_plank_errors)`, шесть
    сигнатур, `_sandbox_sources`;
  - №1.2 по локальному слою — AC-1, ось `local=True`;
  - №1.3 — распределение работ в требовании 6 и AC-6;
  - №1.4 — первый пункт «Не входит»;
  - №2.2 — проверку оставляет ревью, SPEC не меняется;
  - №2.3 — вводный абзац критериев, `tmp_root`;
  - №3.1 — строка про `.artel/targets.yaml` в «Не входит».
- В решении №1.3 проверкой назван «AC-5». SPEC вынес эту проверку в
  отдельный разовый AC-6 и это объяснил: критерий о тексте `tests/` по
  ADR-0033 пп.11, 13 должен быть разовым. Расхождения по смыслу нет.
- Требований сверх ТЗ и ответов Оператора в SPEC нет. Замечания 1–2
  прошлого аудита (о границе строки мандата и о нумерации AC в матрице
  ANSWER-1) Оператор принял как есть решением №3; повторно они не
  поднимаются.

## Факты против кода
Всё подтверждено. Ложных утверждений не найдено.
- `scripts/guard.py`:
  - параметры `size_marks`/`sandbox_sources` — `:4432–4433`;
  - ветка правил размера — `:4510–4512`;
  - `SIZE_ADR` — `:4518`, `_size_rules_apply` — `:4521`,
    `sandbox_sources_from_dir` — `:4534`, `PLANK_LABEL_RE` — `:4634`;
  - строка группы у дописанной функции обязательна — `:5470–5472`
    (`appended_function_errors`).
- `tests/fixtures.py:65` — фикстура `tmp_root` (`TmpRootTest`).
- `orchestrator/targets.py`:
  - `merge_local` вызывает `check(name, flat, source, local=True)` —
    `:556`;
  - сигнатура `check(name, entry, source=None, *, local=False)` — `:991`;
  - тексты «неизвестное подполе» — `:1199`, «компонент '…': неизвестное
    поле» — `:1329`, `:1338`.
- `orchestrator/advance_gates/tests_writing.py:643` —
  `_diff_entry_error`, правило «только добавление».
- AC-2, опыт на базе: текст `_rule_plank_errors` содержит `size_marks`.
  Параметр `sandbox_sources` есть у всех шести функций (у
  `_labelled_long_lived_errors`, `_long_lived_errors`,
  `_check_code_head_long_lived`, `_refuse_code_head_static`, `_groups`,
  `_long_lived`), параметра `size_marks` нет ни у одной.
  `amend._sandbox_sources` есть. Значит, каждое утверждение AC-2 на базе
  ложно.
- `tests/test_size_marks_sources.py`: у `test_sandbox_source_path` шесть
  вариантов `parametrize` (`:65–71`), как сказано в AC-6. Образец полей
  записи для AC-1 — `:87–110`.
- Удаляемые имена (`size_marks`, `sandbox_sources`, `size_findings`,
  `heavy_sandbox`, `SIZE_MARK`, `PLANK_LABEL_RE`, `SIZE_ADR`,
  `_size_rules_apply`, `_medium_findings`, `_small_findings`,
  `HEAVY_FIXTURES`) искал по `tests/`, `orchestrator/`, `scripts/`. Они
  встречаются только в семи модулях зоны и пяти файлах тестов зоны; вне
  зон пользователей нет. Тексты «размер —» и «метки размера» в тестах вне
  зон не утверждаются: в остальных файлах стоит только метка
  `pytest.mark.size`.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да; опыт на базе: на месте `test_profile` и на месте компонента `default`, при `local=False` и при `local=True`, запись с `size_marks: required` принимается, значит красный провалом `DID NOT RAISE`; без ключа запись проходит | подполе оставлено в схеме; ключ остался в `COMPONENT_FIELDS`; особый случай пропуска; локальный слой принимает ключ |
| AC-2 | да (разовый, `hasattr`/`signature`/`getsource`; утверждения на базе ложны — опыт) | любая часть проверки оставлена; путь `amend-tests`/`preflight` сохранил передачу |
| AC-3 | да (разовый, зелёный с рождения); опыт: образец с меткой `size("bogus")` и без неё даёт `[] == []` | правила размера в guard остались безусловно включёнными |
| AC-4 | да (зелёный с рождения); опыт: находка `pt.main` строка 4 с подсказкой ADR-0033 п.11 | `_mark_name` без разворота псевдонима |
| AC-5 | да (зелёный с рождения); опыт: находка у каждого из пяти имён | выпадение любого имени из `SUBPROCESS_CALLS` |
| AC-6 | да (разовый; на базе красен первым утверждением — файл есть) | перенос изменил утверждения или варианты |

- Красная фаза безопасна. Ни один тест не запускает git, хуки или
  процессы. AC-1 работает на `tmp_root`, AC-4 и AC-5 — на исходниках-
  литералах, AC-2 и AC-3 — на загруженных модулях.
- У AC-1, AC-3, AC-4 и AC-5 строка «Поверхность решения» есть. У AC-2 и
  AC-6 вместо неё стоит фраза, почему её нет.
- «Зелёный с рождения»: в перечне AC-3, AC-4 и AC-5. Все три на базе
  зелёные (проверено опытом). Остальные критерии на базе красные.
- Перенесённая `test_sandbox_source_path` метки `test_ac<n>_` не несёт.
  `record_criterion` (`orchestrator/advance_gates/acceptance.py:597`)
  даёт для неё `None`, поэтому как критерий она не судится, и то, что она
  зелёная на базе, гейту выхода не мешает. Строка группы и «Ловит
  мутацию» в ней есть.

## Зоны
- Зоны покрывают всё, что меняют требования: семь модулей и семь файлов
  тестов. `tests/test_targets.py` ещё не существует, он новый.
- Защищённые пути не затронуты: `pyproject.toml`, `targets.yaml`,
  `docs/adr/`, `skills/`, `templates/` лежат в «Не входит».
  `.artel/targets.yaml` — только чтение (решение №3.1).
- Песочница ролей не расширяется.

## Матрица неослабления
- Матрица ANSWER-1 построчно покрывает все 24 функции четырёх файлов и
  три функции `shared_state_rules`. Строк «остаётся, не покрыто» без
  замены нет. Попутно державшиеся свойства переходят:
  - псевдоним pytest и `SUBPROCESS_CALLS` → AC-4 и AC-5;
  - отбор путей → перенос функции;
  - отказ переноса → та же функция плюс
    `tests/test_long_lived_manifest.py:126` и
    `tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py:1094`.
- Строка о `lint_base` подтверждена прошлым аудитом по ссылкам
  `amend.py:292`, `:360`, `project_profile.py:713–714`,
  `guard.py:4486–4490`.
- Существующие тесты вне перечня мандата удаляемых имён не зовут (поиск
  выше). Прочие вызовы `long_lived_errors_from_files` идут без параметров
  размера (Факт 8 ТЗ) и не сломаются.
- Раздела «Меняемое поведение» в SPEC нет, и он не нужен: утверждения
  остающихся тестов не меняются.

## Пути обхода гейтов
- Требование 6 разделено так: перенос функции и AC-4/AC-5 делает шаг
  `tests_writing`, удаление и правку существующих тестов — шаг `in_dev`.
  Это совместимо с правилом «только добавление» (`tests_writing.py:643`).
  Совпадение переноса с исходником сверяет AC-6 по `ast.dump`, подмена
  утверждений при переносе исключена.
- Фиксированный вход `test_ac7_…` гейт не видит, А5 не видит вызов
  помощника. Это передано ревью решением №2.2 и известно Оператору.
- Других путей обхода не найдено.

## Вердикт
pass — отклонений нет. Все факты SPEC сверены с кодом и опытом на
d5052404. Решения гейта №1–№3 отражены. Замечания прошлого аудита
Оператор снял решением №3.
