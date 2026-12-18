"""Сборка настоящей миссии с временной строкой задачи и дублёрами источников."""
from types import SimpleNamespace

from orchestrator import brief, knowledge_cards, project_profile, role_prompt, store


def mission(monkeypatch, task_id, *, artel=True, directory="tests", has_dir=False,
            with_profile=True):
    target = "artel" if artel else "external-demo"
    template = "<dir>/test_<id>_<name>.py" if has_dir else "test_<id>_<name>.py"
    profile = (project_profile.Profile(
        command=("python3", "-m", "pytest"), long_lived_dir=directory,
        long_lived_name="test_<id>_<name>.py", weakening_scope=(),
        mutation_claim_scope=(),
        long_lived_template=f"{directory}/{template}" if has_dir else "")
        if with_profile else None)
    # Это источники данных; сам long_lived_author_note не подменяется.
    monkeypatch.setattr(brief, "is_artel_task", lambda *_: artel)
    monkeypatch.setattr(store, "task_target", lambda *_: target)
    monkeypatch.setattr(project_profile, "for_task_target", lambda *_:
                        project_profile.Decision(target=target, profile=profile))
    monkeypatch.setattr(project_profile, "plank_rule", lambda *_:
                        SimpleNamespace(labelled_components=lambda: ()))
    monkeypatch.setattr(brief, "test_author_answer_component", lambda *_: None)
    monkeypatch.setattr(brief, "step_notes_block", lambda *_: "")
    monkeypatch.setattr(knowledge_cards, "hint_line", lambda *_: ("карточки: нет", None))
    branch = f"task/{task_id.lower()}-mission"
    row = dict(id=task_id, branch=branch, state="tests_writing", target=target,
               title="Временная задача", reviewed_iter=0)
    text, _, _ = role_prompt.mission_brief_package(
        object(), task_id, row, "test_author", "/tmp/mission-sample")
    long_lived = (None if profile is None else
                  (directory, profile.long_lived_hint(task_id),
                   profile.long_lived_hint(task_id, "*"), has_dir))
    return text, branch, long_lived
