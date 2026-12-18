"""doctor: pre-flight, recovery-сверка, сироты, живой и офлайн-смоук CLI
(A3, tasks/T022/SPEC.md).

Один набор именованных чек-функций (`Check`), два потребителя:

- `runner.cmd_run` берёт `preflight_checks` — быстрые блокирующие проверки
  перед стартом шага (требование 2);
- команда `doctor` (`cmd_doctor`) прогоняет весь набор `all_checks`,
  включая дорогие (живой смоук CLI) и разовые (recovery-сверка, сироты).

Отсутствие токена роли, найденность CLI, свободное место на диске
и layout внешнего target'а — блокирующие (`status="fail"`) в preflight.
Git-идентичность тоже участвует в preflight (текст требования 2
перечисляет её среди «быстрых проверок») — предупреждением
(`"warn"`), не блоком: `runner.run_agent_once` уже проверяет её ещё раз
перед стартом процесса агента и журналит собственным предупреждением
(`agent env WARNING`) с существующим тестом на некритичность отказа
(`tests/test_multitarget.py`, `...identity_is_journalled_before_the_step`)
— превращать её в preflight в блок означало бы сломать тот тест без ADR
(принцип целостности). Двойная проверка (preflight + запуск агента) —
сознательно принятая избыточность ради видимости уже в preflight, а не
молчаливое исключение пункта требования. Она пропускается, если к этому
моменту preflight уже нашёл блокирующий провал (токен/CLI/диск) — шаг
всё равно не стартует, платить subprocess-вызовом `git config` за
дополнительную информацию не о чем не нужно (и, отдельно, ломает тесты,
проверяющие «при провале preflight не происходит вообще никаких
subprocess-вызовов», см. `preflight_checks`).

Версия CLI (требование 5) — часть per-step preflight (T037). Изначально
(T022) сюда не входила: живой прогон `claude --version` через
`subprocess.run` внутри `preflight_checks()` был реализован и прогнан
против полного набора тестов — 76 упавших тестов в 8+ файлах, все —
из-за того, что `subprocess.run` внутри порождает `Popen`, а десятки
существующих тестов подряд мокали `runner.subprocess.Popen` напрямую
(единый модульный объект `subprocess` на весь процесс — подмена ловила
любой Popen-вызов, включая посторонний). Оператор 25.08 сузил
требование 5 до одной проверки в `doctor` (SPEC.md tasks/T022 обновлён,
см. tasks/T022/PLAN.md «Риски»), а ревизию мокинга subprocess вынес
строкой беклога P3. T037 эту ревизию сделала: `runner.spawn_agent` —
отдельная от `subprocess.Popen` точка мокинга cli-вызова агента (по
образцу `gitcmd.git`/`keychain.token`), тесты переведены на её мокинг —
конфликт снят, сверка пина CLI вернулась в `preflight_checks()`.

Проверки, представляющие операционный инцидент, а не «шаг сейчас не
стартует» (recovery, сироты, давность бэкапа), заводят строку в
`alerts` (kind=incident) — так Оператор может её `alert-ack`. Точечные
блокировки шага (preflight fail) в alerts не дублируются: они уже видны
именованной причиной в журнале конкретной задачи.

Разрез на пакет (01M1TT9BPBRYMDXXEWVZSRG51V): разделы бывшего монолитного
`orchestrator/doctor.py` (1856 строк) разъехались по подмодулям этого
пакета — один раздел (граница комментария-разделителя) на файл, тело
функций не переписано, только перенесено. Этот файл (фасад) — ЕДИНСТВЕННОЕ
место, где коллаборанты (`alerts`, `artifact_branch`, `brief`, `canary`, `ci`,
`coldstart`, `config`, `conventions`, `fixation`, `forge`, `gitcmd`, `liveness`,
`parallel_limit`, `pool_seal`,
`project_profile`, `projects`, `providers`, `roles`, `runner`, `snapshot`, `spend`, `stack`, `store`,
`targets`, `workspace`, `zone_lock`, `subprocess`, `shutil`) импортируются напрямую — подмодули
их не импортируют (AC-9: сканирующий тест красит любой прямой
`import subprocess`/`import shutil`/`from orchestrator import gitcmd` в
подмодуле). Единый приём на весь пакет (AC-4): каждый подмодуль делает
`from orchestrator import doctor` у себя в шапке (это безопасно даже во
время инициализации самого пакета — Python регистрирует частично
собранный модуль в `sys.modules` до выполнения тела `__init__.py`, так
что подмодуль получает ссылку на объект, который к моменту первого
РЕАЛЬНОГО ВЫЗОВА любой функции уже полностью собран) и внутри тела
каждой функции читает коллаборанта через атрибут `doctor.<имя>` —
`doctor.config.ROOT`, `doctor.gitcmd.git(...)`, `doctor.subprocess.run(...)`
и т.д., а не через локально импортированное имя. Это же правило
применено и к ссылкам НА ДРУГИЕ разделы бывшего монолита (например,
`doctor.Check(...)`, `doctor._auto_ack_gone(...)`, `doctor.check_leases`
внутри `all_checks`) — единственный узел связывания подпакета сам с
собой снова этот фасад, а не граф прямых импортов между подмодулями.
Благодаря чтению в момент вызова `mock.patch.object(doctor, "gitcmd", ...)`
и аналогичные подмены продолжают работать как раньше — они переживают
разрез, потому что подмодуль всегда смотрит на ТЕКУЩИЙ атрибут фасада,
а не на объект, захваченный при загрузке.

Чисто вычислительные стандартные модули (`os`, `re`, `json`, `socket`,
`statistics`, `sys`, `tempfile`, `time`, `pathlib.Path`) в это правило не
попадают — их никто не подменяет в тестах, поэтому подмодули импортируют
их обычным образом, локально, где нужно.
"""
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from pathlib import Path

