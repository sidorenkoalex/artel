---
task: 01M8NKD6GPKEXYKSN6N7GSSGPY
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py, tests/test_artifact_ref_sync.py, tests/test_doctor_artifact_branch_sync.py, tests/test_doctor_closed_ref_fix.py; в) пути-признаки (лимиты): orchestrator/parallel_limit.py."
spec_sha: c87a09e68c0f5df29c912a86ba27f1c8510f1aa7
schema_version: 5
---

# SPEC-AUDIT: doctor: неотправленные кодовые ветки видны, --fix досылает ссылки документов незакрытых задач

Второй аудит. SPEC c87a09e6 — редакция после решения Оператора на гейте
SPEC №1 (решения 1–11). Отклонения прошлого аудита, которые эти решения
прямо сняли, заново не поднимаю.

## ТЗ и SPEC
- Требования ТЗ 1–7 перенесены в SPEC 1–7 (SPEC.md:32–72) по смыслу и почти
  дословно. Преамбула критериев ТЗ (песочница, «Ловит мутацию», неизменные
  тесты факта 7) — требование 8 (SPEC.md:73). Зоны и «Только чтение» ТЗ —
  frontmatter `zones` и «Не входит» (SPEC.md:242). «Не входит» ТЗ перенесено
  целиком.
- Решения гейта 1–11 вошли в SPEC: решение 1 — AC-1 (`ahead: int | None`,
  база `origin/<base>`) и AC-2 (д); решение 2 — AC-2 (б), AC-6 (г);
  решение 3 — AC-2 (а)–(г); решение 4 — AC-3; решения 5–8 — AC-5; решения
  9–11 — AC-6 (в), (г), (д). Перечень — SPEC.md:264–287.
- Требований, которых нет ни в ТЗ, ни в решениях, в SPEC нет. Расхождений по
  содержанию не нашёл.

## Факты против кода
Подтвердилось (рабочий каталог):
- `orchestrator/artifact_branch.py:573` `_send`: без `origin` молча `False`;
  отказ журналируется всегда; успех — при `attempts > 1` или
  `_last_send_failed` (`:592`). `:93` `_PUSH_FAILED_ACTION`, `_attempt_push`
  отправляет `ref:ref` без force, повторяет только «сервер».
- `orchestrator/doctor/cli.py:330` — вызов `_fix_unsent_closed_refs`, `:355`
  — `all_checks` того же вызова; в `all_checks` `check_branch_freshness` стоит
  перед `check_artifact_ref_sync`.
- `orchestrator/doctor/branch_freshness.py:51–58` — один `fetch -q origin
  <base>` на клон, сверка с `origin/<base>`; `:44` — исключение закрытых и
  `awaiting_human`.
- `orchestrator/doctor/artifact_branches.py:17` — один `ls-remote` на
  репозиторий; `:62` `_live_ref_problem`; `:224` `_fix_unsent_closed_refs`;
  `:242–246` — одна строка `[FIX]` при молчащем `origin`.
- `orchestrator/parallel_limit.py:24` `busy_other_tasks` — heartbeat не
  старше `LEASE_STALE_AFTER_SEC`, pid проверяется только для своего host.
- `orchestrator/store.py:602` (запись `is_canary`), `orchestrator/catalog.py:831`,
  `orchestrator/github_adapter.py:159` — признак канарейки только в
  `tasks.is_canary`. `orchestrator/fsm.py` — `TERMINAL_STATES`, `AWAITING_HUMAN`.
- `orchestrator/artifact_branch.py:133` `repo_for_target` — ссылки документов
  живут в клоне проекта `repo_context.resolve(...).path`, том же, где кодовая
  ветка: один клон для обеих частей задачи.
- `tests/test_doctor_closed_ref_fix.py:152` `DoctorFixOrderTest` подменяет
  `store.db` на `lambda: None` и только названные починки — новая досылка
  должна при `conn=None` ничего не делать (требование 5 SPEC.md:62).

Опыт с внешним инструментом (git 2.50.1, временный каталог вне репозитория
пульта, `timeout 60`):
- хук `pre-receive` с `exit 1` даёт stderr `! [remote rejected] refs/artifacts/X
  -> refs/artifacts/X (pre-receive hook declined)` и `error: failed to push some
  refs`. `_classify_push_failure` (`artifact_branch.py:456`): `[rejected]`
  не входит подстрокой, шаблон `(failed)` в конце строки не совпадает →
  non-fast-forward, повтора и паузы нет. Решение 6 верно, AC-5 не ждёт пауз.
- `git ls-remote origin 'refs/heads/*'` при `origin` на несуществующий путь —
  rc 128 сразу, без ожидания. AC-3 и AC-6 (д) безопасны.

