"""Jobs for tests/test_jobs.py, run in the job service's worker process
(imported there by name, so they live in a module of their own)."""
import os
import time

from cfrp_core import ConfigError


def echo(payload, report):
    report("halfway")
    return {"payload": payload, "pid": os.getpid()}


def slow(payload, report):
    report(f"started {os.getpid()}")
    end = time.time() + float(payload)
    while time.time() < end:          # pure Python work: a flag never stops it, only killing does
        sum(range(1000))
    return "finished"


def bad_input(payload, report):
    raise ValueError("The part is larger than the bed.")


def bad_config(payload, report):
    raise ConfigError(["Track Gap must be more than 0."])


def broken(payload, report):
    return {}["missing"]


def crash(payload, report):
    os._exit(3)
