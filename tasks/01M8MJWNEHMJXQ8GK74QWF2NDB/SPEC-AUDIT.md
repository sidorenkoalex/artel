---
task: 01M8MJWNEHMJXQ8GK74QWF2NDB
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_artifact_ref_sync.py::KillDocsRefTest::test_unsynced_ref_refuses_kill_and_keeps_state, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::KillReadsProjectTest::test_ac7_project_ref_unsynced_refuses_kill, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor; в) пути-признаки (тесты): tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py, tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py, tests/test_01m8mjwnehmjxq8gk74qwf2ndb_*.py, tests/test_artifact_ref_sync.py; г) budget_usd 45 ≥ 45; д) ТЗ ссылается на ADR: ADR-0021."
spec_sha: 9d2f2487a25599bedb1d9cc0e02f0ca98bb1b9e2
schema_version: 5
---

# SPEC-AUDIT: kill срабатывает и при неотправленных документах задачи

Проверена редакция SPEC `9d2f2487…` (второй аудит; первый — по `32ac3e03…`,
находки П-1…П-8 сняты решением Оператора на гейте SPEC 30.11). Код — рабочий
каталог на `7d9b026e`.

## ТЗ и SPEC
ТЗ → SPEC: требования ТЗ 1–5 — требования SPEC 1, 2, 3, 6, 7; критерии ТЗ
AC-1…AC-5 — AC-1, AC-2, AC-3, AC-4, AC-5 SPEC; правка трёх методов факта 6 —
раздел «Правка существующих тестов»; зоны и «Не входит» перенесены. Потерь нет.

ANSWER-1 → SPEC: вариант A (`store.py` в зонах, признак только ключевым
аргументом, отказ при другом целевом состоянии) — требование 4, AC-7, AC-8;
условия 3.1 — требование 3 и AC-13; 3.2 — требование 3, AC-1 и раздел правки;
3.3 — требование 5, AC-9; 3.4 — раздел правки (три утверждения перечислены);
3.5 — требование 6, AC-11, AC-12; 3.6 — AC-10; 3.7 (а) — AC-6, (б) — AC-5, (в) —
AC-8. Рамка $45 — `budget_usd: 45`.

Решения гейта SPEC 30.11, 1–8 → SPEC: 1 — AC-6 (по `tasks.fixed_sha` задачи);
2 — требования 3 и 6, AC-11 (а)/(б), AC-15; 3 — требование 3; 4 — AC-3;
5 — AC-2 (а); 6 — AC-16; 7 — требование 3, AC-1; 8 — требование 4, AC-8. Все
отражены.

SPEC → ТЗ: требований сверх ТЗ и ответов нет. Требование 5 (incident) —
условие 3.3 ANSWER-1; поверхности AC-7, AC-11, AC-13 — форма записи
(spec-authoring.md:128-130).

## Факты против кода
Подтвердилось:
- Отказ `kill` при расхождении — до перехода: `orchestrator/cleanup.py:640-645`
  (вызов `_refuse_unsynced_docs` — :645), тело `:716-731`, `sys.exit` — :731;
  цикл CAS — :648-657; снятие группы — :661 (после отказа, решение 4 верно).
- `set_state` — `orchestrator/store.py:1262`; ветки `drift is None` (паспорт и
  `record_fixation`) — :1308-1314, `else` → `fixation.journal_drift` — :1315-1317;
  паспорт отправляет ссылку сам (`_append_passport_line`, :1383-1399).
- `record_fixation` пишет `fixed_sha` и запись «sha зафиксирован» — :1420-1453;
  `latest_fixed_sha` — по target (:1505-1514), решение 1 верно.
- `origin_sync_refusal` — `orchestrator/artifact_branch.py:619-658`: `send_pending`
  первым, досылка одна (`not sent`), ветка «origin не ответил» без локального sha
  (:649-651), «локально (нет)» при отсутствии локальной ссылки (:657-658).
- `gitcmd.remote_ref_state` — `ls-remote`, различает «нет ссылки» ("", "") и
  «не ответил» ("", причина): `orchestrator/gitcmd.py:2145-2159`.
- `snapshot.CLOSING_INCIDENT_SOURCE`, `_closing_failed` — `orchestrator/snapshot.py:85-94`.
- `fixation.ref_drift`: нет локальной ссылки при записанной фиксации —
  `RefDrift(fixed, "")`, `moved == False` (`orchestrator/fixation.py:159-193`):
  `_cmd_kill` идёт в ветку сверки (`cleanup.py:642-645`), а `set_state` — в ветку
  `journal_drift` (`DOCS_REF_UNREAD_ACTION`); AC-15 и решение 8 согласованы.
