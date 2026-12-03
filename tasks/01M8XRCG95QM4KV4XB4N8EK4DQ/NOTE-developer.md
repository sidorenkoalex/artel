# Записка developer — 01M8XRCG95QM4KV4XB4N8EK4DQ

## Выяснено
- Реализация: tests/test_git_fixation.py — `_init_pult_stand(root, git)` (рецепт, один на оба пути),
  `_PULT_STAND_TEMPLATES`, `_pult_stand_template()` (шаблон в `_template_dir("pult-stand-")`, после
  коммита игнорируемое (`.artel/` с заглушкой venv) удаляется по `git ls-files --others --ignored --directory`);
  setUp копирует `.git` (без *.lock) и остальное, заводит venv, `git update-index -q --refresh`.
- _TransitionSandbox: BASE_FILES/BASE_MESSAGE/INITIAL_STATE/before_base; наследники — атрибуты + хук с
  литералом 20261203, setUp = super().setUp() (у AmendFunctions ещё functions/own_text).
- plank-run: 15 passed.
- Неиспользуемые теперь импорты в четырёх файлах наследников оставлены (минимум правки кода модуля).

## Не сработало
- `ls`/`cd && sed` в Bash отклоняются — читать через Read, grep с абсолютным путём.

## Где остановился
- Готово: тесты зоны + module_exit — 192 passed (~15 мин последовательно; xdist `-n` в шаге падает
  «node down»), PLAN.md ready, guard ок, карта регенерирована.

## Чего не хватило
- —
