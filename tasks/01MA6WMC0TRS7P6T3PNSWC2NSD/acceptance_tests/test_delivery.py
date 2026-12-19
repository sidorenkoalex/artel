"""Комплектность сохранённой документальной поставки AC-5.

Группа: разовый
Красен до реализации: в ветке нет прямой правки регламента и сохранённого PLAN с двумя приложениями.

Проверяется версия PLAN, доставленная помощником пульта, и код HEAD.
Применимость не означает исполнения будущего результата слияния.
Смысл документации и свидетельства независимой приёмки остаются AC-1–AC-4.
"""

import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile

from orchestrator import yamlmini
from scripts import guard

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE, apply_check, artifact_text, branch_diff


# AC-1: manual — смысл пяти сведений, проверяемость основания и сохранение оценки целостности требуют вердикта Оператора по применённому тексту; программной поверхности нет.
# AC-2: manual — независимое смысловое сопоставление двух инструкций на пяти контрольных входах требует вердикта Оператора с адресами и результатами; поиск слов его не заменяет.
# AC-3: manual — Оператор подтверждает источник фактического лока и соответствующий код, отдельно проверяет модель; эти недоставленные сведения роль не восстанавливает, одна модель критерия не закрывает.
# AC-4: manual — согласование нового текста с ограничениями С3.1 требует смыслового сравнения Оператором на указанной версии кода; программной поверхности нет.


def _git(directory, *args):
    """Ограниченный вызов git; при зависании снимается группа процессов."""
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    with subprocess.Popen(
        ["git", "-C", str(directory), *args], env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        encoding="utf-8", start_new_session=True,
    ) as process:
        try:
            output, error = process.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise AssertionError(f"git {args}: превышен предел 15 секунд")
        assert process.returncode == 0, f"git {args}: {error}"
        return output


def _file_diffs(diff):
    """Разделяет git-diff по фактическим путям, не по описанию приложения."""
    matches = list(re.finditer(r"^diff --git a/(\S+) b/(\S+)\s*$", diff, re.M))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(diff)
        yield match.group(2), diff[match.end():end]


def _has_text_change(diff):
    return any(line.startswith(("+", "-"))
               and not line.startswith(("+++", "---"))
               for line in diff.splitlines()) and "@@ " in diff


def _required_sections(text):
    """Секции формы; явно необязательные секции не становятся обязательными.

    В исходном шаблоне «Риски» и «Предложения системе» явно необязательны.
    Новая секция без такого обозначения меняет обязательную форму шаблона.
    Заголовки внутри примеров кода не являются секциями формы.
    """
    sections = {}
    current = None
    fence = None
    for line in text.splitlines():
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence:
            continue
        heading = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if heading:
            current = heading.group(1)
            sections[current] = []
        elif current:
            sections[current].append(line)
    required = set()
    for title, lines in sections.items():
        first = next((line.strip() for line in lines if line.strip()), "")
        # Только явное обозначение секции, не упоминание необязательных
        # фактов или полей где-то в её содержимом.
        optional = re.search(
            r"(?:^<?|[.(]\s*)(?:необязательно|опционально)\b",
            first, re.I,
        ) or re.search(r"\((?:необязатель\w*|опциональ\w*)\)", title, re.I)
        if not optional:
            required.add(title)
    return required


def test_ac5_saved_delivery_contains_applicable_appendices_and_preserves_plan_form():
    """Сохранённые приложения проверяются вместе с прямой правкой регламента.

    Ловит мутацию: удаление любого приложения или прямая правка без PLAN
    дают отказ; неприменимый diff не принимается за поставку. Изменение
    frontmatter или добавление обязательной секции в приложении шаблона
    обнаруживается на восстановленном тексте, даже если файл ветки прежний.
    """
    direct = [diff for path, diff in _file_diffs(branch_diff())
              if path == "docs/operator-gates.md"]
    assert any(_has_text_change(diff) for diff in direct), (
        "В сохранённой кодовой ветке нет текстовой правки docs/operator-gates.md")

    plan = artifact_text("PLAN.md")
    assert plan and plan.strip(), "Нет непустого сохранённого PLAN.md"
    appendices, errors = guard.plan_appendices(plan)
    assert not errors, "Ошибки приложений PLAN: " + "; ".join(errors)
    assert appendices, "Сохранённый PLAN не содержит приложений"
    required = {"templates/PLAN.md", "skills/review-checklist.md"}
    changed = {path for appendix in appendices
               for path, diff in _file_diffs(appendix.diff) if _has_text_change(diff)}
    assert required <= changed, f"Нет непустых приложений: {sorted(required - changed)}"

    pending = ""
    for number, appendix in enumerate(appendices, 1):
        candidate = pending + appendix.diff
        failure = apply_check(candidate)
        if not failure:
            pending = candidate
        else:
            reverse_failure = apply_check(appendix.diff, reverse=True)
            assert not reverse_failure, (
                f"Приложение {number} неприменимо: {failure}; "
                f"обратная проверка: {reverse_failure}")

    assert DIFF_BASE, "База кодовой ветки не определена"
    baseline = _git(CODE_ROOT, "show", f"{DIFF_BASE}:templates/PLAN.md")
    with tempfile.TemporaryDirectory(prefix="delivery-form-") as directory:
        tree = Path(directory)
        _git(tree, "init", "--quiet")
        for path in {path for appendix in appendices for path in appendix.paths}:
            target = tree / path
            assert target.resolve().is_relative_to(tree.resolve()), path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(_git(CODE_ROOT, "show", f"HEAD:{path}"), encoding="utf-8")
        if pending:
            patch = tree / "delivery.diff"
            patch.write_text(pending, encoding="utf-8")
            _git(tree, "apply", str(patch))
        delivered = (tree / "templates/PLAN.md").read_text(encoding="utf-8")

    original_meta = yamlmini.frontmatter(baseline)
    delivered_meta = yamlmini.frontmatter(delivered)
    assert original_meta and delivered_meta, "Шаблон потерял frontmatter"
    assert delivered_meta == original_meta, "Приложение меняет frontmatter-формат шаблона"
    assert _required_sections(delivered) == _required_sections(baseline), (
        "Приложение меняет набор обязательных секций шаблона PLAN")
