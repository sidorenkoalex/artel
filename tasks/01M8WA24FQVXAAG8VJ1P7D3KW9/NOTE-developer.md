# Записка developer

## Выяснено
- Реализовано: `codebase_map.build_text`/`content_without_sha`; в `brief` — `_MAP_BUILD_CACHE`, `reset_map_build_cache`, `_built_map_text`, `_root_head_sha`; `_regenerate_map` и `import subprocess` удалены.
- Мандатные функции tests/test_brief.py::FreshMapTextTest переписаны (импорт `codebase_map` внутри функций — код уровня модуля не трогал); `test_failed_restore_after_regeneration_raises_an_alert` удалён по ANSWER-1.
- plank-run: 11 passed. Связанные файлы tests/: 88 passed. Мутации ловятся.
- AC-5 (`…brief_map_interpreter.py`) в шаге роли красен из-за обёртки git → python3; без подложного python3 зелёный.

## Не сработало
- sed -i и `${...}` в Bash отклоняются — правки через python3-сценарии.

## Где остановился
- Шаг закончен: PLAN status ready, карта регенерирована.

## Чего не хватило
- Ничего существенного.
