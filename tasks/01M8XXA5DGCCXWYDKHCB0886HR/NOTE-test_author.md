# Записка test_author

## Выяснено
- Все три AC — долгоживущий файл `tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py` (pytest-стиль, фикстура `real_git`, подмены публичных имён через monkeypatch). acceptance_tests/ пуст — `plank-run` отвечает «планки нет», это ожидаемо.
- Стенд: подменённый `tempfile.mkdtemp` (только префикс `artel-appendix-suite-`) возвращает САМ каталог-ссылку `tmp_path/link-…` на настоящий `tmp_path/real-…`. Если ссылкой сделать только родителя держателя, `shutil.rmtree` проходит насквозь и AC-3 зелён на базе — так было в первой версии.
- На базе: 5 красных `assert` (AC-1 ×2, AC-2, AC-3 ×2). Со стабом `Path(tempfile.mkdtemp(...)).resolve()` в `appendix_tree.py:272` — зелёные все 5 + `tests/test_appendix_tree.py`; стаб откачен.
- preflight: все проверки пройдены.

## Не сработало
- Bash с несколькими командами через `;`/`&&` с `cat`/`ls`/`sed` требует подтверждения; `ls` нет в PATH (`/bin/ls`).

## Где остановился
- Готово.

## Чего не хватило
- Карта `docs/codebase-map.md` не регенерирована: правка вне `tests/` у test_author откатывается.
