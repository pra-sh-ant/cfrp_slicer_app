"""The slicing service (remake plan task 3.1): jobs run in a worker process,
send progress, come back as data (result or JobError), and Cancel really
stops them."""
import time

import pytest

from cfrp_app.jobs import JobError, JobService


@pytest.fixture
def svc():
    s = JobService()
    yield s
    s.close()


def test_result_comes_back_after_its_progress(svc):
    svc.start("tests.job_fakes:echo", {"a": 1})
    assert svc.busy()
    msgs = svc.wait(30)
    assert [m.kind for m in msgs] == ["progress", "done"]
    assert msgs[0].data == "halfway"
    assert msgs[-1].data["payload"] == {"a": 1}
    assert not svc.busy()


@pytest.mark.parametrize(("target", "kind", "words"), [
    ("tests.job_fakes:bad_input", "input", "larger than the bed"),
    ("tests.job_fakes:bad_config", "config", "Track Gap"),
    ("tests.job_fakes:broken", "internal", "missing"),
])
def test_errors_come_back_as_data(svc, target, kind, words):
    svc.start(target, None)
    last = svc.wait(30)[-1]
    assert last.kind == "error" and isinstance(last.data, JobError)
    assert last.data.kind == kind and words in last.data.message
    if kind == "internal":
        assert "KeyError" in last.data.detail            # the traceback, for a bug report


def test_cancel_stops_a_slow_job_within_a_second(svc):
    svc.start("tests.job_fakes:slow", 60)
    first = svc.wait(30, until="progress")
    slow_pid = int(first[-1].data.split()[-1])
    t = time.monotonic()
    svc.cancel()                                         # kills the worker and waits for it to end
    assert time.monotonic() - t < 1.0
    assert not svc.busy() and svc.poll() == []           # nothing more from the cancelled job
    svc.start("tests.job_fakes:echo", 2)                 # the service still works, in a new worker
    done = svc.wait(30)[-1].data
    assert done["payload"] == 2 and done["pid"] != slow_pid


def test_the_worker_stays_warm_between_jobs(svc):
    pids = []
    for _ in range(2):
        svc.start("tests.job_fakes:echo", 0)
        pids.append(svc.wait(30)[-1].data["pid"])
    assert pids[0] == pids[1]


def test_a_crashed_worker_is_reported_and_replaced(svc):
    svc.start("tests.job_fakes:crash", None)
    last = svc.wait(30)[-1]
    assert last.kind == "error" and last.data.kind == "crashed"
    svc.start("tests.job_fakes:echo", 3)
    assert svc.wait(30)[-1].data["payload"] == 3


def test_a_new_job_replaces_the_running_one(svc):
    svc.start("tests.job_fakes:slow", 60)
    svc.wait(30, until="progress")
    svc.start("tests.job_fakes:echo", 4)
    msgs = svc.wait(30)
    assert [m.kind for m in msgs] == ["progress", "done"] and msgs[-1].data["payload"] == 4


def test_poll_never_blocks(svc):
    svc.start("tests.job_fakes:slow", 60)
    t = time.monotonic()
    for _ in range(20):
        svc.poll()
    assert time.monotonic() - t < 0.5
    svc.cancel()