Не подтвердилось / уточнение:
- В пакете три правила «живой lease», и они различны:
  `parallel_limit.busy_other_tasks` (heartbeat + pid своего host),
  `lease.is_live` (`orchestrator/lease.py:419`, только heartbeat, pid не
  смотрит), `lease.foreign_live_lease` (`:274`, плюс фильтр сессии).
  Требование 2 SPEC (SPEC.md:41) называет правильное, но `busy_other_tasks`
  отбрасывает строку самой задачи (`parallel_limit.py:28`), поэтому прямо
  его вызвать нельзя. Под рукой у разработчика `lease.is_live` — у него
  другое правило. Само по себе это не ложь SPEC, но ниже это даёт
  отклонение 1.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да, малый | снято любое из шести исключений; `None` у `ahead` читается как 0; перепутаны тексты «не отправлена»/«расходится». До кода — ImportError `unsent`, безопасно. |
| AC-2 | да, средний | сверка по имени ветки вместо sha; постоянные `canary=False`/состояние; не подключён случай «нет в origin»; `ahead` от локальной `<base>`. **Не ловится наверняка** мутация «строка раньше `check_branch_freshness`»: подмену `all_checks` AC-2 не запрещает (отклонение 2). До кода — строки нет, тест красный; процессов не плодит. |
| AC-3 | да, средний | `remote_branch_sha` в цикле; `skip` на каждую задачу; молчащий `origin` → `ok`. Не ловится: лишний собственный `fetch` базы, по одному на клон (отклонение 4). Перехват `subprocess.run` (образец `tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py:96`) рекурсии не даёт. |
| AC-4 | да, малый | расходящаяся ссылка → «отправить»; перевёрнут предок; не учтены lease или канарейка. |
| AC-5 | да, средний | досылка после `all_checks`; `[FIX]` только при успехе; отправка мимо `_send` (нет записи FAILED); `origin_is_ancestor` всегда `False`; `--fix` шлёт кодовую ветку. Хук `pre-receive` в локальном bare-дублёре, не в настоящем репозитории. |
| AC-6 | да, средний | отправка с force (а); lease не подключён (б); перебор закрытых (в); `canary=False` (г); отправка при молчащем `origin` (д). **Не ловится**: «любая строка lease = живой lease», «heartbeat без pid» (отклонение 1); не отброшена задача без локальной ссылки (отклонение 3). |

Строки «Размер проверки» есть у всех шести (SPEC.md:105, 135, 151, 166, 194,
226). У правил AC-1 и AC-4 есть «Поверхность решения» с простыми входом и
выходом. У AC-2 равенство с выводом `branch_problem` записано (SPEC.md:110,
114). У AC-5/AC-6 перечислены все состояния решения о досылке, кроме «головы
равны». Этот случай поведенчески нейтрален (`push` без изменений), и
отклонением я его не считаю.

## Зоны
- Требования 1–7 меняют только `orchestrator/doctor/unsent.py` (новый),
  `orchestrator/doctor/cli.py` (строка в `all_checks` и вызов в блоке
  `--fix`), `orchestrator/doctor/__init__.py` (фасад) и `tests/`. Всё это
  есть в `zones` (SPEC.md:7).
- Карта `docs/codebase-map.md` (её регенерацию требует conventions-core)
  входит в `config.COMMON_ZONES` (`orchestrator/config.py:983`).
- Защищённых путей задача не трогает, песочница ролей не расширяется.
- Вспомогательное чтение (`gitcmd.is_ancestor`, `gitcmd.in_repo`,
  `store.all_leases`/`lease_row`, `liveness._age_seconds`/`_pid_alive`)
  идёт из модулей «только чтение»; менять их задача не заставляет.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `all_checks` получает строку `task-branch-sync` (`orchestrator/doctor/cli.py` ~:247) | строки `branch-freshness`/`artifact-ref-sync`; тесты ищут строки по имени, порядок и полный перечень имён не сверяет ни один тест (поиск `"branch-freshness"` в `tests/` пуст) | да | прежние тесты + AC-2, AC-3 | остаётся |
| блок `--fix` `cmd_doctor` получает досылку живых ссылок (`cli.py:330`) | порядок починок — `tests/test_doctor_closed_ref_fix.py:152` (`conn=None`) | да, если досылка при `conn=None` ничего не делает (требование 5) | `DoctorFixOrderTest` без правки | остаётся |
| то же — прочие тесты `cmd_doctor(fix=True)` | `tests/test_01m41ab597b330p2rcxcmvrzpe_docs_ref_refixation.py:585` (живая задача, но клон без origin, `make_project_repo(..., origin=False)` :177 — `_send` молчит); `tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py:155` (задачи `killed` до `--fix`); `tests/test_01m484rnv3qbdy3b0m16j916zp_artel_predicate.py:469` (задачи `done`); `test_01m4g8mnepecnx1tcedw4t4rpx_origin_sweep.py:105`, `test_git_hooks.py:544`, `test_01m70ryvvz5jpz9nj326mz2kzh_doctor_fix_suite_base.py:89`, `test_01m4axpy1py4ps1yafamd47vby_canary_doctor.py:161`, `test_01m5fa4nr91pcf47szt6v0q9hs_doctor_live.py:292` (живых задач не заводят) | да — у новой досылки нет в них предмета | без правки | остаётся |
| узел отправки `_send` и его журнал (`artifact_branch.py:573`) | `tests/test_artifact_ref_sync.py`, `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:491` (зовут `_fix_unsent_closed_refs` напрямую, не `cmd_doctor`) | да — код не меняется, новый вызывающий | без правки | остаётся |
| досылка закрытых/убитых `_fix_unsent_closed_refs` | `artifact_branches.py:224`; исключение закрытых из новой досылки | да | AC-6 (в) | остаётся |
| правило «живой lease» в новых вызывающих | `parallel_limit.py:24` (для предела параллельных задач) | частично: в командной части держатся только «свежий heartbeat + живой pid» | AC-6 (б). Lease с протухшим heartbeat или мёртвым pid — **не покрыто** | отклонение 1 |

