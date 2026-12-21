"""Single-worker simulation.

`run(tasks)` starts at time 0 and returns the list of events `(time, id, what)`.

- Whenever the worker is free it starts the waiting task with the highest priority; equal
  priorities start in the order of `tasks`. A task is waiting once all its dependencies are ok
  and, after a failure, once its retry delay has passed. If nothing is waiting yet, time jumps
  to the earliest moment at which something will be.
- An attempt takes `duration` seconds whether it works or not. The first `failures` attempts of a
  task fail; the one after that is ok.
- After a failed attempt the task waits `backoff.delay(attempt)` seconds from the end of the
  attempt. When the attempt that failed was number `max_attempts`, the task is dead instead, and
  every task that depends on it, directly or through other tasks, is skipped.
- Events: `start` at the beginning of each attempt; at its end `ok`, or `fail`. `fail` of the last
  allowed attempt is followed by `dead` and then by `skipped` for each skipped task in the order of
  `tasks`, all at the same time.
"""
from dataclasses import dataclass, field

from .backoff import delay
from .graph import Graph


@dataclass
class Task:
    id: str
    duration: float = 1.0
    priority: int = 0
    deps: list[str] = field(default_factory=list)
    failures: int = 0
    max_attempts: int = 3


def run(tasks: list[Task]) -> list[tuple[float, str, str]]:
    graph = Graph()
    for t in tasks:
        graph.add(t.id, t.deps)
    graph.order()
    by_id = {t.id: t for t in tasks}
    attempts = {t.id: 0 for t in tasks}
    not_before = {t.id: 0.0 for t in tasks}
    ok: set[str] = set()
    gone: set[str] = set()
    now = 0.0
    events = []
    while True:
        open_ = [by_id[i] for i in graph.ready(ok) if i not in gone]
        if not open_:
            return events
        waiting = [t for t in open_ if not_before[t.id] <= now]
        if not waiting:
            now = min(not_before[t.id] for t in open_)
            continue
        task = max(waiting, key=lambda t: t.priority)
        attempts[task.id] += 1
        events.append((now, task.id, "start"))
        now += task.duration
        if attempts[task.id] > task.failures:
            ok.add(task.id)
            events.append((now, task.id, "ok"))
            continue
        events.append((now, task.id, "fail"))
        if attempts[task.id] >= task.max_attempts:
            gone.add(task.id)
            events.append((now, task.id, "dead"))
            for i in graph.dependents(task.id):
                gone.add(i)
                events.append((now, i, "skipped"))
        else:
            not_before[task.id] = now + delay(attempts[task.id])
