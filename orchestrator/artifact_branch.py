"""Ссылка документов задачи `refs/artifacts/<id>` в репозитории задачи —
`tasks/<id>/` от `new` до конца жизни задачи (ADR-0021 п.3; до него —
ветка `artifact/<id>`, SPEC T094, требования 7-11). Репозиторий задачи
(`task_repo`) — клон проекта задачи `.artel/projects/<проект>/repo` для
любого проекта, включая артель (ADR-0021 п.1, этап 2); отправка — в
`origin` этого же репозитория. git главной копии пульта ссылки задач не
несёт.

Дерево ссылки — только `tasks/<id>/…`, первый коммит — без родителя;
закрытие задачи — последний коммит RETRO в ту же ссылку
(`orchestrator/snapshot.py`), история документов остаётся достижимой из
головы. Исторические снимки закрытия (коммит без родителя, ADR-0018 п.1)
лежат под тем же именем и читаются тем же `gitcmd.show`.

Запись — плотницкая (`hash-object`/`update-index`/`write-tree`/
`commit-tree`/`update-ref`), не рабочим деревом `config.ROOT`: главная
копия пульта в этот момент может стоять на любой ветке — плотницкая
запись её чекаут не трогает. Временный `GIT_INDEX_FILE` держит операции
независимыми от индекса основной рабочей копии. `update-ref` идёт со
сверкой прежнего значения: две записи одной задачи, начатые от одной
головы, не теряют ни одной правки — проигравшая перечитывает ссылку и
пересобирает коммит поверх новой головы.

Отправка ссылки в `origin` репозитория задачи (ADR-0021 п.3, поправка
25.10.2026): внутри команды пульта, меняющей задачу (тело
`lease.run_locked`, область `deferred_sends`), коммит только запоминает
задачу в наборе недосланных, а ссылка уходит один раз — при выходе из
команды и раньше, в точках досрочной досылки (`send_pending`: сверка и
подтягивание с `origin`, отправка кодовой ветки, коммит закрытия, запуск
агента шага, долгие этапы гейта мержа). Вне команды каждый коммит
отправляется сразу. Отказ — запись журнала, повтор — на следующей
отправке: она отправляет ссылку целиком, вместе с недосланным коммитом.
Ответ сервера (5xx) повторяется сразу, в той же отправке
(`PUSH_SERVER_RETRY_ATTEMPTS`). Гейт мержа и закрытие сверяют ссылку с
`origin` (`origin_sync_refusal`).

Причины отказа отправки (`classify_push_failure`): «нет origin», «сеть»,
«non-fast-forward», «сервер» и «отказ серверной проверки» — хук сервера
отклонил содержимое коммитов (SPEC 01M8WA2G09V3WKKBXRDYHH2FZS); запись
такого отказа несёт текст сервера и совет `PUSH_HOOK_ADVICE`, без
повтора и без опроса `origin`. Два таких отказа подряд останавливают цикл
`auto` (`repeated_hook_refusal`).
"""
import contextlib
import io
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config, docs_batch, fixation, gitcmd, repo_context, store

PASSPORT_REL_TMPL = "tasks/{task_id}/PASSPORT.md"
STEP_NOTE_NAMES = frozenset(
    f"NOTE-{role}.md" for role in
    ("analyst", "spec_auditor", "test_author", "developer", "reviewer"))
CHECKING_ROLES = frozenset(("spec_auditor", "reviewer"))

# Пустое прежнее значение `update-ref`: ссылки ещё нет, и заводит её только
# тот, кто увидел её отсутствие (сверка прежнего значения и для первой
# записи).
_ABSENT_OID = "0" * 40

# Попыток записи со сверкой: проигрыш гонки перечитывает голову и
# пересобирает коммит; отказ, не уходящий за эти попытки, — не гонка,
# а сбой git (вызывающий код получает пустую строку, как и раньше).
_CAS_ATTEMPTS = 5

# Классификация отказа push (SPEC 01M1TQ0X14Y5B3C87WC0Q31PK2, требование 1):
# три причины, которые Оператору нужно различать — «заведение без origin»
# не то же самое действие, что «сеть моргнула», не то же самое, что
# «кто-то коммитил в origin мимо пульта» (инцидент 06.09, SPEC «Контекст»).
PUSH_REASON_NO_ORIGIN = "нет origin"
PUSH_REASON_NETWORK = "сеть"
PUSH_REASON_NON_FAST_FORWARD = "non-fast-forward"
# Ответ сервера (5xx, сбой записи ссылок на стороне хостинга; SPEC
# 01M5K11D3284ZZGRHN39FGQVF2): история не расходилась и сеть дошла —
# совет «свести merge-коммитом» здесь ложный, а повтор через паузу обычно
# проходит.
PUSH_REASON_SERVER = "сервер"
# Хук сервера отклонил содержимое коммитов (SPEC 01M8WA2G09V3WKKBXRDYHH2FZS):
# ни сведение истории, ни повтор той же отправки не помогают — 06.11 задача
# внешнего проекта получила 11 одинаковых отказов за 14 минут.
PUSH_REASON_HOOK = "отказ серверной проверки"
PUSH_HOOK_ADVICE = ("сервер отклонил содержимое коммитов; повтор той же "
                    "отправки не пройдёт — устрани причину, названную "
                    "сервером")

# Повтор отправки при ответе сервера: попыток всего и пауза между ними.
PUSH_SERVER_RETRY_ATTEMPTS = 3
PUSH_SERVER_RETRY_PAUSE_SEC = 5

_LOCAL_REJECT_MARKERS = ("[rejected]", "fetch first", "non-fast-forward")
_SERVER_MARKERS = ("internal server error", "fatal error in commit_refs")
_SERVER_PATTERNS = (
    re.compile(r"http 5\d\d"),
    re.compile(r"returned error: 5\d\d"),
    # `(failed)` — одним словом в конце строки отказа; `(failed to update
    # ref)` и `(failure)` — не ответ сервера (решение Оператора на гейте
    # SPEC 23.10.2026).
    re.compile(r"\[remote rejected\][^\n]*\(failed\)[ \t]*$", re.MULTILINE),
)
# Отказ хука — только текст в скобках строки `[remote rejected]`, который
# оканчивается словами `hook declined`; те же слова в строках `remote:`
# сервера признаком не считаются.
_HOOK_PATTERN = re.compile(
    r"\[remote rejected\][^\n]*\([^()\n]*\bhook declined\)[ \t]*$",
    re.MULTILINE | re.IGNORECASE)
_REMOTE_REJECTED_PAREN = re.compile(
    r"\[remote rejected\][^\n]*\(([^()\n]*)\)[ \t]*$",
    re.MULTILINE | re.IGNORECASE)
_HOOK_TEXT_LIMIT = 500

_PUSH_OK_ACTION = "push артефактной ветки"
_PUSH_FAILED_ACTION = "push артефактной ветки FAILED"


def branch_name(task_id: str) -> str:
    """Полное имя ссылки документов задачи `refs/artifacts/<id>` (ADR-0021
    п.3). Имя функции прежнее: читатели передают его в `gitcmd.show`/
    `ls_tree_files`/`branch_head_sha` как ревизию, и полное имя ссылки
    там принимается так же, как имя ветки."""
    return f"refs/artifacts/{task_id}"


def epic_ref_key(epic_id: str) -> str:
    """Ключ ссылки копии эпика (SPEC 01M5TBFCVFNN95BHH0E9C6KBKB, требование
    10): `branch_name(epic_ref_key(id))` — `refs/artifacts/epic-<id>`. Узлы
    записи и отправки принимают его на месте id задачи."""
    return f"{config.EPIC_REF_NAME_PREFIX}{epic_id}"


def is_epic_ref_key(name: str) -> bool:
    """Имя под `refs/artifacts/` — ссылка эпика, не документы задачи."""
    return name.startswith(config.EPIC_REF_NAME_PREFIX)


