# Записка test_author

## Выяснено
- AC-1, AC-2, AC-3, AC-7 — долгоживущий tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py (закоммичен пультом в f6405e97a).
- По ANSWER-1 (шаг 2): AC-4 (отбор записей диффа, состав detail/hint), AC-5, AC-6 — новый долгоживущий tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py (9 тестов, small). Гейт — `test_form.form_gate(conn, task_id, t)`; подмены строкой `mock.patch("orchestrator.gitcmd.*")` и `mock.patch("orchestrator.repo_context.is_artel")`; БД — фикстура tmp_root + store.create_schema. База читается `show(<ревизия из diff_base>, старый путь)`.
- AC-4 «через _run_gates» — планка acceptance_tests/test_ac4_run_gates.py; AC-8 — acceptance_tests/test_ac8_transition.py (real_git, 4 сценария на одной песочнице, подмена `fsm_advance._outcome_integrity_gate_refuses`). Обе — «разовый».
- Пометок escalate/manual/skip в markers.py больше нет.
- Стаб (test_form.py + 2 записи REFUSAL_CLASSES + вызов в fsm_advance за `_test_integrity_gate_refuses`): 22/22 долгоживущих на 6 зёрнах и 2/2 планки зелёные. Мутации «гейт не подключён» и «проверка всего файла» краснят AC-8. Стаб убран (git checkout двух файлов, task-rm модуля).
- Без кода: долгоживущий — 9 ImportError; планка — ImportError (AC-4) и сценарий 1 доходит до подмены гейта по исходам (AC-8).
- preflight: всё пройдено.

## Не сработало
- cat/ls/find и циклы в Bash отклоняются — Read/grep/python -c.
- Первый импорт `orchestrator.checkpoint` до `fsm` падает циклом импорта пакета — в AC-8 `fsm` импортируется первым.
- Метод помощника `Inputs.test_path` guard принял за тестовый (смешение стилей) — переименован в `sample_path`.

## Где остановился
- Шаг закончен: все AC покрыты, preflight пройден.

## Чего не хватило
- Образца перехода in_dev целиком в стиле pytest на real_git (образец — unittest-класс InDevGatesSandbox).
