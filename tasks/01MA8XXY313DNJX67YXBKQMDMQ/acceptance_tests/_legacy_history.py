"""Минимальный прежний формат history_entry/jobs/sources/seeds.

Образец фиксирует формат старого клиента. Формат новой описи не задаётся.
"""
import dataclasses
import hashlib
import json
from orchestrator import measure


def projection(state, completed, *, overlap=False, conflict=False):
    group = "file-1-s1-2"
    key = group + "-" + hashlib.sha256(group.encode()).hexdigest()[:12]
    root = measure.Job(key=key, paths=("tests/test_sample.py",), ids=("a", "b"), group=group, seed="s1")
    state.mkdir()

    def entry(job):
        value = dataclasses.asdict(job)
        value["overlay"] = {}
        return value

    def save(job, records, cut=False):
        data = dict(revision="revision", paths=list(job.paths), ids=list(job.ids),
                    select_paths=None, seed=job.seed, record_map=job.record_map,
                    env={}, overlay={})
        fingerprint = hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        result = measure.job_status(job.ids, records, cut)
        (state / (job.key + ".records.jsonl")).write_text("".join(json.dumps(row) + "\n" for row in records))
        (state / (job.key + ".status.json")).write_text(json.dumps(dict(status=result["status"], seconds=0, fingerprint=fingerprint)))
        return dict(status=result["status"], records=records, tests=result["tests"])

    parent_result = save(root, completed("a") + [dict(kind="start", id="b")], True)
    retry = dataclasses.replace(root, key=key + "~retry", ids=("b",))
    retry_result = save(retry, completed("b"))
    finished = dataclasses.replace(root, key=key + "~finished", ids=("a",))
    wrapper = dataclasses.replace(retry, key=retry.key + "~selection")
    child = dataclasses.replace(retry, key=wrapper.key + "~retry")
    jobs = [entry(finished), entry(wrapper)]
    seeds = [dict(job=entry(finished), result=save(finished, completed("a"))),
             dict(job=entry(wrapper), result=save(wrapper, [dict(kind="start", id="b")], True)),
             dict(job=entry(child), result=save(child, completed("b")))]
    sources = [dict(job=entry(root), result=parent_result), dict(job=entry(retry), result=retry_result)]
    if overlap:
        extra = dataclasses.replace(finished, key=key + "~extend-2")
        value = save(extra, completed("a", "failed" if conflict else "passed"))
        jobs.append(entry(extra))
        if conflict:
            sources.append(dict(job=entry(extra), result=value))
        else:
            seeds.append(dict(job=entry(extra), result=value))
    (state / (key + ".jobs.json")).write_text(json.dumps(dict(jobs=jobs, sources=sources, seeds=seeds)))
    return root, retry