def _journal_identity(key: str) -> tuple[str, str | None]:
    """(id записи журнала, target) исхода отправки ссылки `key`: ссылка
    эпика пишется в журнал под id эпика с проектом эпика (требование 12),
    ссылка задачи — под id задачи, target по её строке, как прежде."""
    if not is_epic_ref_key(key):
        return key, None
    epic_id = key[len(config.EPIC_REF_NAME_PREFIX):]
    epic = store.get_epic(store.db(), epic_id) if store.db_usable() else None
    return epic_id, (epic["project"] if epic is not None else None)


# Репозиторий задачи не найден (клона нет): git не спрашивается вовсе.
# `git -C` в каталоге под `config.ROOT` без своего `.git` молча ушёл бы
# вверх и записал ссылку в git пульта.
_NO_REPO = Path("/dev/null/artel-no-project-repo")


def repo_for_target(target: str | None) -> Path:
    """Репозиторий ссылок документов задач target'а (ADR-0021 п.3): клон
    проекта (`repo_context.resolve`) для любого проекта, включая артель —
    особого случая `config.ROOT` нет (SPEC 01M42PENCS26D0656X8FR7DFA7,
    требование 3). Клона нет (или target не читается) — `_NO_REPO`:
    операции ниже отказывают как «git не ответил», ни одна не уходит в git
    пульта."""
    from . import workspace
    if not workspace.area_consistent():
        return _NO_REPO
    ctx = repo_context.resolve(target or config.DEFAULT_TARGET)
    if ctx is None or not (ctx.path / ".git").exists():
        return _NO_REPO
    return ctx.path


def task_repo(task_id: str) -> Path:
    """Репозиторий ссылки документов задачи — по её target из БД. БД нет
    или она непригодна (`store.db_usable`) — нет и строки задачи, target тот
    же, что дал бы `task_target` (артель); БД не заводится ради чтения."""
    if not store.db_usable():
        return repo_for_target(config.DEFAULT_TARGET)
    return repo_for_target(store.task_target(store.db(), task_id))


def _task_project(task_id: str) -> str:
    """Проект задачи для подписи коммита — тем же разрешением, что
    `task_repo`."""
    if not store.db_usable():
        return config.DEFAULT_TARGET
    return store.task_target(store.db(), task_id)


def _git(repo: Path, *args: str):
    if repo == _NO_REPO:
        return None
    return gitcmd.in_repo(repo, *args)


def _head(task_id: str, repo: Path) -> str:
    if repo == _NO_REPO:
        return ""
    return gitcmd.branch_head_sha(branch_name(task_id), repo=repo)


def ref_head(task_id: str) -> str:
    """sha головы ссылки документов в репозитории задачи; пустая строка —
    ссылки нет или git не ответил."""
    return _head(task_id, task_repo(task_id))


# Узел чтения документов задачи (ADR-0021 п.3): читатель называет задачу и
# ревизию (имя ссылки или sha её коммита), узел сам выбирает репозиторий
# задачи — клон её проекта.
NO_REPO_REASON = "репозиторий проекта задачи не найден (клона нет)"


def git(task_id: str, *args: str):
    """Произвольная git-команда в репозитории задачи (`git log` по пути
    ссылки и т.п.); `None` — клона нет, как у заглушек `gitcmd.git`."""
    return _git(task_repo(task_id), *args)


def show(task_id: str, rev: str, rel: str) -> tuple[str | None, str]:
    """`gitcmd.show(rev, rel)` в репозитории задачи."""
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return None, NO_REPO_REASON
    return gitcmd.show(rev, rel, repo=repo)


def show_bytes(task_id: str, rev: str, rel: str) -> tuple[bytes | None, str]:
    """Исходный blob в репозитории выбранной задачи."""
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return None, NO_REPO_REASON
    return gitcmd.show_bytes(rev, rel, repo=repo)


def ls_tree(task_id: str, rev: str, rel_dir: str) -> list[str] | None:
    """`gitcmd.ls_tree_files(rev, rel_dir)` в репозитории задачи; `None` —
    git не ответил или клона нет."""
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return None
    return gitcmd.ls_tree_files(rev, rel_dir, repo=repo)


def rev_sha(task_id: str, rev: str) -> str:
    """`gitcmd.branch_head_sha(rev)` в репозитории задачи."""
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return ""
    return gitcmd.branch_head_sha(rev, repo=repo)


def on_foreign_rev(task_id: str, rev: str) -> bool:
    """`gitcmd.on_foreign_branch(rev)` для репозитория задачи: в клоне
    проекта рабочее дерево пульта не стоит ни на какой его ревизии —
    вопрос сводится к «ревизия есть»."""
    return bool(rev_sha(task_id, rev))


def diff_names(task_id: str, a: str, b: str, *paths: str) -> list[str] | None:
    """`gitcmd.diff_names(a, b, *paths)` в репозитории задачи."""
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return None
    return gitcmd.diff_names(a, b, *paths, repo=repo)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def write_commit(repo: Path, files: dict, message: str, author_name: str,
                 author_email: str, parent: str | None = None,
                 remove: list | None = None) -> str:
    """Коммитит `files` ({путь: текст ИЛИ bytes}) в объектную базу `repo`
    плотницки (используется и `snapshot.publish_and_cleanup` — коммит в
    клоне целевого, не только в `config.ROOT`); `parent`, если задан, —
    дерево-родитель загружается в индекс первым (`read-tree`), так что
    новый коммит несёт и старое содержимое, не только правку `files`
    (дописывание, не перезапись — AC-12). Возвращает sha нового коммита;
    пустая строка — git не ответил на любом шаге.

    Значение `files[rel]` — `str` (обычный артефакт-текст) или `bytes`
    (нетекстовое содержимое, например бинарный файл роли, REVIEW.md T094
    итерация 2, замечание 1: раньше такие файлы терялись при попытке
    прочитать их как UTF-8) — `hash-object` получает байты напрямую в
    обоих случаях, `str` кодируется UTF-8 без потерь для текста.

    `remove` — пути, которые обязаны пропасть из дерева результата, а не
    просто отсутствовать в `files` (SPEC 01M1KT0792125J9ZNJNZJ86E9Q,
    требование 4/AC-6): `update-index --force-remove` поверх дерева,
    загруженного `read-tree parent`, — без него запись, отсутствующая в
    `files`, остаётся в результирующем дереве навсегда (дописывание,
    никогда не удаление). Применяется ПОСЛЕ `files` — вызывающий код не
    имеет права пересекать `files` и `remove` одним и тем же путём.

    Индекс при непустых `files` или `remove` ставится одним
    `update-index -z --index-info` (SPEC 01M8WSW1GDQ83175PH1JEKVTGJ,
    требование 5): родитель — записями `ls-tree -r -z`, не `read-tree`.
    Сбой `ls-tree` родителя — прежняя запись по файлу целиком.
    """
    index_file = repo / f".artel-carpentry-index-{os.getpid()}-{abs(id(files))}"
    env = {**os.environ, "GIT_INDEX_FILE": str(index_file)}
    try:
        if not _stage_index(repo, env, files, parent, remove or []):
            return ""
        tree = gitcmd.carpentry(repo, ["write-tree"], env)
        if tree.returncode != 0:
            return ""
        tree_sha = tree.stdout.strip()
        commit_args = ["commit-tree", tree_sha, "-m", message]
        if parent:
            commit_args += ["-p", parent]
        commit_env = {**env, "GIT_AUTHOR_NAME": author_name,
                      "GIT_AUTHOR_EMAIL": author_email,
                      "GIT_COMMITTER_NAME": author_name,
                      "GIT_COMMITTER_EMAIL": author_email}
        commit = gitcmd.carpentry(repo, commit_args, commit_env)
        if commit.returncode != 0:
            return ""
        return commit.stdout.strip()
    finally:
        try:
            index_file.unlink(missing_ok=True)
        except OSError:
            pass


