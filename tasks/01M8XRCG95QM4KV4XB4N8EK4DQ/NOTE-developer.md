# Записка developer — 01M8XRCG95QM4KV4XB4N8EK4DQ

## Выяснено
- Реализация: tests/test_git_fixation.py — `_init_pult_stand(root, git)` (рецепт, один на оба пути),
  `_PULT_STAND_TEMPLATES`, `_pult_stand_template()` (шаблон в `_template_dir("pult-stand-")`);
  setUp копирует `.git` (без *.lock) и остальное, заводит venv, `git update-index -q --refresh`.
- _TransitionSandbox: BASE_FILES/BASE_MESSAGE/INITIAL_STATE/before_base; наследники — атрибуты + хук с
  литералом 20261203, setUp = super().setUp().
- Шаг 2 (после ANSWER-1): мандат покрывает три находки «параметризация изменена» (новая строка
  `<Класс>.BASE_FILES = {SHARED: SHARED_SOURCE}`); правки кода не нужно. PLAN.md дополнен
  абзацем об ANSWER-1 в «Влиянии на систему», status: ready.
- После подтяжки main карта регенерирована (сменился только built_at_sha).
- plank-run на 617f0122f: 15 passed; guard по PLAN.md: ок.

## Не сработало
- `ls`/`cd && sed` в Bash отклоняются — читать через Read, grep с абсолютным путём.

## Где остановился
- Готово к сдаче: PLAN.md ready.

## Чего не хватило
- —
