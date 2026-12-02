# NOTE spec_auditor (аудит 4, spec_sha c610b27b)

## Выяснено
- Третье решение гейта (1–3) отражено в SPEC: треб. 6 (строки «оставлен — есть .git» не отменяют «нечего убирать»), треб. 5/AC-5 (ссылка в .artel/runners), преамбула AC (безопасная форма temp_root() != tempfile.gettempdir()).
- Факты сверены на a2ee7b28: prune.py :297/:306 (_print_report; пары «оставлено» abolished_left/worktrees_left СЕЙЧАС подавляют «нечего убирать» — новые строки .git не должны), :101 _newest_mtime; sandbox :623 _SYSTEM_TEMP, :626/:655/:1644/:1947; projects :1050/:1060; artel.py:713; fsm_merge_gate:268; acceptance :93/:398/:466/:741 (все с префиксом artel-pycache-, файлы префикса пишутся заново — свежий mtime, _copy_into :566); место шаблонов pycache-templates-<uid> под префикс не попадает.
- cmd_prune в тестах: TmpRootTest/InitializedTmpRootTest/RealGitSandbox (вкл. tests/test_pin_prune_orphan_guards.py:86) — после изоляции не ломаются; _backup_copy тестами напрямую не зовётся.

## Где остановился
SPEC-AUDIT.md: verdict pass, status ready.

## Не сработало
- sed/awk с cd в Bash требуют подтверждения — читать через Read.

## Чего не хватило
—