- `doctor`: `_fix_unsent_closed_refs` (`orchestrator/doctor/artifact_branches.py:183-207`)
  досылает `artifact_branch.push` без force; `check_artifact_ref_sync` (:210-271)
  сверяет только живые (`live`) и закрытые с коммитом закрытия (`closed`) — у
  `killed` без коммита закрытия правила нет, новая ветка нужна.
- `tests/test_artifact_ref_sync.py:69` — `break_origin` (несуществующий путь).
- Уборка `kill` не трогает `refs/artifacts/<id>`: удаления ссылок в
  `orchestrator/` нет (единственный `update-ref -d` — приватная ссылка,
  `gitcmd.py:2219`); `cleanup_project_remote` удаляет только ветку задачи.

Поведение git (отказ хука `pre-receive` — один `git push`, без повтора; отказ
без fast-forward при отправке без force) опытом во временном каталоге проверить
не удалось — песочница отклонила запуск. Держится на коде и тестах: отказ хука
классифицируется non-fast-forward (`artifact_branch.py:81`, :407-415) и не
повторяется (:441-449; `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:322-353`);
ответ 5xx повторяется (:356-376). Это основание отклонения О-3.

Не подтвердилось: ложных утверждений о коде не найдено.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | `kill` по-прежнему отказывает (состояние `in_dev`); `_commit_closing` зовётся на пути расхождения (локальная голова сдвинута); запись журнала без sha `origin` или до `state -> killed`. До кода: `SystemExit`, тест красный, безопасно |
| AC-2 | частично | (а) — запись без текста отказа git. (б) — **отклонение О-2**: причина не задана, а условие отказа `origin` не названо |
| AC-3 | да, форма опасна | путь расхождения выходит раньше `_group_kill_lease_step`. **Отклонение О-1**: живой lease в `in_dev` без `--yes` даёт отказ «цикл жив» в обеих фазах; lease с pid процесса теста — `SIGKILL` раннеру |
| AC-4 | да | `doctor` молчит о `killed` без коммита закрытия; `--fix` не досылает |
| AC-5 | да | признак передаётся всегда (нет паспорта и коммита закрытия при совпадении); гейт мержа перестаёт отказывать |
| AC-6 | да | `record_fixation` зовётся с признаком (новая запись «sha зафиксирован»); `journal_drift` пишет `DOCS_REF_INCIDENT_ACTION` |
| AC-7 | да | правило допускает признак для `escalated`/`done` |
| AC-8 | да | признак позиционный или по умолчанию включён; отказ после `_cas_state` (состояние меняется); признак глушит `journal_drift` при `drift is not None`. Не ловит порядок отказа и `_escalate_on_moved_ref` — О-5 |
| AC-9 | да | incident не поднимается на пути расхождения |
| AC-10 | да, если задана форма отказа | вторая отправка (досылка в `set_state`/`_commit_closing` или повтор сверки); 0 отправок (сверка снята). **Отклонение О-3**: при отказе формы 5xx верный код делает до 3 вызовов |
| AC-11 | да | (а) `None` при `origin == ""`; нет `docs --fetch-all`; (б) `unsynced_kill_resend("", "", X)` разрешает отправку |
| AC-12 | да | `--fix` досылает без сверки с опорной точкой; `doctor` ловит прочие `killed` без коммита закрытия |
| AC-13 | да | значение константы прежнее; деталь без sha `origin` или без причины. Правило для `origin == "" and reason == ""` не задано — О-2 |
| AC-14 | да | тест без «Ловит мутацию»; правка вне трёх методов |
| AC-15 | да | `--fix` при пустой опорной точке отправляет; текст без `docs --fetch-all` |
| AC-16 | да | досылка с `--force` |

Цена проверки: строки «Размер проверки» есть у всех 16 критериев; большой
только AC-3, с обоснованием, и меньший размер свойство действительно не держит
(живой процесс и сигнал ОС). Поверхности AC-7, AC-11, AC-13 — публичные имена в
модулях зон, вход и выход простыми значениями. Критерий подключения есть
только у AC-7 (AC-8) — по AC-11 и AC-13 его нет, **отклонение О-4**.

Красная фаза: все критерии — песочница с собственным bare-`origin`, без сети
(AC-2 (а) — локальный путь, решение 5), `git_spy` подменяет
`subprocess.run` в процессе теста; рекурсии и неограниченного порождения
процессов нет. Единственный дочерний процесс — AC-3 (≤ 30 с, `addCleanup`
`os.killpg`); остаётся пробел О-1.

