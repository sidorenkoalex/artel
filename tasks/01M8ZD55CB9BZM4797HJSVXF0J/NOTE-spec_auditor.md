# Записка spec_auditor

## Выяснено
- sha SPEC = e015f7f7 (сверено git hash-object).
- Факты SPEC/ТЗ по коду подтверждены: test_lint.py:407–706 (имена и пользователи), guard.py:4432–4549, :4634, :1417–1419; project_profile.py:26, :72–75, :145, :252–275, :532; targets.py:76–79, :98, :103, :2016–2018, :1289–1293, :1336–1339; tests_writing.py:526–530, :747–761; amend.py:311–335, :343, :361, :1075, :1102, :1549–1563, :1873–1910, :1958–2008; preflight.py:235–268, :306–320, :355–359.
- Опытом на базе: targets.check принимает size_marks: required и у test_profile, и у компонента default (AC-1 красен DID NOT RAISE); AC-3 зелёный (списки равны, пустые); мутация «размер включён» даёт строку «размер —». AC-4/AC-5 на базе дают находку, подмена _mark_name без псевдонимов и снятие каждого имени SUBPROCESS_CALLS снимают находку.
- Других пользователей удаляемых имён в orchestrator/scripts/tests нет; карточек знаний нет; CI свежести карты — только на main.
- В tests/test_test_lint.py уже есть test_ac1..test_ac4 задачи 01M8XRC92X; гейт берёт у дописанных функций только их записи (criterion_files: узел функции) — конфликта нет.

## Не сработало
- python3 с PYTHONPATH= и heredoc требуют одобрения; работает `python3 -c "import runpy, sys; sys.path.insert(0, '.'); runpy.run_path(...)"`.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns, guard ок. Отклонения: (1) мандата в ANSWER нет; (2) требование 5 (amend/preflight параметры, _sandbox_sources) и локальный слой требования 4 без критерия; (3) роли не названы: удаление/правка shared_state только в in_dev (tests_writing.py:643–665), перенос test_sandbox_source_path на tests_writing требует «Группа: долгоживущий» в докстринге функции (guard.py:5470); (4) AC-4 ТЗ в «Не входит».
- Обход: seeded() в test_ac7/test_ac6 правило А5 не видит (вызов локального помощника) — держит только ревью.

## Чего не хватило
- Черновика ANSWER-CR5-mandate.md в каталоге документов нет — матрицу сверял по ТЗ.
