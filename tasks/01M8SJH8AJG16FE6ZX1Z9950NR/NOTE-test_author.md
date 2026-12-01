# Записка test_author

## Выяснено
- SPEC велит все тесты — в долгоживущий файл tests/; планка
  acceptance_tests/ пуста (plank-run отвечает «планки нет» — ожидаемо).
- Два файла (непрослеженные в рабочей копии, коммитит пульт):
  - tests/test_01m8sjh8ajg16fe6zx1z9950nr_watch_retry.py — size small,
    AC-1…AC-4: ci.gh и ci.time подменены, trigger_rerun(branch, run_id);
    подделка gh отвечает своим NamedTuple Answer (subprocess в малом
    файле guard запрещает).
  - tests/test_01m8sjh8ajg16fe6zx1z9950nr_ci_rerun_cmd.py — size medium,
    AC-5: фикстура real_git + add_synced_origin(): вершину main
    fsm._origin_main_sha читает настоящим git (закрытое имя подменять в
    долгоживущем файле нельзя, импорт gitcmd — тоже, признак «git-модуль»).
- AC-1: строка 502 взята с хостом 127.0.0.1 вместо api.github.com —
  инвариант 35 (в tests/ сетевые адреса только локальные).
- Стаб реализации (цикл в trigger_rerun + gh_failure_is_transient +
  CI_RERUN_WATCH_RETRY_PAUSE_SEC): все 25+1 зелёные, test_ci_status и
  test_ci_rerun_command тоже; мутация «повторный watch с полным
  потолком» красит AC-2 и AC-4. Стаб откачен (git checkout).
- В красной фазе: AC-1 — AttributeError; AC-2/AC-4/AC-5 — один watch;
  AC-3 зелёный (держит прежнее поведение).
- preflight: все проверки пройдены.

## Где остановился
Готово к сдаче. Карту codebase-map не регенерировал: правка вне
tests/ с префиксом откатывается пультом — регенерирует разработчик.

## Чего не хватило
Сразу не знал запретов guard для долгоживущих файлов (gitcmd-импорт,
subprocess в small, URL не на localhost) — выяснил через preflight.