## Зоны
`zones`: `orchestrator/cleanup.py`, `orchestrator/store.py` (ANSWER-1, ответ 1),
`orchestrator/doctor/artifact_branches.py`, долгоживущий файл задачи и два
файла с методами из мандата. Требования 1–3 меняют `_cmd_kill`, требование 4 —
`set_state`, требование 6 — `check_artifact_ref_sync`/`_fix_unsent_closed_refs`
(оба уже вызываются: `orchestrator/doctor/cli.py:248`, :330), новые публичные
функции — в зонах. `docs/codebase-map.md` и `tests/` — `config.COMMON_ZONES`
(`orchestrator/config.py:938`). Требование 5 выполнимо без правки
`snapshot.py` (вызов `_closing_failed` либо `alerts.raise_alert` с
`CLOSING_INCIDENT_SOURCE`). Защищённых путей не задевает: `docs/invariants.md`
явно в «Не входит». Песочница ролей не меняется.

## Матрица неослабления
Матрица — в ANSWER-1 (18 строк); все условия «ок при условии» внесены в SPEC
(см. «ТЗ и SPEC»). Сверка с кодом и тестами:

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| три метода мандата | отказ `kill` при расхождении (`cleanup.py:716-731`; `tests/test_artifact_ref_sync.py:266-281`; `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py:438-465`, :538-570) | нет — механизм снят поправкой 30.11 к ADR-0021 | AC-1, AC-2, AC-15; утверждения о ссылке в выводе, голове и действии журнала сохраняются (раздел правки) | ок |
| `KILL_UNSYNCED_JOURNAL_ACTION` — новое значение | `test_ac7_pult_ref_state_does_not_decide_kill` (`test_01m409…:466-488`, `assertNotIn`) | да — совпадающая ссылка внешней задачи записи не даёт; по коду тест остаётся зелёным | тот же метод без правки; AC-13 | ок |
| `set_state` — переход без паспорта с признаком | паспорт на каждом переходе (`store.py:1308-1314`) | да, кроме `kill` с расхождением | AC-5, AC-6, AC-7, AC-8 | ок; порядок с веткой сдвига — О-5 |
| `set_state` — сигнатура | `tests/test_cas_set_state.py::SetStateCasTest::test_expected_state_is_keyword_only` | да — ключевой аргумент с умолчанием; подмены `set_state` в тестах принимают `**kwargs` (`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py:849-851`) или `mock` | AC-8 | ок |
| одна отправка ссылки за вызов | `artifact_branch.py:640-646`; `test_01m5rwnj…:498-535` | да | AC-10 | ок при форме отказа — О-3 |
| incident при незаписанном коммите закрытия | `snapshot.py:88-94`; `test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ClosingFailureTest` | да | AC-9 | ок |
| `doctor --fix` без force, не досылает сдвинутую | `tests/test_artifact_ref_sync.py::DoctorFixResendsClosingCommitTest` | да — распространяется на `killed` без коммита закрытия | AC-4, AC-12, AC-15, AC-16 | ок |
| `doctor` о прочих `killed` без коммита закрытия | молчит (`artifact_branches.py:84-98`, :231-234) | да | AC-12, второе предложение | ок |
| гейт мержа и `done` при расхождении | `tests/test_artifact_ref_sync.py::MergeGateDocsRefTest`; часть `test_ac9` | да | AC-5; неизменная часть `test_ac9` — ревью по списку SPEC | ок |
| уборка `kill` с отклоняющим `origin` | `tests/test_01m568xfym68eyhh0c16y7d7f0_project_kill_cleanup.py:100-113`, `tests/test_01m5fgjw4rbn9c9p48q8mdhjx1_merged_remote_cleanup.py:83-87` — хуки отклоняют только удаление `refs/heads/task/*` | да — ссылку документов эти тесты не отклоняют, путь не меняется | те же тесты без правки | ок |

Прочие существующие тесты, которые сломаются: не найдено. `kill` с
отклоняющим запись `refs/artifacts/*` `origin` зовут только три метода
мандата (поиск `reject_ref_pushes`/`break_origin`/`pre-receive` по `tests/`).
Раздел «Меняемое поведение» не применяется — смена вида утверждения идёт по
мандату ANSWER-1, это верно.

## Пути обхода гейтов
- Обойти досылку при `kill` (0 отправок) — ловит AC-10 («ровно один раз»).
- Передавать признак всегда — ловит AC-5.
- Писать паспорт и откатывать ссылку — ловят AC-1 (голова) и AC-6 (запись
  «sha зафиксирован»).
- Отличать убитые с расхождением задачи по отсутствию коммита закрытия, а не по
  действию журнала, — ловит AC-12, второе предложение.