def _stage_index(repo: Path, env: dict, files: dict, parent: str | None,
                 remove: list) -> bool:
    """Отдельный индекс `env` несёт дерево будущего коммита `write_commit`;
    False — отказ записи."""
    if not files and not remove:
        return not parent or _read_tree(repo, env, parent)
    parent_entries = []
    if parent:
        parent_entries = _parent_entries(repo, env, parent)
        if parent_entries is None:
            return _stage_by_files(repo, env, files, parent, remove)
    # `--index-info`, в отличие от `--cacheinfo`, молча заменяет файл
    # каталогом и наоборот — конфликт отказывает здесь, как отказывал git.
    if docs_batch.file_dir_conflicts(
            [os.fsdecode(path) for _, _, path in parent_entries], list(files)):
        return False
    blob_shas = {}
    for rel, content in files.items():
        blob_shas[rel] = _hash_blob(repo, env, content)
        if not blob_shas[rel]:
            return False
    width = len(next(iter(blob_shas.values()), parent or "")) or 40
    records = [b"%s %s\t%s" % entry for entry in parent_entries]
    records += [b"100644 %s\t%s" % (sha.encode(), os.fsencode(rel))
                for rel, sha in blob_shas.items()]
    records += [b"0 %s\t%s" % (b"0" * width, os.fsencode(rel)) for rel in remove]
    upd = gitcmd.carpentry(repo, ["update-index", "-z", "--index-info"], env,
                           input=b"".join(record + b"\0" for record in records),
                           text=False)
    # Отвергнутый путь (`..` и т.п.) `--index-info` пропускает с
    # предупреждением и кодом 0 — непустой stderr тоже отказ.
    return upd.returncode == 0 and not upd.stderr


def _parent_entries(repo: Path, env: dict, parent: str) -> list | None:
    """[(режим, oid, путь)] байтами — записи дерева `parent` по
    `ls-tree -r -z`; None — git отказал или запись не разобрана."""
    res = gitcmd.carpentry(repo, ["ls-tree", "-r", "-z", parent], env, text=False)
    if res.returncode != 0 or not isinstance(res.stdout, bytes):
        return None
    entries = []
    for record in res.stdout.split(b"\0"):
        if not record:
            continue
        meta, tab, path = record.partition(b"\t")
        fields = meta.split(b" ")
        if not tab or len(fields) != 3:
            return None
        entries.append((fields[0], fields[2], path))
    return entries


def _read_tree(repo: Path, env: dict, parent: str) -> bool:
    return gitcmd.carpentry(repo, ["read-tree", parent], env).returncode == 0


def _hash_blob(repo: Path, env: dict, content) -> str:
    """sha blob `content` (текст — UTF-8, байты — как есть), записанного в
    объектную базу; пустая строка — git не ответил."""
    data = content if isinstance(content, bytes) else content.encode("utf-8")
    blob = gitcmd.carpentry(repo, ["hash-object", "-w", "--stdin"], env,
                            input=data, text=False)
    if blob.returncode != 0:
        return ""
    out = blob.stdout
    return (out.decode() if isinstance(out, bytes) else out or "").strip()


def _stage_by_files(repo: Path, env: dict, files: dict, parent: str | None,
                    remove: list) -> bool:
    """Прежняя постановка индекса: `read-tree` родителя, `--cacheinfo` на
    файл, `--force-remove` на удаление."""
    if parent and not _read_tree(repo, env, parent):
        return False
    for rel, content in files.items():
        blob_sha = _hash_blob(repo, env, content)
        if not blob_sha:
            return False
        upd = gitcmd.carpentry(
            repo, ["update-index", "--add", "--cacheinfo",
                   f"100644,{blob_sha},{rel}"], env)
        if upd.returncode != 0:
            return False
    for rel in remove:
        rm = gitcmd.carpentry(
            repo, ["update-index", "--force-remove", "--", rel], env)
        if rm.returncode != 0:
            return False
    return True


def commit_files(task_id: str, files: dict, message: str,
                 author_name: str = fixation.FIXATION_AUTHOR_NAME,
                 author_email: str = fixation.FIXATION_AUTHOR_EMAIL,
                 remove: list | None = None, target: str | None = None, *,
                 expected_parent: str | None = None, prepared=None) -> str:
    """Единый узел записи документов задачи (ADR-0021 п.3): коммит `files`
    поверх головы `refs/artifacts/<id>` (ссылки нет — первый коммит без
    родителя), `update-ref` со сверкой прежнего значения, затем отправка
    в `origin` (`_send`; внутри команды пульта — досылкой, см. докстринг
    модуля). Ссылка физически живёт в репозитории задачи
    (`task_repo`). Возвращает sha нового коммита; пустая строка — git не
    ответил. `remove` — см. `write_commit`. Проигрыш сверки и отказ
    отправки — см. докстринг модуля. `target` — проект задачи, когда её
    строки в БД ещё нет (`new` пишет первый коммит до строки): иначе
    репозиторий взялся бы по проекту по умолчанию.
    При expected_parent задан prepared(parent, sha): он обязан устойчиво
    сохранить намерение до публикации. Исключение callback прерывает запись
    без update-ref. В этом режиме проигрыш CAS не повторяется на новой голове;
    восстановление использует publish_prepared с сохранённой парой SHA."""
    sha, _outcome = _write(task_id, files, message, author_name, author_email,
                           remove, require_change=False, target=target,
                           expected_parent=expected_parent, prepared=prepared)
    return sha


# Исходы `commit_change`, кроме записанного коммита.
UNCHANGED = "unchanged"
TREE_UNKNOWN = "tree-unknown"
TOKEN_SAMPLE = "token-sample"

# Виды образцов токенов в документах задачи (ADR-0003 п.16, поправка
# 30.11.2026; SPEC 01M8MJX3G4ADTQC6BTMVA157JM): префиксы токенов хостингов и
# поставщиков моделей и `PEM` — заголовок закрытого ключа. Перечень меняется
# только задачей.
TOKEN_SAMPLES = ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_",
                 "glpat-", "sk-ant-", "sk-proj-", "PEM")
TOKEN_SAMPLE_ACTION = "образец токена в документе задачи"

# Не меньше 20 знаков тела подряд: короткий хвост — название вида в тексте,
# не токен.
_TOKEN_BODY = r"[A-Za-z0-9_-]{20}"
_PEM_HEADER = (r"-----BEGIN (?:(?:RSA|EC|DSA|OPENSSH|ENCRYPTED) )?"
               r"PRIVATE KEY-----")
_TOKEN_PATTERNS = tuple(
    (kind, re.compile(_PEM_HEADER if kind == "PEM"
                      else re.escape(kind) + _TOKEN_BODY))
    for kind in TOKEN_SAMPLES)


def token_sample_hits(files: dict) -> list[tuple[str, int, str]]:
    """Находки образцов токенов в значениях `files` ({путь: текст ИЛИ
    bytes}): `(путь, номер строки, вид)` по одной на тройку, по возрастанию.
    Байты, не декодируемые как UTF-8, не проверяются. Ни значение, ни часть
    тела в находку не входят — находку можно писать в журнал."""
    hits = set()
    for path, value in files.items():
        if isinstance(value, bytes):
            try:
                value = value.decode("utf-8")
            except UnicodeDecodeError:
                continue
        for kind, pattern in _TOKEN_PATTERNS:
            for match in pattern.finditer(value):
                hits.add((path, value.count("\n", 0, match.start()) + 1, kind))
    return sorted(hits)


