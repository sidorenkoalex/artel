# Записка test_author

## Выяснено
- AC-1, AC-2 — методы, дописанные в существующий класс `ExpectedEscalationMarkerTest` в `tests/test_canary.py` (файл классового стиля: функция верхнего уровня дала бы «смешение стилей»). `tests_writing` импортируется внутри метода — импорт уровня модуля менял бы код вне функций.
- AC-3 — разовый файл `acceptance_tests/test_ac3_pass_spec_gate_detail.py`, фикстура `real_git`, SPEC коммитится в артефактную ветку (как `SpecGateArtifactSourceTest`); случай без AC-разметки — через `skip_tests`.
- Стаб (функция `spec_gate_detail` с импортом внутри + вызов в `_pass_spec_gate`) — все 4 теста зелёные; стаб снят (`git checkout -- orchestrator/canary.py`). На базе все 4 красные утверждением «функции ещё нет».
- preflight — все проверки «пройдена»; `guard.appended_test_functions`/`appended_function_errors` по дописанным методам — без ошибок.

## Не сработало
- `cat`/`ls` нет в PATH оболочки шага; `/bin/ls` и `/usr/bin/find` по каталогу документов просят подтверждения — пользовался Read.

## Где остановился
- Планка и долгоживущие методы готовы. Карту кода (`scripts/codebase_map.py`) не регенерировал — правка вне tests/ у test_author откатывается.

## Чего не хватило
- Правило «в файле классового стиля — метод существующего класса» против «стиль pytest» в SPEC: нашёл в skills/test-authoring.md и `guard.STYLE_MIXED`.
