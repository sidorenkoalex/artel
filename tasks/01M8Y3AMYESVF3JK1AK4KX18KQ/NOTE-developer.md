# Записка developer

## Выяснено
- Код готов и закоммичен пультом (75c6c943d): `orchestrator/acceptance.py::_ci_job_run`
  передаёт `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, base)`,
  `base = entry.get("base") or config.MAIN_BRANCH`. Карта регенерирована. 82 passed.
- Выход in_dev отказан гейтом формы: `random.randrange(1 << 32)` без литерала зерна
  в фикстурах `stand` обоих долгоживущих файлов задачи (appendix_tree:69,71;
  equal_trees:67,69). Файлы зафиксированы — правка только amend-tests.
- Прецедент: 01M8XXA5DGCCXWYDKHCB0886HR, коммит 44e682022 (зерно литералом 20261203).

## Не сработало
- guard.py на каталог задачи целиком — «Is a directory»; гонять по файлу.

## Где остановился
- ANSWER-1: Оператор сделал amend-tests (5153d099d, зерно 20261203). Повторный
  прогон 4 файлов — 82 passed; карта регенерирована (только built_at_sha).
  PLAN.md status: ready, раздел «Эскалация» заменён отметкой об ответе; guard ок.

## Чего не хватило
- Проверки зерна на выходе tests_writing/preflight — дефект ловится только у разработчика.