def _journal_token_samples(task_id: str, hits: list,
                           target: str | None) -> None:
    """Записи журнала об отказе записи — по одной на находку, под тем же id
    и проектом, что исход отправки; явный `target` вызова — его проект."""
    journal_id, journal_target = _journal_identity(task_id)
    journal_target = target or journal_target
    where = {"target": journal_target} if journal_target is not None else {}
    conn = store.db()
    for path, line, kind in hits:
        store.journal(conn, journal_id, "orchestrator", TOKEN_SAMPLE_ACTION,
                      f"{path}:{line}: {kind}", **where)


def commit_change(task_id: str, files: dict, message: str,
                  remove: list | None = None) -> tuple[str, str]:
    """`commit_files`, которому коммит без изменений не нужен: (sha, "") —
    записан и меняет дерево; ("", `UNCHANGED`) — дерево совпало с деревом
    головы, ссылка не тронута; ("", `TREE_UNKNOWN`) — деревья не сверены
    (git не ответил), ссылка не тронута; ("", `TOKEN_SAMPLE`) — в наборе
    образец токена (`token_sample_hits`), ничего не записано; ("", "") —
    коммит не записан.
    Сверка идёт ДО `update-ref`: отправленный в `origin` пустой коммит
    назад уже не забрать."""
    return _write(task_id, files, message, fixation.FIXATION_AUTHOR_NAME,
                  fixation.FIXATION_AUTHOR_EMAIL, remove, require_change=True)


def _same_tree(repo: Path, commit_sha: str, parent: str) -> bool | None:
    res = _git(repo, "rev-parse",f"{commit_sha}^{{tree}}", f"{parent}^{{tree}}")
    trees = res.stdout.split() if res is not None and res.returncode == 0 else []
    if len(trees) != 2:
        return None
    return trees[0] == trees[1]


def _write(task_id: str, files: dict, message: str, author_name: str,
           author_email: str, remove: list | None,
           require_change: bool, target: str | None = None, *,
           expected_parent: str | None = None, prepared=None) -> tuple[str, str]:
    # Проверка до первого вызова git: отказанное значение не должно стать
    # даже блобом объектной базы — отправленное в `origin` назад не забрать.
    hits = token_sample_hits(files)
    if hits:
        _journal_token_samples(task_id, hits, target)
        return "", TOKEN_SAMPLE
    answer_path = re.compile(rf"tasks/{re.escape(task_id)}/ANSWER-[0-9]+\.md")
    if any(answer_path.fullmatch(str(Path(path)))
           for path in (*files, *(remove or []))):
        refusal = store.review_answer_write_refusal(task_id)
        if refusal:
            raise SystemExit(refusal)
    ref = branch_name(task_id)
    repo = repo_for_target(target) if target else task_repo(task_id)
    if repo == _NO_REPO:
        return "", ""
    # Коммит ссылки документов — коммит пульта (SPEC
    # 01M5WDB7JY0VJGHVKCABA2QC5T, требования 2-4): автор `commit_author`
    # проекта, соавтор и трейлер — в сообщении.
    project = target or _task_project(task_id)
    author_name, author_email = gitcmd.pult_identity(project, author_name,
                                                     author_email)
    message = gitcmd.pult_message(message, project)
    if expected_parent is not None and (not expected_parent or prepared is None):
        raise ValueError("strict publication requires parent and durable preparation")
    for _ in range(1 if expected_parent is not None else _CAS_ATTEMPTS):
        parent = _head(task_id, repo)
        if expected_parent is not None and parent != expected_parent:
            return "", "parent-changed"
        commit_sha = write_commit(repo, files, message, author_name,
                                  author_email, parent=parent or None,
                                  remove=remove)
        if not commit_sha:
            return "", ""
        if require_change and parent:
            same = _same_tree(repo, commit_sha, parent)
            if same is None:
                return "", TREE_UNKNOWN
            if same:
                return "", UNCHANGED
        answer_paths = [path for path in files if answer_path.fullmatch(str(path))]
        if answer_paths:
            store.prepare_review_answer(task_id, parent, commit_sha, answer_paths)
        if expected_parent is not None:
            prepared(parent, commit_sha)
            return publish_prepared(task_id, parent, commit_sha, target=target), ""
        upd_ref = _git(repo, "update-ref", ref, commit_sha,
                       parent or _ABSENT_OID)
        if upd_ref is None:
            return "", ""
        if upd_ref.returncode == 0:
            if _area_depth:
                _remember_unsent(task_id, repo)
            else:
                _send(task_id, repo)
            return commit_sha, ""
    return "", ""


def publish_prepared(task_id: str, parent: str, commit_sha: str, *,
                     target: str | None = None) -> str:
    """Опубликовать устойчиво сохранённое намерение только от его parent.

    Вызывающий передаёт SHA из собственного журнала подготовки, а не из
    входного документа. Повтор после публикации идемпотентен; чужая голова
    никогда не становится новым родителем.
    """
    repo = repo_for_target(target) if target else task_repo(task_id)
    if repo == _NO_REPO or not parent or not commit_sha:
        return ""
    lineage = _git(repo, "rev-list", "--parents", "-n", "1", commit_sha)
    if (lineage is None or lineage.returncode != 0
            or lineage.stdout.split() != [commit_sha, parent]):
        return ""
    current = _head(task_id, repo)
    if current == parent:
        result = _git(repo, "update-ref", branch_name(task_id), commit_sha, parent)
        if result is None or result.returncode != 0:
            return ""
    elif current != commit_sha:
        return ""
    if _area_depth:
        _remember_unsent(task_id, repo)
    else:
        _send(task_id, repo)
    return commit_sha


def classify_push_failure(stderr: str) -> str:
    """Причина отказа push по `stderr` git; признаки проверяются строго по
    порядку (SPEC 01M5K11D3284ZZGRHN39FGQVF2, требование 1;
    SPEC 01M8WA2G09V3WKKBXRDYHH2FZS, требование 2): локальный
    отказ git (`[rejected]`, `fetch first`, `non-fast-forward`) —
    non-fast-forward; признаки ответа сервера — «сервер»; строка
    `[remote rejected]` с текстом в скобках, оканчивающимся `hook declined`
    (регистр не важен), — «отказ серверной проверки»; прочий `rejected`
    (`[remote rejected] … (failed to update ref)` и т.п.) —
    non-fast-forward, как прежде; остальное — «сеть». Реальный git не
    несёт литерала «non-fast-forward» в этой версии, а несёт
    `[rejected] ... (fetch first)`. «Нет origin» здесь не нужен —
    перехватывается раньше `_attempt_push`."""
    lowered = stderr.lower()
    if any(marker in lowered for marker in _LOCAL_REJECT_MARKERS):
        return PUSH_REASON_NON_FAST_FORWARD
    if (any(marker in lowered for marker in _SERVER_MARKERS)
            or any(p.search(lowered) for p in _SERVER_PATTERNS)):
        return PUSH_REASON_SERVER
    if _HOOK_PATTERN.search(lowered):
        return PUSH_REASON_HOOK
    if "rejected" in lowered:
        return PUSH_REASON_NON_FAST_FORWARD
    return PUSH_REASON_NETWORK


# Прежнее закрытое имя — его зовут существующие тесты.
_classify_push_failure = classify_push_failure


def hook_refusal_text(stderr: str) -> str:
    """Текст сервера из отказа хука: строки `remote:` без префикса и краевых
    пробелов (пустые пропускаются), затем текст в скобках каждой строки
    `[remote rejected]` по порядку; через `; `, не длиннее 500 знаков."""
    parts = []
    for line in stderr.splitlines():
        if line.startswith("remote:"):
            text = line[len("remote:"):].strip()
            if text:
                parts.append(text)
    parts.extend(m.group(1) for m in _REMOTE_REJECTED_PAREN.finditer(stderr))
    return "; ".join(parts)[:_HOOK_TEXT_LIMIT]