from .. import (acceptance, alerts, artifact_branch, brief, canary, ci, coldstart,
                config, conventions,
                cycle_hint,
                fixation, forge, gitcmd, keychain, lease, liveness, merge_lock, models,
                notes, parallel_limit, pool_seal, project_profile,
                projects, providers, reference_cache,
                repo_context, roles,
                runner, snapshot, spend, stack, store, targets, workspace,
                zone_lock)
# Сводка цены набора — под другим именем: `doctor.suite_cost` — подмодуль
# этого пакета (его импорт ниже перезаписал бы атрибут фасада).
from .. import suite_cost as suite_cost_core
# Провайдер `codex` — ЕДИНСТВЕННЫЙ провайдер, чьи проверки этот пакет
# ведёт поимённо (его имена строк не совпадают с именами Claude, SPEC
# 01M32NH6P053978AER66P0X4GN, требование 12), поэтому его константы
# (имя CLI, минимум версии, перечень выключаемых функций) связываются
# здесь же, в фасаде, тем же приёмом, что и остальные коллаборанты:
# подмодули читают их через `doctor.codex_provider.<имя>`.
from ..providers import codex as codex_provider

# status: "ok" | "warn" | "fail" | "skip" ("skip" — честный пропуск проверки,
# требование 9: сверка forge-политики без `gh`/сети — не провал и не ок).
Check = namedtuple("Check", "name status detail")

VERSION_RE = re.compile(r"\d+\.\d+\.\d+")
ISOLATION_MARKER = "АРТЕЛЬ-ИЗОЛЯЦИЯ-A3-МАРКЕР-НЕ-ДОЛЖЕН-ПРОСОЧИТЬСЯ"
ISOLATION_SMOKE_TARGET = "__doctor_isolation_smoke__"
LIVE_SMOKE_PROMPT = "Ответь одним словом: ок."
LIVE_SMOKE_TIMEOUT_SEC = 120
# Анти-race `check_leases` (SPEC 01M1G..., требование 5, AC-9): интервал
# между двумя снимками `liveness._pid_alive` одного и того же lease перед
# тем, как считать его мёртвым — тот же порядок величины, что уже
# использует `pause.TERMINATE_POLL_SEC` для опроса живости pid.
LEASE_DEAD_RECHECK_SEC = 0.05

from .preflight import (check_cli_found, cli_version, check_cli_version,
                        check_token, check_git_identity, check_disk_space,
                        codex_cli_version, check_codex_cli_found,
                        check_codex_cli_version, CODEX_AUTH_CHECK,
                        CODEX_AUTH_RECIPE, check_codex_chatgpt_auth,
                        check_codex_role_home, model_provider_mismatches,
                        check_model_provider_cli,
                        _role_home_diff, _provider_home_check,
                        check_role_home_reference,
                        check_target_layout, TARGET_WRAPPER_MARKERS,
                        check_target_wrapper, check_target_wrapper_worktrees,
                        agent_roles,
                        agent_roles_or_empty,
                        check_role_providers, provider_preflight_checks,
                        preflight_checks)
from .isolation import (isolation_smoke, CODEX_SMOKE_CHECK,
                        provider_isolation_smokes, codex_isolation_smoke,
                        FOREIGN_SECRETS_CHECK, check_foreign_provider_secrets,
                        _foreign_provider_secrets, ROLE_GIT_BOUNDARY_CHECK,
                        check_role_git_boundary)
