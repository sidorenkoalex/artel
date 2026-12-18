## Выяснено
show: tests_writing, нужная ветка. log подтверждает первый запуск test_author; отказ трассируемости был до него, не возврат закреплённой планки. Код базы: 87abadeded50ef35bca0335d097ff5ff1054f589.
AC-1–AC-4 написаны новым разрешённым файлом tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py; AC-5 — разовый acceptance_tests/test_regression.py. Прямое задание требует покрыть каждый AC; долгоживущего дубля AC-5 нет.
На базе: 156 failed, все по assert отсутствия error_diagnostic либо пустого log_text. Временный стаб в памяти: 156 passed (0.19 с), production не менялся. AC-5 через plank-run: 1 passed. Итоговый preflight: трассируемость, краснота, id, группы пройдены; отказ только на URL ниже.

## Не сработало
preflight запрещает обязательный маркер AC-2 https://example.invalid/private в tests/ (строки 136,157), хотя это инертная строка без сетевого обращения. AC-3 также требует маркеры AC-2. Обход запрета не выполнялся.
Первый запуск стаба через pytest.main с аргументами только внутри Python был отвергнут сторожем полного набора (rc=2). Передача того же единственного файла и флагов явно в argv команды python3 - устранила отказ; полный набор не запускался.

## Где остановился
Эскалация AC-2/AC-3 в acceptance_tests/markers.py. Написанное сохранено. SPEC, production, существующие тесты, карта и защищённые пути не менялись; стаб исчез с процессом, отсутствие функции подтверждено новым импортом.
Разовые свидетельства разработчика AC-3 (копирование канарейкой), AC-4 (run_agent_once rc=0/1) и документы регрессии AC-5 остаются предметом ревью по тексту AC.

## Чего не хватило
Нужна согласованная с инвариантом 35 форма обязательного URL-маркера для долгоживущего теста.

## Предложения системе
Guard принимает инертный URL из обязательного примера SPEC за запрещённый сетевой адрес; согласовать рубеж и SPEC. Сторож прогонов смотрит argv процесса: для валидации через pytest.main путь файла нужно передавать и в argv.

## Эскалация
Вопрос: как сохранить обязательный URL AC-2 в долгоживущих AC-2/AC-3 при отказе guard? Варианты: отдельное решение Оператора о допустимой обработке инертных URL в guard; либо возврат SPEC для согласования маркера и формы проверки. По умолчанию — остановка до ANSWER, без обхода guard. Блокирует: предпроверку и закрепление планки.

Свидетельства:
- SPEC sha256: b1c5dbdb14ffe791a06d0c907a62f9d3d9e46446ab5c4a40652c6e44774f7ef6
- diagnostics.py sha256: e108e05370d53fa749185ac9c0e59d75335b06278b133960965b36a69969a2b5
- test_regression.py sha256: f342e6f9cca711e34369b76c37ac87736091085b7e11335f59b4c856dc93fd73
- Красная фаза: python3 -m pytest tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py -p no:cacheprovider -p timeout -o timeout=120 --tb=short -q (rc=1).
- Зелёный стаб: python3 - tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short; pytest.main(sys.argv[1:]), временные patch.object публичных error_diagnostic и CodexProvider.parse_output_line, закрытая таблица AC-1, проверка типов/адресов AC-2; rc=0.
- python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA4X0WVCN7YK93JSPE3PE51B test_regression.py — rc=0.
- python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py preflight 01MA4X0WVCN7YK93JSPE3PE51B — rc=1, две строки с URL.