Раздела «Меняемое поведение» нет, существующие тесты не меняются —
согласуется с требованием 8.

## Пути обхода гейтов
1. **Живой lease без pid и без возраста.** Разработчик берёт
   `lease.is_live(conn, id)` (только heartbeat) или `store.lease_row(...) is
   not None`. AC-6 (б) задаёт только свежий heartbeat с живым pid; AC-5 и
   прочие задачи lease не имеют. Обе мутации проходят все критерии. Но
   именно задачи с оставшейся строкой lease мёртвого цикла — класс инцидента
   из «Контекста». `_fix_dead_lease_groups` стоит в блоке `--fix` после
   досылки (`cli.py:331`), поэтому мёртвые строки ещё на месте, когда идёт
   новая досылка. Тогда такие задачи молча выпадают и из `task-branch-sync`,
   и из досылки.
2. **`all_checks` в AC-2 можно подменить.** Ограничение «не подменять» есть
   только в AC-5 (SPEC.md:185). Тест AC-2, который подменяет `all_checks`
   функцией «`check_branch_freshness`, затем `task-branch-sync`», выполняет
   критерий буквально, но не проверяет место строки в настоящем
   `all_checks`. Мутация из перечня AC-2 «строка поставлена раньше
   `check_branch_freshness`» проходит.
3. **Задача без локальной ссылки под `--fix`.** Требование 4 (SPEC.md:50)
   отбирает только задачи с локальной `refs/artifacts/<id>`, но ни AC-4 (вход
   `local` без случая «пусто»), ни AC-5/AC-6 этот отбор не проверяют. Если
   отбора нет, `_send` пытается отправить несуществующую ссылку: в журнал
   идёт ложная запись «push артефактной ветки FAILED», в вывод — строка
   `[FIX] … не дослано` у каждой живой задачи, заведённой до ADR-0021.
4. **Собственный запрос проверки к `origin`.** AC-1 (SPEC.md:93) говорит
   «без собственного запроса к `origin`», требование 3 — «запрос один на
   клон». AC-3 сравнивает только 3 задачи против 1, поэтому лишний `fetch`
   базы, по одному на клон, проходит. Вред малый: лишний сетевой вызов.

## Вердикт
`concerns`. SPEC ведома, все решения гейта №1 перенесены, факты о коде и о git
подтверждены, существующих тестов, которые сломаются, нет. Решить
отклонения может Оператор на гейте:

1. **Правило живого lease не закреплено на уровне команды**
   (SPEC.md:41 требование 2; AC-6 (б) SPEC.md:202; `orchestrator/lease.py:419`
   `is_live` — другое правило; `orchestrator/parallel_limit.py:28` исключает
   строку самой задачи). Предложение: AC-6 (или AC-2) получает случаи
   «строка lease с протухшим `heartbeat_ts`» и «свежий heartbeat, pid
   мёртвого процесса этой машины». Ожидание: задача сверяется (`warn`) и
   её ссылка досылается. Ловит мутацию: «любая строка lease = живой»,
   «heartbeat без pid» (`lease.is_live`).
2. **AC-2 не запрещает подмену `all_checks`** (SPEC.md:107–135, ср. SPEC.md:185).
   Предложение: в AC-2 (д) `all_checks` настоящий, разрешена подмена только
   отдельных проверок, не связанных с задачей. Иначе мутация «строка раньше
   `check_branch_freshness`» из перечня AC-2 не ловится.
3. **Не проверен отбор «есть локальная ссылка» под `--fix`** (SPEC.md:50,
   AC-4 SPEC.md:153, AC-5/AC-6). Предложение: AC-6 получает незакрытую
   задачу без lease и без локальной `refs/artifacts/<id>`. После `doctor
   --fix` у неё нет строки `[FIX]` и нет новой записи «push артефактной ветки
   FAILED».
4. **«Без собственного запроса к `origin`» не проверено** (SPEC.md:93,
   требование 3 SPEC.md:45, AC-3 SPEC.md:137). Низкий приоритет. Можно
   принять как есть или добавить в AC-3 абсолютный счёт: запросов
   `task-branch-sync` к `origin` — ровно один `ls-remote` на клон.