def repeated_hook_refusal(rows, since: int) -> str | None:
    """`detail` второго подряд отказа хука среди исходов отправки журнала
    `rows`, если он записан на индексе `since` или позже; иначе `None`.
    Исходы — записи успеха и отказа отправки, прочие записи пропускаются;
    успех или отказ другой причины между двумя отказами хука разрывает
    пару. Текст сервера двух отказов не сравнивается."""
    outcomes = [(index, row) for index, row in enumerate(rows)
                if row["action"] in (_PUSH_OK_ACTION, _PUSH_FAILED_ACTION)]
    if len(outcomes) < 2:
        return None
    last_two = outcomes[-2:]
    if not all(row["action"] == _PUSH_FAILED_ACTION
               and (row["detail"] or "").startswith(PUSH_REASON_HOOK)
               for _index, row in last_two):
        return None
    last_index, last_row = last_two[-1]
    return last_row["detail"] if last_index >= since else None


def _attempt_push(branch: str, repo: Path, *,
                  origin_checked: bool = False) -> tuple[bool, str, str, int]:
    """(успех, причина отказа, stderr git, сделано вызовов `git push`) —
    причина/stderr пустые при успехе. Отсутствие origin проверяется ДО
    попытки реального push (`gitcmd.has_no_remote`) — не по тексту stderr:
    `git push` без настроенного origin отвечает по-разному в зависимости от
    версии git, а отсутствие remote проверяется напрямую и надёжно. `repo` —
    репозиторий задачи (`task_repo`), отправка — в его `origin`.

    `origin_checked` — вызывающий уже убедился, что `origin` с адресом есть
    (`_origin_configured`): тогда и `git remote` не пуст, вторая проверка
    ответа не меняет и только стоит процесса git (SPEC
    01M5QR7KGYZNVWDP5H86S9PY04, требование 1).

    Ответ сервера повторяется той же командой, без силы, до
    `PUSH_SERVER_RETRY_ATTEMPTS` раз всего, с паузой только между
    попытками; иные причины не повторяются."""
    if repo == _NO_REPO or (not origin_checked
                            and gitcmd.has_no_remote(repo)):
        return False, PUSH_REASON_NO_ORIGIN, "", 0
    ref = gitcmd.qualified_ref(branch)
    attempts = 0
    while True:
        attempts += 1
        res = _git(repo, "push", "-q", "origin", f"{ref}:{ref}")
        if res is not None and res.returncode == 0:
            return True, "", "", attempts
        stderr = ((res.stderr or "").strip() if res is not None
                  else "git не ответил")
        reason = classify_push_failure(stderr)
        if (reason != PUSH_REASON_SERVER
                or attempts >= PUSH_SERVER_RETRY_ATTEMPTS):
            return False, reason, stderr, attempts
        time.sleep(PUSH_SERVER_RETRY_PAUSE_SEC)


def journal_push_outcome(task_id: str, branch: str, ok: bool, reason: str,
                         stderr: str, repo: Path, attempts: int = 1) -> None:
    """Запись журнала задачи об исходе push — успех и отказ ОБА (AC-3:
    повторная попытка на следующем автокоммите обязана оставить СВОЮ
    запись про исход, успешный или нет, не молчать так же, как молчал бы
    код до этой задачи). Свежее `store.db()`-соединение — та же цена,
    что уже платят `answer.py`/`amend.py`/`catalog.py` в похожих местах,
    не имеющих под рукой чужого `conn`; циклического импорта не образует
    — `store.py` тянет `artifact_branch` только отложенным импортом
    внутри функции (`store.record_fixation`), не на уровне модуля.
    Исход ссылки эпика — под id эпика (`_journal_identity`)."""
    conn = store.db()
    task_id, target = _journal_identity(task_id)
    where = {"target": target} if target is not None else {}
    if ok:
        retried = f" (попыток {attempts})" if attempts > 1 else ""
        store.journal(conn, task_id, "orchestrator", _PUSH_OK_ACTION,
                      f"push артефактной ветки {branch} — успех{retried}",
                      **where)
        return
    if reason == PUSH_REASON_SERVER:
        store.journal(conn, task_id, "orchestrator", _PUSH_FAILED_ACTION,
                      f"{reason} (попыток {attempts}): {stderr[:300]}",
                      **where)
        return
    if reason == PUSH_REASON_HOOK:
        # Сервер отверг содержимое: sha ссылки и origin совету не нужны —
        # git не зовётся, сеть не опрашивается.
        store.journal(conn, task_id, "orchestrator", _PUSH_FAILED_ACTION,
                      f"{reason}: {hook_refusal_text(stderr)} — "
                      f"{PUSH_HOOK_ADVICE}", **where)
        return
    detail = reason + (f": {stderr[:300]}" if stderr else "")
    if reason == PUSH_REASON_NON_FAST_FORWARD:
        local_sha = gitcmd.branch_head_sha(branch, repo=repo)
        origin_sha = gitcmd.remote_branch_sha(branch, repo=repo)
        detail += (f"; локальный sha {local_sha}, origin sha {origin_sha} "
                  f"— свести merge-коммитом")
    store.journal(conn, task_id, "orchestrator", _PUSH_FAILED_ACTION, detail,
                  **where)


def push(task_id: str) -> bool:
    """Push ссылки документов в origin репозитория задачи — best-effort в смысле
    возврата (SPEC требование 7, AC-8: `False`, не исключение — вызывающий
    код, включая `catalog.cmd_new`, не имеет права из-за отказа push
    отказать в заведении задачи или прервать шаг), но НЕ молчаливый:
    каждый исход, успех и отказ, классифицируется и журналируется (SPEC
    01M1TQ0X14Y5B3C87WC0Q31PK2, требования 1-2). `--force`/`-f`/
    `--force-with-lease` здесь не появляется НИКОГДА, включая
    non-fast-forward (AC-4) — единственный аргумент ветки после `origin`
    в команде push буквальный, без условных путей."""
    branch = branch_name(task_id)
    repo = task_repo(task_id)
    ok, reason, stderr, attempts = _attempt_push(branch, repo)
    journal_push_outcome(task_id, branch, ok, reason, stderr, repo, attempts)
    return ok


def _origin_configured(repo: Path) -> bool:
    """У репозитория задачи есть `origin` с адресом. Нет — отправлять
    некуда (лёгкая песочница без git, пульт без remote): автоматическая
    отправка после коммита молчит, а о пустом remote говорит `doctor`.
    Адрес есть, но недоступен — это отказ отправки, он журналируется."""
    res = _git(repo, "remote", "get-url", "origin")
    return res is not None and res.returncode == 0 and bool(res.stdout.strip())


def _send(task_id: str, repo: Path) -> bool:
    """Отправка ссылки документов в `origin` репозитория задачи: вне
    команды пульта — сразу после коммита; внутри команды — досылкой
    (`send_pending`) при выходе из неё и в точках досрочной досылки; перед
    сверкой с `origin`. Отказ журналируется всегда; успех —
    только когда он что-то сообщает: пришёл после повтора в этом же вызове
    либо досылает после записанного раньше отказа (последний исход
    отправки задачи в журнале — отказ). Запись об успехе на каждой строке
    паспорта засорила бы журнал."""
    if not _origin_configured(repo):
        return False
    ref = branch_name(task_id)
    ok, reason, stderr, attempts = _attempt_push(ref, repo,
                                                 origin_checked=True)
    if not ok or attempts > 1 or _last_send_failed(task_id):
        journal_push_outcome(task_id, ref, ok, reason, stderr, repo, attempts)
    return ok


def _last_send_failed(task_id: str) -> bool:
    # Успешная отправка БД раньше не трогала: непригодную БД ради чтения
    # не заводим (как `task_repo`).
    if not store.db_usable():
        return False
    task_id, _target = _journal_identity(task_id)
    last = store.last_task_step_of(store.db(), task_id,
                                   (_PUSH_OK_ACTION, _PUSH_FAILED_ACTION))
    return last is not None and last["action"] == _PUSH_FAILED_ACTION


