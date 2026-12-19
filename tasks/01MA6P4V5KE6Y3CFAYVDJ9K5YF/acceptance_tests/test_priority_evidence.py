"""Разовое свидетельство дополнительных опытов разработчика.

Группа: разовый
Красен до реализации: PLAN и свидетельство опытов на коде реализации ещё не предоставлены.

AC-5 заказывает свидетельство, а не третий постоянный сценарий. Проверка
читает PLAN и его приложения из ссылки документов. Названия опытов — из
таблицы AC-5; оформление и имена приложений свободные. Проверяются
доступность сценария, полнота перечисления опытов и обязательных сведений,
а также соответствие записанного SHA проверяемому notes.py. Достоверность
самих наблюдений оценивается по приложенному выводу и сценарию на ревью.
"""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, CODE_ROOT, TASK_ID


EXPERIMENTS = (
    "Конкурентное достижение цели, обычный вызов",
    "Конкурентное достижение цели, очередь",
    "Пустой пакет",
    "Зависимый повтор и отказ отправки",
    "Порядок без конфликта",
    "Исчезновение равенства после конфликта",
    "Неудачный fetch",
    "Отказ checkout после успешного fetch, оба пути",
    "Сохранённые предохранители",
)


def referenced_documents(text):
    """Локальные имена приложений в ссылках, коде и обычном тексте."""
    names = re.findall(r"[\w./-]+\.(?:md|txt|json|py|sh)\b", text)
    for name in names:
        prefix = f"tasks/{TASK_ID}/"
        if name.startswith(prefix):
            name = name[len(prefix):]
        if not name.startswith(("/", "../")):
            yield name


def code_at(sha):
    """Читает только код названного коммита, не артефакты с диска."""
    proc = subprocess.Popen(
        ["git", "show", f"{sha}:orchestrator/notes.py"], cwd=CODE_ROOT,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        start_new_session=True,
    )
    try:
        stdout, _stderr = proc.communicate(timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise AssertionError("git show кода свидетельства превысил 15 секунд")
    return stdout if proc.returncode == 0 else None


def test_ac5_additional_experiments_have_reproducible_branch_evidence():
    """PLAN ведёт к сценарию и свидетельству всех дополнительных опытов.

    Проверяем SHA кода, воспроизводимость и наличие обязательных измерений,
    не принимая предварительный опыт аналитика за опыт реализации.
    Ловит мутацию: пропущен опыт исчезновения равенства/отказа checkout,
    потеряно приложение либо предъявлено свидетельство другого notes.py.
    """
    plan = artifact_text("PLAN.md")
    assert plan, "AC-5: PLAN со свидетельством опытов ещё не предоставлен"
    documents = {"PLAN.md": plan}
    todo = list(referenced_documents(plan))
    visited = {"PLAN.md", "SPEC.md", "TZ.md", "SPEC-AUDIT.md"}
    while todo:
        name = todo.pop()
        if name in visited or name.startswith("NOTE-"):
            continue
        visited.add(name)
        content = artifact_text(name)
        if content is not None:
            documents[name] = content
            # Исходный сценарий не служит источником адресов свидетельства.
            if not name.endswith((".py", ".sh")):
                todo.extend(referenced_documents(content))
    witness = "\n".join(text for name, text in documents.items()
                        if not name.endswith((".py", ".sh")))
    normalized = " ".join(witness.lower().split())
    for experiment in EXPERIMENTS:
        assert " ".join(experiment.lower().split()) in normalized, (
            f"AC-5: в свидетельстве не назван опыт «{experiment}» из таблицы SPEC"
        )
    # Сценарий допускается приложением или блоком Python в документе.
    scripts = [text for name, text in documents.items() if name.endswith((".py", ".sh"))]
    scripts += re.findall(r"```(?:python|py|bash|sh|shell)\s*\n(.*?)```", witness, re.S)
    assert any("note" in source and "--flush" in source
               and "--set-priority" in source for source in scripts), (
        "AC-5: воспроизводящий сценарий недоступен в документах задачи"
    )
    assert re.search(r"(?:python3?\s|plank-run\s|bash\s|sh\s)", witness), "AC-5: нет команды воспроизведения"
    # Это обязательные виды сведений AC-5, не схема/имена полей отчёта.
    for description, pattern in [
        ("фиксированные входы", r"вход|input"),
        ("исход опыта", r"исход|результат|outcome|result"),
        ("вывод команды", r"вывод|stdout|output"),
        ("файлы до", r"до|before"),
        ("файлы после", r"после|after"),
        ("история с авторством", r"автор|author"),
        ("история", r"истори|history|git log"),
        ("очередь", r"очеред|pending|held"),
        ("журнал", r"журнал|journal"),
    ]:
        assert re.search(pattern, witness, re.I), f"AC-5: не записаны {description}"
    for operation in ("commit", "push", "fetch"):
        assert any(operation in line.lower() and re.search(r"\d", line)
                   for line in witness.splitlines()), f"AC-5: нет числа попыток {operation}"
    shas = set(re.findall(r"\b[0-9a-f]{40}\b", witness))
    assert shas, "AC-5: SHA проверенного кода не записан"
    current = (Path(CODE_ROOT) / "orchestrator/notes.py").read_text(encoding="utf-8")
    assert any(code_at(sha) == current for sha in shas), (
        "AC-5: ни один записанный SHA не соответствует проверяемому notes.py"
    )
