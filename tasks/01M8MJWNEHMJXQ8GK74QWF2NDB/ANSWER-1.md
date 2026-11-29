---
task: 01M8MJWNEHMJXQ8GK74QWF2NDB
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

---
name: ""
metadata:
  node_type: memory
  task: 01M8MJWNEHMJXQ8GK74QWF2NDB
  type: answer
  author_role: operator
  status: ready
  schema_version: 2
  originSessionId: b8dd28ea-b98c-474f-ab7e-687c8dcc7951
  modified: 2026-11-29T21:36:01.302Z
---

# ANSWER-1: ответ Оператора

## Ответы

Основание: решения Оператора эпика E01M6XF2S9HW3XZF4Q734444JSZ от 30.11.2026 — №5 («Да, все три»: задача заводится) и №7 (дословно: «Да, оба мандата» — «Мандат: разрешить правку трёх методов — test_unsynced_ref_refuses_kill_and_keeps_state в tests/test_artifact_ref_sync.py, test_ac7_project_ref_unsynced_refuses_kill и test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor в tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py: ожидание отказа kill меняется на ожидание закрытия задачи по требованиям 1–3 ТЗ; в test_ac9 меняется только часть о kill, части о гейте мержа и doctor остаются. Другие существующие тесты не меняются. Основание — поправка 30.11.2026 к ADR-0021»). Ответ на вопрос 1, условия к SPEC и рамка — по праву сессии Оператора на этап (ответы ролям и расширение зон с матрицей неослабления, рамка до $100).

1. Вопрос 1 — вариант A. Зоны SPEC расширяются файлом `orchestrator/store.py` (поле `zones` SPEC; строки мандата на зоны не нужно). `set_state` получает признак «ссылка документов не совпадает с `origin`» — только ключевым аргументом со значением по умолчанию «нет», как `expected_state` (`tests/test_cas_set_state.py::SetStateCasTest::test_expected_state_is_keyword_only`). Его передаёт только `cleanup._cmd_kill`. С признаком переход в `killed` идёт без строки паспорта и без перефиксации; запись журнала об инциденте целостности (`fixation.journal_drift`, `DOCS_REF_INCIDENT_ACTION`) на этом пути не пишется — сдвига мимо пульта нет. С признаком и любым другим целевым состоянием `set_state` отказывает исключением и состояние не меняет. Без признака поведение прежнее для всех переходов. Требования 1–2 и AC-1 ТЗ остаются буквально.

2. Вопрос 2 — мандат строками с точностью до метода (`<файл>::<Класс>::<метод>`, `orchestrator/advance_gates/mandate.py`). Внутри названного метода гейт неослабления засчитывает любое изменение, поэтому неизменность частей о гейте мержа и `doctor` в `test_ac9_…` держит ревью по списку из SPEC (условие 4 ниже).

3. Обязательные условия к SPEC (по независимой проверке ответа):
   1) `cleanup.KILL_UNSYNCED_JOURNAL_ACTION` сохраняет имя и получает значение действия требования 3 ТЗ — «kill: документы задачи не отправлены». Тогда `tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::KillReadsProjectTest::test_ac7_pult_ref_state_does_not_decide_kill` (утверждение `assertNotIn(cleanup.KILL_UNSYNCED_JOURNAL_ACTION, …)`) остаётся без правки и продолжает ловить свою мутацию «сверка kill читает ссылку пульта».
   2) Вывод `kill` по требованию 3 называет и ссылку `refs/artifacts/<id>`; утверждения `assertIn(self.ref, out)` в `test_unsynced_ref_refuses_kill_and_keeps_state` и в `test_ac7_project_ref_unsynced_refuses_kill` остаются. В `test_ac7_project_ref_unsynced_refuses_kill` остаётся проверка, что голова ссылки в репозитории проекта прежняя.
   3) Незаписанный коммит закрытия у задачи, убитой с расходящейся ссылкой, поднимает incident-оповещение тем же путём, что прочие незаписанные коммиты закрытия (`cleanup._commit_closing` / `snapshot.commit_closing`, SPEC 01M4M67SGNEYMN9F1C7XVX24XE требование 4) — правило «каждая задача `killed` либо с коммитом закрытия, либо с incident-оповещением» сохраняется. Критерий на это.
   4) SPEC перечисляет утверждения `test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor`, которые не меняются: `doctor` предупреждает о неотправленной ссылке; `approve` на гейте мержа пишет `MERGE_UNSYNCED_JOURNAL_ACTION`; состояние после него — `merge_gate`. Меняется только часть после `cleanup.cmd_kill`.
   5) Опорная точка `doctor` для задачи, убитой без коммита закрытия, — локальный sha из записи журнала требования 3: `doctor` предупреждает, пока голова ссылки не совпадает с `origin`; `doctor --fix` досылает без force только голову, равную опорной точке. Такие задачи `doctor` отличает от прочих `killed` по действию журнала требования 3, а не по отсутствию коммита закрытия. Критерий: ссылка, сдвинутая после такого `kill`, не досылается (по образцу `tests/test_artifact_ref_sync.py::DoctorFixResendsClosingCommitTest::test_fix_does_not_resend_a_ref_moved_after_closing`).
   6) Критерий: за один вызов `kill` при отклоняющем `origin` — ровно одна отправка ссылки `git push` (по образцу `git_spy` из `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py`).
   7) Критерии к варианту A: (а) после `kill` с расходящейся ссылкой в ссылке документов нет нового коммита паспорта, фиксация прежняя, записи `DOCS_REF_INCIDENT_ACTION` нет; (б) `kill` при совпадающей ссылке пишет строку паспорта `killed` и коммит закрытия, как сейчас (AC-5 ТЗ); (в) `set_state` с признаком при целевом состоянии, отличном от `killed`, отказывает и состояние не меняет.