# Область отложенной отправки (ADR-0021 п.3, поправка 25.10.2026): глубина
# открытых областей процесса и набор недосланных пар (задача, репозиторий
# записи) в порядке первой записи. Репозиторий — тот, куда легла запись:
# первая запись `new` идёт по `target=` до строки задачи в БД, и досылка по
# БД ушла бы в проект по умолчанию.
_area_depth = 0
_unsent: list[tuple[str, Path]] = []


def _remember_unsent(task_id: str, repo: Path) -> None:
    if (task_id, repo) not in _unsent:
        _unsent.append((task_id, repo))


@contextlib.contextmanager
def deferred_sends():
    """Область отложенной отправки — тело одной команды пульта
    (`lease.run_locked`). Коммиты внутри не отправляются сразу, а при
    выходе из области на любом уровне вложенности досылается весь набор —
    и при исключении тела (`SystemExit` отказа, `KeyboardInterrupt`). Сбой
    досылки при летящем исключении тела его не подменяет: строка в stderr,
    наружу — исключение тела."""
    global _area_depth
    _area_depth += 1
    body_failed = True
    try:
        yield
        body_failed = False
    finally:
        _area_depth -= 1
        _send_pairs(_take_unsent(None, None), quiet=body_failed)


def _take_unsent(task_id: str | None, repo: Path | None) -> list:
    """Пары набора по задаче/репозиторию, убранные из набора до досылки:
    повторной досылки той же пары нет, даже если досылка бросит."""
    taken = [(t, r) for t, r in _unsent
             if (task_id is None or t == task_id)
             and (repo is None or r == repo)]
    for pair in taken:
        _unsent.remove(pair)
    return taken


def _send_pairs(pairs: list, *, quiet: bool) -> int:
    """`_send` по одному разу на пару по порядку; исключение досылки не
    обрывает остальные: при `quiet` — строка в stderr, иначе первое
    поднимается после попытки всех. Возвращает число досылок."""
    first_error = None
    for task_id, repo in pairs:
        try:
            _send(task_id, repo)
        except BaseException as exc:  # noqa: BLE001 — см. докстринг
            if quiet:
                print(f"[{task_id}] досылка {branch_name(task_id)} в origin "
                      f"упала: {exc!r}", file=sys.stderr)
            elif first_error is None:
                first_error = exc
    if first_error is not None:
        raise first_error
    return len(pairs)


def send_pending(task_id: str | None = None, repo: Path | None = None) -> int:
    """Досрочная досылка недосланных коммитов области: задачи `task_id`,
    задач репозитория `repo` или (без аргументов) всего набора. Пустой
    набор — ни одного вызова git и обращения к БД. Возвращает число
    досылок (вызовов `_send`)."""
    pairs = _take_unsent(task_id, repo)
    if not pairs:
        return 0
    return _send_pairs(pairs, quiet=False)


def origin_sync_refusal(task_id: str) -> str | None:
    """None — локальная `refs/artifacts/<id>` совпадает с ней же в
    `origin` (гейт мержа и закрытие могут идти дальше); иначе — текст
    отказа, называющий `origin` и оба sha. Ссылка и `origin` —
    репозитория задачи (`task_repo`): для внешнего проекта — его, не
    пульта.

    Сначала сверка; досылка и повторная сверка — только когда локальная
    ссылка есть и расходится с `origin` (SPEC 01M5QR7KGYZNVWDP5H86S9PY04,
    требование 2): совпадающую ссылку отправлять нечего, а недоступный
    `origin` отказывает первой же сверкой, без попытки `push`; `origin` не
    настроен вовсе — сверять не с чем (об этом говорит `doctor`). Клона внешнего проекта нет — ссылки
    локально нет и сверять нечего (о клоне говорит `doctor`, проверка
    `target-layout`).

    Первым действием — досылка недосланного коммита задачи из области
    команды (`send_pending`); если она была, вторая отправка при
    расхождении не делается: отправок за вызов не больше одной, как
    прежде."""
    sent = send_pending(task_id)
    repo = task_repo(task_id)
    if not _origin_configured(repo):
        return None
    local = _head(task_id, repo)
    remote, reason = gitcmd.remote_ref_state(branch_name(task_id),
                                             repo=repo)
    if not reason and local and local != remote and not sent:
        _send(task_id, repo)
        remote, reason = gitcmd.remote_ref_state(branch_name(task_id),
                                                 repo=repo)
    if reason:
        return (f"отказ: origin не ответил на сверку {branch_name(task_id)} "
                f"— {reason}")
    if local == remote:
        return None
    if not remote:
        return (f"отказ: {branch_name(task_id)} нет в origin (локально "
                f"{local}) — документы задачи не отправлены")
    return (f"отказ: {branch_name(task_id)} расходится с origin — локально "
            f"{local or '(нет)'}, в origin {remote}")


# Подтягивание ссылок документов из `origin` (команда `docs`, ADR-0021
# пп. 3, 13): fetch идёт в приватное пространство, не в `refs/artifacts/*`
# напрямую — локальная ссылка сдвигается только вперёд, сверкой прежнего
# значения, а расхождение с `origin` называется, не перезаписывается
# (локальная ссылка — источник истины живой задачи).
_FETCH_NS = "refs/artel/docs-fetch"

FETCH_BROUGHT = "brought"      # локально не было — заведена
FETCH_UPDATED = "updated"      # локальная отставала — сдвинута вперёд
FETCH_SAME = "same"            # совпадает с origin
FETCH_DIVERGED = "diverged"    # локальная несёт коммиты не из origin
FETCH_ABSENT = "absent"        # в origin ссылки нет
FETCH_FAILED = "failed"        # origin не ответил / git отказал


def _sync_local_ref(repo: Path, task_id: str, local: str,
                    fetched: str) -> tuple[str, str]:
    """(исход, пояснение) сдвига локальной ссылки на `fetched` из `origin`:
    только вперёд (локальная — предок `fetched`) и со сверкой прежнего
    значения `local` ("" — ссылки нет)."""
    ref = branch_name(task_id)
    if local == fetched:
        return FETCH_SAME, ""
    if local:
        res = _git(repo, "merge-base", "--is-ancestor", local, fetched)
        if res is None or res.returncode != 0:
            return FETCH_DIVERGED, (f"локальная {ref} {local[:12]} расходится "
                                    f"с origin {fetched[:12]} — не "
                                    f"перезаписана")
    upd = _git(repo, "update-ref", ref, fetched, local or _ABSENT_OID)
    if upd is None or upd.returncode != 0:
        reason = (upd.stderr or "").strip()[:200] if upd is not None else ""
        return FETCH_FAILED, (f"{ref}: update-ref на голову origin "
                              f"{fetched[:12]} не удался"
                              + (f" — {reason}" if reason else ""))
    return (FETCH_UPDATED if local else FETCH_BROUGHT), ""


def _drop_fetch_refs(repo: Path, refs: list[str]) -> None:
    """Убирает приватные ссылки подтягивания одним `update-ref --stdin`."""
    if not refs or repo == _NO_REPO:
        return
    data = "".join(f"delete {ref}\n" for ref in refs).encode("utf-8")
    gitcmd.carpentry(repo, ["update-ref", "--stdin"], dict(os.environ),
                     input=data, text=False)