from .live_smoke import live_smoke, _live_smoke_run
from .recovery import recovery_check
from .auto_ack import (_BRANCH_ALERT_RE, _DIR_ALERT_RE, _WORKTREE_ALERT_RE,
                       _auto_ack_gone, _branch_alert_live, _dir_alert_live,
                       _worktree_alert_live)
from .orphans import (_is_legit_task_worktree, _orphan_worktrees,
                       _project_clones, _canary_temp_directory,
                       _orphan_temp_dirs, _temp_owner_alive,
                       _fix_orphan_temp_dirs, check_orphans,
                       check_compose_stands, _fix_compose_stands)
from .canary_pool import (check_role_log_pool_leak, check_canary_pool_drift,
                          check_token_repo_scope, check_canary_trigger,
                          CANARY_ESCALATION_CHECK,
                          check_canary_escalation_template,
                          CANARY_LIVE_CHECK, check_canary_live,
                          _fix_canary_live)
from .canary_sets import CANARY_SETS_CHECK, check_canary_sets
from .branch_freshness import check_branch_freshness
from .artifact_branches import (ARTIFACT_REF_SYNC_CHECK, _origin_artifact_refs,
                                _fix_unsent_closed_refs,
                                check_artifact_ref_sync)
from .unsent import (TASK_BRANCH_SYNC_CHECK, branch_problem,
                     ref_resend_decision, live_lease_tasks,
                     check_task_branch_sync, _fix_unsent_open_refs)
from .lease_alerts import (_LEASE_ALERT_RE, _MERGE_LOCK_ALERT_RE,
                           _lease_alert_live, _merge_lock_alert_live)
from .leases import (_STEP_TERMINAL_ACTIONS, _ORPHAN_ACTION_MARKER,
                     _orphaned_start_step, _reconcile_orphaned_step,
                     _last_start_step, _lease_fail_detail, check_leases,
                     check_merge_lock, check_merge_queue)
from .idle_after_zone import check_idle_after_zone
from .hung_test_watchdog import (_HUNG_TEST_CMD_RE, _ETIME_RE,
                                 _etime_to_seconds, _running_processes,
                                 _process_cwd, _hung_test_run_task_id,
                                 _hung_test_run_task_lease_alive,
                                 _find_hung_test_runs, _HUNG_TEST_ALERT_RE,
                                 _hung_test_run_alert_live,
                                 check_hung_test_runs, _fix_hung_test_runs,
                                 _fix_dead_lease_groups, check_zone_waits)
from .misc_checks import (check_backup_age, check_pending_notes,
                          check_backlog_task_rows, backlog_task_rows_verdict,
                          check_task_counters, gh_env, check_base_branch,
                          check_token_expiry)
from .project_checks import project_entry_checks
from .project_conventions import (PROJECT_CONVENTIONS_CHECK,
                                  check_project_conventions)
from .root_pin import (check_root_pin, fetch_origin_main_sha,
                       unpushed_commits, check_pin_unpushed)
from .main_ci import MAIN_CI_CHECK, check_main_ci
from .stale_cycles import (STALE_CYCLES_CHECK, START_UNDETERMINED,
                           process_start_time, _observation_args,
                           stale_cycles, stale_cycle_lines,
                           check_stale_cycles)
from .ignored_artifacts import _fix_ignored_artifact_files
from .git_hooks import (HOOKS_PATH, HOOK_NAMES, GIT_HOOKS_CHECK,
                        CLONE_HOOKS_CHECK, PROJECT_CLONES_CHECK,
                        check_git_hooks, check_clone_hooks, _fix_git_hooks,
                        _fix_project_clones)
from .observations import check_observations, check_codex_background_hooks
from .model_catalog import (ROLE_MODELS_CHECK, check_models_catalog,
                            check_models_local, check_role_models,
                            fix_models_local)
from .model_tariffs import (FRESHNESS_CHECK, MODEL_CHANGE_CHECK,
                            _tariff_age_days, _resolved_roles,
                            check_model_tariff_freshness,
                            _foreign_model_steps,
                            check_model_tariff_vs_model_change)
from .map_growth import (MAP_SIZE_ACTION, MAP_GROWTH_SOURCE, _FAR_FUTURE_TS,
                         _all_map_size_steps, _map_growth_reference_point,
                         _map_growth_series, _map_growth_message,
                         _map_growth_check, check_map_growth)
from .machine_load import check_machine_load
from .role_nproc import ROLE_NPROC_CHECK, check_role_nproc
from .suite_duration import check_suite_duration
from .suite_cost import check_suite_cost
from .core_reference_volume import check_core_reference_volume
from .worktree_db import WORKTREE_DB_CHECK, check_worktree_db_files
from .cli import all_checks, LABELS, cmd_doctor, cmd_alert_ack