4. Рамка задачи — $45 (вариант A и условия выше: ориентир аналитика ~$40).

## Мандат

Ослабление тестов разрешено: tests/test_artifact_ref_sync.py::KillDocsRefTest::test_unsynced_ref_refuses_kill_and_keeps_state, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::KillReadsProjectTest::test_ac7_project_ref_unsynced_refuses_kill, tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_artifact_ref_sync.py::KillDocsRefTest::test_unsynced_ref_refuses_kill_and_keeps_state — ожидание отказа `kill` и состояния `in_dev` | `kill` при расходящейся ссылке отказывает, состояние не меняется (`orchestrator/cleanup.py`, `_refuse_unsynced_docs`) | нет — механизм отказа снимается решением Оператора (поправка 30.11.2026 к ADR-0021) | исчезает вместе с механизмом; новое поведение — AC-1, AC-2 ТЗ | ок |
| тот же метод — вывод называет ссылку (`assertIn(self.ref, out)`) | вывод отказа называет `refs/artifacts/<id>` | да | тот же метод (утверждение остаётся), условие 3.2 | ок при условии: условие 3.2 в SPEC |
| тот же метод — голова ссылки прежняя | `kill` не пишет в ссылку при расхождении | да | тот же метод; AC-1 ТЗ; критерий 3.7 (а) | ок при условии: критерий 3.7 (а) в SPEC |
| тот же метод — действие журнала `KILL_UNSYNCED_JOURNAL_ACTION` | журнал называет исход `kill` при расхождении | да — константа сохраняет имя, значение — действие требования 3 | тот же метод; условие 3.1 | ок при условии: условие 3.1 в SPEC |
| неотправленные документы не теряются | задача остаётся живой, ссылку можно дослать | да — локальная ссылка сохраняется (требование 2 ТЗ), `doctor` предупреждает, `--fix` досылает (требование 4 ТЗ) | AC-1, AC-4 ТЗ; условие 3.5 | ок при условии: условие 3.5 и его критерий в SPEC |
| `doctor --fix` не досылает ссылку, изменённую после закрытия | `tests/test_artifact_ref_sync.py::DoctorFixResendsClosingCommitTest::test_fix_does_not_resend_a_ref_moved_after_closing` (для задач с коммитом закрытия) | да — распространяется на задачи без коммита закрытия через опорную точку | условие 3.5, новый критерий | ок при условии: условие 3.5 в SPEC |
| tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::KillReadsProjectTest::test_ac7_project_ref_unsynced_refuses_kill | сверка ссылки внешнего проекта идёт по `origin` репозитория проекта; голова в git проекта не меняется | да — сверка остаётся (досылка при `kill`), отказ снимается | тот же метод: закрытие, запись журнала, голова в git проекта прежняя; условие 3.2 | ок при условии: условие 3.2 в SPEC |
| tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::KillReadsProjectTest::test_ac7_pult_ref_state_does_not_decide_kill (мандатом не покрыт, не меняется) | `kill` внешней задачи не решается состоянием ссылки пульта | да | тот же метод без правки — при условии 3.1 он продолжает ловить мутацию | ок при условии: условие 3.1 в SPEC |
| tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py::ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor — часть о `kill` | отказ `kill` у задачи артели при расхождении | нет (часть о `kill`) — как в первой строке | тот же метод (часть о `kill` — ожидание закрытия) | ок |
| тот же метод — части о `doctor` и гейте мержа | `doctor` предупреждает о неотправленной ссылке; гейт мержа отказывает, состояние `merge_gate` | да, без изменений (требование 5 ТЗ) | тот же метод; держит только ревью по списку условия 3.4 (мандат по методу засчитывает любое изменение внутри метода); `MergeGateDocsRefTest` не меняется | ок при условии: условие 3.4 в SPEC |
| `orchestrator/store.py::set_state` — пропуск строки паспорта и фиксации при `killed` с признаком | строка паспорта на каждом переходе (`store._append_passport_line`, SPEC T094 требование 11) | да, кроме `kill` с расходящейся ссылкой — второе исключение рядом с веткой сдвинутой головы | запись журнала требования 3; критерии 3.7 (а), (б) | ок при условии: критерии 3.7 (а), (б) в SPEC |
| то же — признак не становится обходом паспорта | единственный путь без паспорта — сдвинутая голова (`store.set_state`, `drift is not None`) | да — признак принимает только `killed`, иначе отказ; только ключевой аргумент со значением по умолчанию | критерий 3.7 (в); `tests/test_cas_set_state.py::SetStateCasTest` | ок при условии: критерий 3.7 (в) в SPEC |
| то же — запись об инциденте целостности только при настоящем сдвиге | `fixation.journal_drift` пишет `DOCS_REF_INCIDENT_ACTION` только при сдвинутой голове | да — новый путь её не пишет | критерий 3.7 (а) | ок при условии: критерий 3.7 (а) в SPEC |
| то же — единственная точка смены состояния | `store.set_state` (SPEC T050) | да — переход через `set_state` (вариант C отвергнут) | `tests/test_cas_set_state.py::SetStateCasTest` | ок |
| не больше одной отправки ссылки за вызов | `artifact_branch.py` (SPEC 01M5QR7KGYZNVWDP5H86S9PY04 требование 2); `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py` — без `kill` | да | новый критерий условия 3.6 | ок при условии: условие 3.6 в SPEC |
| коммит закрытия и RETRO у `killed` | незаписанный коммит закрытия поднимает incident-оповещение (`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py::ClosingFailureTest::test_ac8_kill_closing_failure_keeps_killed_cleanup_and_raises_incident`) | да — у задачи без коммита закрытия поднимается incident-оповещение; RETRO у неё нет, как при любом незаписанном коммите закрытия | условие 3.3, новый критерий | ок при условии: условие 3.3 в SPEC |
| реестр инвариантов, инвариант 14 (`docs/invariants.md`) | «Kill switch срабатывает всегда» — ссылка реестра на `test_kill_cleanup.CleanupWithoutGitTest` | да — свойство усиливается (случай «origin отклоняет отправку»), но реестр на новый тест не укажет | долгоживущий файл задачи `tests/test_01m8mjwnehmjxq8gk74qwf2ndb_*.py` (новый случай «origin отклоняет отправку»); `tests/test_kill_cleanup.py::CleanupWithoutGitTest` не меняется | ок при условии: долгоживущий файл задачи содержит случай AC-1 ТЗ; строку реестра правит Оператор (защищённый путь) — строка копилки |
| гейт мержа и закрытие `done` при расхождении | `tests/test_artifact_ref_sync.py::MergeGateDocsRefTest` | да, без изменений | `tests/test_artifact_ref_sync.py::MergeGateDocsRefTest` (не меняется); AC-5 ТЗ | ок |

Независимая проверка: подтверждаю с условиями — независимый проверяющий без контекста сессии 30.11.2026 (чтение кода на 7d9b026e) подтвердил вариант A и форму мандата и выставил шесть условий; все шесть внесены в ответ (пункт 3, строки матрицы о `test_ac7_pult_ref_state_does_not_decide_kill`, части `test_ac9`, RETRO и incident-оповещении, опорной точке `doctor`, имени ссылки в выводе, числе отправок, записи `journal_drift`, ссылке на тест CAS, реестре инварианта 14).