def fetch_from_origin(task_id: str) -> tuple[str, str]:
    """Подтягивает `refs/artifacts/<id>` из `origin` репозитория задачи
    (`task_repo`): (исход `FETCH_*`, пояснение). Локальная ссылка
    сдвигается только вперёд; локальная с коммитами не из `origin` —
    `FETCH_DIVERGED`, не тронута. Ссылки в `origin` нет — `FETCH_ABSENT`
    (отличается от «origin не ответил» второй сверкой `ls-remote`, только
    когда fetch отказал). Недосланный коммит задачи из области команды
    досылается до `git fetch` — своя голова не даёт `FETCH_DIVERGED`."""
    send_pending(task_id)
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return FETCH_FAILED, NO_REPO_REASON
    if not _origin_configured(repo):
        return FETCH_FAILED, "origin репозитория задачи не настроен"
    ref = branch_name(task_id)
    tmp = f"{_FETCH_NS}/{os.getpid()}/{task_id}"
    try:
        res = _git(repo, "fetch", "-q", "--no-tags", "origin", f"+{ref}:{tmp}")
        if res is None or res.returncode != 0:
            remote, reason = gitcmd.remote_ref_state(ref, repo=repo)
            if reason:
                return FETCH_FAILED, f"origin не ответил — {reason}"
            if not remote:
                return FETCH_ABSENT, f"{ref} нет в origin"
            stderr = (res.stderr or "").strip()[:200] if res is not None else ""
            return FETCH_FAILED, f"fetch {ref} из origin не удался — {stderr}"
        fetched = gitcmd.branch_head_sha(tmp, repo=repo)
        if not fetched:
            return FETCH_FAILED, f"голова {ref} из origin не прочитана"
        return _sync_local_ref(repo, task_id, _head(task_id, repo), fetched)
    finally:
        _drop_fetch_refs(repo, [tmp])


def _refs_with_prefix(repo: Path, prefix: str) -> dict | None:
    """{полное имя ссылки: sha} под `prefix`; `None` — git не ответил."""
    res = _git(repo, "for-each-ref", "--format=%(refname) %(objectname)",
               prefix)
    if res is None or res.returncode != 0:
        return None
    refs = {}
    for line in res.stdout.splitlines():
        name, _, sha = line.partition(" ")
        if name and sha:
            refs[name] = sha.strip()
    return refs


def fetch_all_from_origin(repo: Path) -> tuple[dict | None, str]:
    """Подтягивает все `refs/artifacts/*` из `origin` репозитория `repo`
    ОДНИМ `git fetch`: ({id: (исход `FETCH_*`, пояснение)}, "") либо
    (None, причина) — fetch или чтение ссылок не удались. Правило сдвига —
    то же, что у `fetch_from_origin`; досылка до `git fetch` — задач этого
    репозитория.

    Ссылки эпиков `refs/artifacts/epic-<id>` (SPEC
    01M5TBFCVFNN95BHH0E9C6KBKB, требования 14-15) сдвигаются тем же
    правилом, но в исходы не входят: исходы — по задачам, и потребители
    (`docs`, заведение клона) ищут и печатают по ним задачи."""
    send_pending(repo=repo)
    ns = f"{_FETCH_NS}/{os.getpid()}"
    res = _git(repo, "fetch", "-q", "--no-tags", "origin",
               f"+refs/artifacts/*:{ns}/*")
    fetched = _refs_with_prefix(repo, f"{ns}/") or {}
    try:
        if res is None or res.returncode != 0:
            stderr = (res.stderr or "").strip()[:200] if res is not None else ""
            return None, f"fetch из origin не удался — {stderr or 'git не ответил'}"
        local = _refs_with_prefix(repo, "refs/artifacts/")
        if local is None:
            return None, "локальные refs/artifacts/* не прочитаны"
        outcomes = {}
        for tmp, sha in sorted(fetched.items()):
            task_id = tmp[len(ns) + 1:]
            outcome = _sync_local_ref(
                repo, task_id, local.get(branch_name(task_id), ""), sha)
            if not is_epic_ref_key(task_id):
                outcomes[task_id] = outcome
        return outcomes, ""
    finally:
        _drop_fetch_refs(repo, list(fetched))


def docs_root(target: str | None) -> Path:
    """Корень выкладки документов проекта `.artel/projects/<проект>/` —
    каталог документов задачи лежит под ним по пути ссылки `tasks/<id>/`
    (ADR-0021 пп. 2, 12; для артели тоже, до этапа 2). Вне рабочей копии
    кода: роль получает его на запись флагом `--add-dir`, а защищают его
    гейты пульта, не права доступа (ADR-0021 п.7)."""
    return config.PROJECTS / (target or config.DEFAULT_TARGET)


def docs_dir(task_id: str, target: str | None) -> Path:
    """Каталог документов задачи `.artel/projects/<проект>/tasks/<id>/`."""
    return docs_root(target) / "tasks" / task_id


def read_tree(task_id: str) -> dict:
    """{путь: текст} всех файлов `tasks/<id>/` артефактной ветки задачи;
    пустой словарь — ветки нет или каталог в ней пуст."""
    branch = branch_name(task_id)
    repo = task_repo(task_id)
    if repo == _NO_REPO:
        return {}
    # Голова разрешается один раз, дальше всё читается по её sha: сдвиг
    # ссылки посреди чтения не собирает словарь из двух коммитов (SPEC
    # 01M5R45M0FQB2WVRHYBRF81JM6, требование 1).
    head = _head(task_id, repo)
    entries = _tree_entries(repo, head, f"tasks/{task_id}") if head else None
    if entries is None:
        return _read_tree_by_files(branch, task_id, repo)
    blobs = _cat_blobs(repo, [oid for kind, oid, rel in entries
                              if kind == "blob" and not rel.startswith('"')])
    files = {}
    for kind, oid, rel in entries:
        if kind == "blob" and not rel.startswith('"') and oid in blobs:
            text = _blob_text(blobs[oid])
        else:
            # Подмодуль, путь в кавычках, `missing`, отказ `cat-file` —
            # прежнее чтение файла, только по sha головы.
            text, _ = gitcmd.show(head, rel, repo=repo)
        if text is not None:
            files[rel] = text
    return files


# `<режим> SP <тип> SP <oid> TAB <путь>` — строка `git ls-tree` без `-z`/`-l`.
_LS_TREE_LINE = re.compile(r"([0-7]{6}) ([a-z]+) ([0-9a-f]{40}|[0-9a-f]{64})\t(.+)")


def _read_tree_by_files(branch: str, task_id: str, repo: Path) -> dict:
    """Прежнее чтение по файлам: `ls_tree_files` и `show` по имени ссылки —
    его подменяют лёгкие песочницы, читающие диск."""
    paths = gitcmd.ls_tree_files(branch, f"tasks/{task_id}", repo=repo) or []
    files = {}
    for rel in paths:
        text, _ = gitcmd.show(branch, rel, repo=repo)
        if text is not None:
            files[rel] = text
    return files


def _tree_entries(repo: Path, sha: str, rel_dir: str) -> list | None:
    """[(тип, oid, путь)] записей `rel_dir` дерева коммита `sha` в порядке
    `ls-tree`; None — git отказал или строка не разобрана."""
    res = _git(repo, "ls-tree", "-r", sha, "--", rel_dir)
    if res is None or res.returncode != 0:
        return None
    entries = []
    for line in res.stdout.splitlines():
        if not line:
            continue
        match = _LS_TREE_LINE.fullmatch(line)
        if match is None:
            return None
        entries.append((match.group(2), match.group(3), match.group(4)))
    return entries


def _cat_blobs(repo: Path, oids: list) -> dict:
    """{oid: байты} одним `git cat-file --batch` через `gitcmd.carpentry`
    (точка подмены записи 33 docs/invariants.md). Ответ `missing`, отказ
    процесса и всё после оборванного или неразобранного места в словарь не
    попадают — эти пути дочитывает `show`."""
    if not oids:
        return {}
    try:
        res = gitcmd.carpentry(repo, ["cat-file", "--batch"], dict(os.environ),
                               input="".join(f"{oid}\n" for oid in oids).encode(),
                               text=False)
    except OSError:
        return {}
    if res.returncode != 0 or not isinstance(res.stdout, bytes):
        return {}
    out, pos, blobs = res.stdout, 0, {}
    for oid in oids:
        end = out.find(b"\n", pos)
        if end < 0:
            break
        header = out[pos:end].decode("ascii", "replace").split()
        pos = end + 1
        if header == [oid, "missing"]:
            continue
        if (len(header) != 3 or header[0] != oid or header[1] != "blob"
                or not header[2].isdigit()):
            break
        size = int(header[2])
        if out[pos + size:pos + size + 1] != b"\n":
            break
        blobs[oid] = out[pos:pos + size]
        pos += size + 1
    return blobs


