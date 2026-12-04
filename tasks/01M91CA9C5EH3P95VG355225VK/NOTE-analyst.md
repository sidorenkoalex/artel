# Записка аналитика

## Выяснено
- Итерация 4 (возврат с гейта SPEC, решения 1–5 по вердикту аудита concerns) — все пять закрыты правкой SPEC, прочее не трогал:
  1. AC-2: в вызывающем файле `import shutil as sp`, `from subprocess import run`, свой `_boot()` без запуска; в `tests/test_other.py` — `import subprocess as sp`, свой `run()`, `stand` → `_boot` → `sp.run`, `calm` → `run()`. Верно: `test_g` сценарий, `test_h` нет; по контексту вызывающего — наоборот. AC-3: классы `I(Rig)`, `J(Plain)`; `test_rig.py` — `RealGitSandbox as Base`, `test_plain.py` — свой `Box`; в вызывающем `class Base` и `RealGitSandbox as Box`. Верно: `I` сценарий, `J` нет.
  2. AC-2 пятый исходник: `pt.fixture`, `fx`, `mk.usefixtures`, `pt.mark.usefixtures` → `test_w`…`test_z` сценарии.
  3. AC-5: литерал из двух + `make()` → `None`.
  4. AC-6: тире «–»/«-» у обоих пределов; предел вариантов без обоснования, с пустым обоснованием, дважды — ошибки.
  5. AC-8: в голове изменён помощник `make` и добавлена фикстура `rig(real_git)` — судимых остаётся 4.
- `test_lint._changed_functions` (test_lint.py:243) отдаёт все функции верхнего уровня и методы, не только `test_*`.
- guard: ок.

## Не сработало
- Bash с несколькими командами через `;`/`&&` требует подтверждения — по одной команде.

## Где остановился
- SPEC.md поправлен, status: ready, guard ок.

## Чего не хватило
- Ничего существенного.
