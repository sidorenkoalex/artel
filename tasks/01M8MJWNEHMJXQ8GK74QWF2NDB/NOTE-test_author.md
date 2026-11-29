# Записка test_author — 01M8MJWNEHMJXQ8GK74QWF2NDB

## Выяснено
- Раскладка планки:
  - tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill_rules.py — малый: AC-7, AC-11, AC-13 (поверхности SPEC).
  - tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py — средний: AC-1,2,4,5,6,8,9,10,12,15,16,17.
  - tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill_group.py — большой: AC-3 (дочерний python со сном 25 с,
    поток-жнец `proc.wait`, иначе зомби держит `ps -g` весь грейс 3 с).
  - acceptance_tests/test_ac14_tests_form.py — разовый: AC-14 (AST-сверка базы и HEAD файлов мандата).
- Долгоживущим файлам guard запрещает импорт `orchestrator.gitcmd`/`artifact_branch`, литерал `tasks/` и
  subprocess с "git": ссылка сеется `sb.git("commit-tree"/"update-ref")`, шпион — `mock.patch.object(subprocess, "run")`.
- `doctor --fix` публично — `doctor.cmd_doctor(fix=True)` с подменой `doctor.all_checks`.
- Имя признака `set_state` SPEC не называет: тест берёт `docs_unsynced`, иначе единственный keyword-only
  параметр со значением по умолчанию `False`.
- Текст отказа `set_state` с признаком тест ищет как подстроку `str(исключение)`; тип исключения любой.
- AC-2 (а): деталь журнала обязана содержать имя несуществующего пути `origin` (оно есть в тексте отказа git).
- Стаб корректной реализации (store/cleanup/doctor) — все 59 тестов зелёные; мутации «force-досылка» и
  «kill без признака» краснят AC-16 и AC-1/2/4/6/10/17. Стаб откатан `git checkout --`.
- До кода: малый и большой файлы красные целиком; средний — 23 красных, 5 зелёных (AC-5 ×2, AC-8 «без признака» ×3).
  AC-14 зелёный с рождения. preflight: все проверки пройдены.

## Не сработало
- `sleep` нет в PATH среды прогона — заменён на `sys.executable -c "time.sleep(25)"`.

## Где остановился
- Шаг завершён: планка и долгоживущие файлы написаны, plank-run 5 passed, preflight пройден.
- Карта кода не регенерировалась: правку docs/ пульт откатит у test_author; разработчику — `python3 scripts/codebase_map.py`.

## Чего не хватило
- Какой публичный путь у `doctor --fix` для долгоживущего теста (нашёл по образцу tests/test_01m41ab597b330p2rcxcmvrzpe_docs_ref_refixation.py:584).