- Писать правило `doctor` отдельно от функций AC-11 и деталь отдельно от
  AC-13 — тесты поверхностей зелёные, а команда решает иначе (О-4). Конкретная
  мутация: `check_artifact_ref_sync` пропускает убитую с расхождением задачу,
  если ссылки в `origin` нет (`origin == ""`), — AC-11 (а) зелёный на функции,
  а поведенческого критерия `doctor` для этого случая нет (AC-2 (б) кончается
  на `kill`, AC-15 — случай `local == ""`).
- Отказ признака после `_escalate_on_moved_ref` — признак с `done` при
  сдвинутой голове уводит задачу в `escalated`, а не отказывает (О-5); вызывателя
  кроме `kill` нет, риск низкий.

## Вердикт
`concerns`: SPEC вести дальше можно, отклонения решаются уточнением формулировок
Оператором на гейте.

- **О-1 (AC-3, безопасность и проверяемость теста).** AC-3 требует lease со
  «своим host, живым pid», но не говорит, чей это pid и как звать `kill`.
  (1) Свежий heartbeat в `in_dev` — `_live_cycle_role` возвращает роль, и
  `cmd_kill` без `confirmed=True` отказывает «цикл жив» раньше всего
  (`orchestrator/cleanup.py:531-534`, :444-463, :427-441) — тест красный и на
  верном коде. (2) `_cmd_kill` шлёт `SIGKILL` pid держателя из снимка lease на
  своём host без проверки heartbeat (`cleanup.py:672-678`): lease с pid
  процесса теста (`os.getpid()`) убьёт раннер тестов. Нужна форма: pid lease —
  pid того же дочернего процесса (не процесса теста), pgid — его группа; `kill`
  с `confirmed=True` либо heartbeat старше `config.LEASE_STALE_AFTER_SEC`.
  Решение 4 гейта задаёт только срок жизни процесса и `addCleanup`.
- **О-2 (требование 3, AC-2 (б), AC-13).** Случай «ссылки в `origin` нет»:
  `remote_ref_state` даёт `("", "")` (`orchestrator/gitcmd.py:2158-2159`) —
  sha нет и причины нет, а AC-2 (б) требует «причину вместо sha в `origin`»;
  какой текст — не задано, и AC-13 не задаёт
  `unsynced_kill_detail(local, "", "")`. Тест на (б) не может утверждать
  конкретную деталь. Кроме того, в (б) не сказано, что `origin` отклоняет
  отправку: при принимающем `origin` досылка создаст ссылку
  (`artifact_branch.py:644-646`) и `kill` пойдёт путём совпадения. Также AC-13
  не называет слово «нет» при `local == ""` (требование 3) — его держит только
  AC-15.
- **О-3 (AC-10).** «Отклоняющий `origin`» без формы отказа: отказ хука
  (`[remote rejected] … (pre-receive hook declined)`) — non-fast-forward, один
  `git push` (`artifact_branch.py:81`, :407-415); ответ 5xx повторяется до
  `PUSH_SERVER_RETRY_ATTEMPTS = 3` раз (`artifact_branch.py:78`, :441-449;
  `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py:356-376`) — с
  такой формой «ровно один раз» ложно на верном коде. Нужно назвать отказ хуком
  `pre-receive` (по образцу `reject_ref_pushes`, `tests/test_artifact_ref_sync.py:77`,
  или `_reject`, `test_01m5rwnj…:322-330`).
- **О-4 (AC-11, AC-13 — нет критериев подключения).** По
  `skills/spec-authoring.md:121-126` связку команды с функцией заказывает
  отдельный критерий подключения: исход и текст команды равны выводу функции на
  том же входе, во всех состояниях решения с перечислением. Для
  `unsynced_kill_problem`/`unsynced_kill_resend` (`doctor`, `doctor --fix`) и
  `unsynced_kill_detail` (`kill`) его нет; поведенческие AC-4, AC-12, AC-15,
  AC-16, AC-1, AC-2 покрывают часть состояний, но не случай `origin == ""` у
  `doctor` (мутация — в «Путях обхода гейтов»).
- **О-5 (требование 4, AC-8, низкий риск).** «С признаком и любым другим
  целевым состоянием `set_state` отказывает» и «признак меняет только ветку
  `drift is None`» не задают порядок при сдвинутой голове: отказ после
  `_escalate_on_moved_ref` (`orchestrator/store.py:1304-1306`) переведёт задачу в
  `escalated` вместо отказа. AC-8 проверяет отказ только при несдвинутой голове.
  Вызывателя с признаком, кроме `kill` (`killed`), нет.

Ложных утверждений о коде нет; существующих тестов, сломанных вне мандата, не
найдено; решения гейта 1–8 выполнимы в зонах и не противоречат друг другу и
ANSWER-1.
