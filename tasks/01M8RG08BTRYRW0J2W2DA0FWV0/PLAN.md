---
task: 01M8RG08BTRYRW0J2W2DA0FWV0
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке «422»

## Подход
Признак в `orchestrator/ci.py` становится публичной функцией
`commit_not_found_in_origin(why)`, сверяющей `why` с регулярным выражением
`\bHTTP 422\b` (граница слова до `HTTP` и после `422`): совпадает с
`HTTP 422:` и `(HTTP 422)`, не совпадает с `HTTP 4220`, `HTTP 1422`,
`XHTTP 422`, `_HTTP 422`, `1HTTP 422` и с «422» внутри идентификатора/sha.
Прежнее закрытое имя `_commit_not_found_in_origin` — ссылка на ту же
функцию (требование 3). Оба места вызова (`verifying_status`,
`main_line_status`) зовут публичное имя; их ветви и тексты исходов не
тронуты.

## Шаги
1. `orchestrator/ci.py`: `_HTTP_422_RE`, `commit_not_found_in_origin`,
   алиас `_commit_not_found_in_origin`, вызовы на публичное имя;
   регенерация `docs/codebase-map.md` (`python3 scripts/codebase_map.py`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |

Проверка: `tests/test_01m8rg08btryrw0j2w2da0fwv0_http422.py` — 23 passed;
`tests/test_ci_status.py` — 77 passed (с `CommitNotFoundInOriginTest`);
`plank-run` — 14 passed, код выхода 0. Новых тестов не добавлял: AC-1/AC-2
целиком покрыты долгоживущим файлом задачи и планкой.

## Влияние на систему
Сужается только множество текстов, признаваемых HTTP 422: тексты отказов
`gh` о лимите/таймауте, случайно содержащие «422», теперь идут по общей
ветви «статус неизвестен», как и без «422». Настоящие формы отказа 422
(`tests/test_ci_status.py:472`, `test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py:164`,
`test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py:56`) несут `HTTP 422` словом
и признаются по-прежнему. Гейты, тесты, лимиты не ослабляются, существующие
тесты не правились. Откат — revert merge-коммита.

## Риски
Если `gh` когда-нибудь выдаст 422 без слова `HTTP` (например «status 422»),
признак станет ложным и задача пойдёт по ветви «статус неизвестен» —
мягкий исход, не ложное «голова не в origin».

## Предложения системе
- `status_kind`/`verifying_is_red` в `orchestrator/ci.py` тоже разбирают
  сырой текст подстроками — тот же класс ложных срабатываний (вне задачи,
  отмечено в SPEC «Не входит»).