def read_files(task_id: str, rev: str, paths: list) -> dict:
    """{путь: текст} файлов `paths` ревизии `rev` (sha коммита) ссылки
    документов задачи; `None` — документ не прочитан ни пакетом, ни
    запасным `gitcmd.show`, либо blob не расшифровался (SPEC
    01M8WSW1GDQ83175PH1JEKVTGJ, требования 2-3)."""
    return _read_files(task_repo(task_id), rev, paths)


def _read_files(repo: Path, rev: str, paths: list, *,
                raw_paths: tuple[str, ...] = ()) -> dict:
    """Содержимое — одним `git cat-file --batch` на `<rev>:<путь>` через
    `gitcmd.carpentry`; путь без blob в ответе пакета (`missing`,
    подмодуль, путь в кавычках, отказ) дочитывает прежний `gitcmd.show` —
    его подменяют лёгкие песочницы. `raw_paths` сохраняет исходные байты
    и в пакете, и в запасном чтении; остальные пути возвращают текст."""
    if repo == _NO_REPO:
        return {rel: None for rel in paths}
    batched = [rel for rel in paths if not rel.startswith('"')]
    blobs = dict(zip(batched, _cat_paths(repo, rev, batched)))
    files = {}
    for rel in paths:
        data = blobs.get(rel)
        if rel in raw_paths:
            if data is None:
                data, _ = gitcmd.show_bytes(rev, rel, repo=repo)
            # Сохраняем прежний отказ выкладки нечитаемого документа.
            files[rel] = (data if data is not None and _blob_text(data) is not None
                          else None)
        elif data is not None:
            files[rel] = _blob_text(data)
        else:
            files[rel], _ = gitcmd.show(rev, rel, repo=repo)
    return files


def _cat_paths(repo: Path, rev: str, paths: list) -> list:
    """Байты blob `<rev>:<путь>` по порядку `paths`; `None` — пакет не дал
    содержимого blob."""
    if not paths:
        return []
    try:
        res = gitcmd.carpentry(repo, ["cat-file", "--batch"], dict(os.environ),
                               input=b"".join(os.fsencode(f"{rev}:{rel}\n")
                                              for rel in paths),
                               text=False)
    except OSError:
        return [None] * len(paths)
    if res.returncode != 0 or not isinstance(res.stdout, bytes):
        return [None] * len(paths)
    return docs_batch.batch_blobs(res.stdout, len(paths))


def _blob_text(data: bytes) -> str | None:
    """Текст blob так же, как его отдал бы `gitcmd.show` (`text=True`):
    кодировка локали строго, универсальные переводы строк; не
    декодируется — None, файл выпадает."""
    try:
        text = data.decode(io.TextIOWrapper(io.BytesIO()).encoding)
    except UnicodeDecodeError:
        return None
    return text.replace("\r\n", "\n").replace("\r", "\n")


def restrict_materialized_notes(task_id: str, dest_root: Path, role: str | None
                                ) -> None:
    """Убирает чужие записки первого уровня даже после неудачной выкладки.

    Не меняет ссылку документов. Ошибка удаления или проверки состава
    останавливает подготовку роли через существующий OSError-путь runner.
    """
    if role not in CHECKING_ROLES:
        return
    task_dir = dest_root / "tasks" / task_id
    for name in STEP_NOTE_NAMES - {f"NOTE-{role}.md"}:
        path = task_dir / name
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        path.unlink()
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        raise OSError(f"чужая записка осталась в выкладке: {path}")


def materialize_task_dir(task_id: str, dest_root: Path,
                         role: str | None = None) -> str:
    """Материализует `tasks/<id>/` каталога `dest_root` из ГОЛОВЫ
    артефактной ветки (SPEC 01M1NKTF173WV5CPDZ1C3WW69K, AC-1): файлы
    ветки перезаписываются на диск как есть, файл на диске, отсутствующий
    в ветке (в том числе осевший от прерванного предыдущего шага),
    убирается. Тот же приём, что `acceptance.materialize_from_branch`
    (git-чтение через `gitcmd.ls_tree_files`/`show`), но пишет НА МЕСТЕ,
    не во временный каталог, и удаляет лишнее — здесь диск обязан стать
    зеркалом ветки, а не просто получить недостающее.

    Ветки нет, или git не ответил на любой из шагов — тихая деградация
    (AC-2): диск не трогается вовсе, возвращается пустая строка. Голова
    ветки читается ОДИН раз в начале (`gitcmd.branch_head_sha`) и дальше
    используется как ревизия для `ls_tree_files` и чтения содержимого
    (`read_files`: один пакет `cat-file`, запасной `show` по файлу) —
    атомарный снимок, не гоняющаяся за движущимся именем ветки между
    вызовами.

    Для проверяющих ролей чужие записки первого уровня убираются до
    возврата вызывающему; одноимённые файлы в подкаталогах остаются.

    Возвращает sha использованной головы — конфликт-гвард автокоммита
    (`checkpoint._commit_external_step_artifacts`, AC-6/AC-7) хранит его
    как baseline, с которым потом сверяет диск и текущую голову ветки.

    `dest_root` шага роли — корень выкладки документов (`docs_root`), не
    рабочая копия кода (ADR-0021, этап 1).
    """
    repo = task_repo(task_id)
    head = _head(task_id, repo)
    if not head:
        restrict_materialized_notes(task_id, dest_root, role)
        return ""
    prefix = f"tasks/{task_id}/"
    paths = gitcmd.ls_tree_files(head, prefix.rstrip("/"), repo=repo)
    if paths is None:
        restrict_materialized_notes(task_id, dest_root, role)
        return ""
    paths = [rel for rel in paths if rel.startswith(prefix)]
    texts = _read_files(repo, head, paths, raw_paths=(prefix + "SPEC.md",))
    wanted = {}
    for rel in paths:
        text = texts[rel]
        if text is not None:
            wanted[rel] = text
        elif role in CHECKING_ROLES:
            raise OSError(f"документ ссылки не прочитан: {rel}")
    task_dir = dest_root / "tasks" / task_id
    if task_dir.is_dir():
        for path in sorted(task_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(dest_root).as_posix()
            if rel not in wanted:
                path.unlink()
    for rel, text in wanted.items():
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            dest.write_bytes(text)
        else:
            dest.write_text(text, encoding="utf-8")
    restrict_materialized_notes(task_id, dest_root, role)
    return head


def append_passport_line(task_id: str, state: str, actor: str) -> None:
    """Дописывает строку паспорта живой задачи (SPEC требование 11,
    AC-12) в артефактную ветку — состояние, момент перехода
    (`_now()`, тот же формат, что `store.now()`), актор. Читает текущее
    содержимое файла ветко-корректно (`gitcmd.show`) и коммитит
    НАКОПЛЕННЫЙ текст — предыдущие строки не теряются (дописывание, не
    перезапись)."""
    rel = PASSPORT_REL_TMPL.format(task_id=task_id)
    repo = task_repo(task_id)
    existing = None
    if repo != _NO_REPO:
        existing, _ = gitcmd.show(branch_name(task_id), rel, repo=repo)
    prior = existing if existing is not None else "# Паспорт живой задачи\n\n"
    line = f"{_now()}  {state}  actor={actor}\n"
    commit_files(task_id, {rel: prior + line},
                f"{task_id}: паспорт — {state}")
