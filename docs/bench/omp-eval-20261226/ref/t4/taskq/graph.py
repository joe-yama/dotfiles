"""Task dependencies.

- `ready(done)`: ids that are not in `done` and whose dependencies all are, in the order the
  tasks were added.
- `order()`: a complete run order. At every step, of all the tasks that could run next, the one
  that was added first comes next. Raises KeyError(dep) if a dependency was never added, and
  CycleError if there is a cycle.
- `CycleError.cycle` is one cycle as a list of ids in which each task depends on the one after
  it, with the first id repeated at the end: `["a", "b", "a"]`.
- `dependents(id)`: every task that depends on `id`, directly or through other tasks, in the
  order the tasks were added.
"""


class CycleError(ValueError):
    def __init__(self, cycle: list[str]):
        super().__init__(" -> ".join(cycle))
        self.cycle = cycle


class Graph:
    def __init__(self):
        self.deps: dict[str, list[str]] = {}

    def add(self, id: str, deps=()) -> None:
        self.deps[id] = list(deps)

    def ready(self, done: set[str]) -> list[str]:
        return [t for t, ds in self.deps.items() if t not in done and all(d in done for d in ds)]

    def order(self) -> list[str]:
        for ds in self.deps.values():
            for d in ds:
                if d not in self.deps:
                    raise KeyError(d)
        done: set[str] = set()
        out: list[str] = []
        while len(out) < len(self.deps):
            batch = self.ready(done)
            if not batch:
                raise CycleError(self._find_cycle(done))
            out.append(batch[0])
            done.add(batch[0])
        return out

    def _find_cycle(self, done: set[str]) -> list[str]:
        cur = next(t for t in self.deps if t not in done)
        path: list[str] = []
        while cur not in path:
            path.append(cur)
            cur = next(d for d in self.deps[cur] if d not in done)
        return path[path.index(cur):] + [cur]

    def dependents(self, id: str) -> list[str]:
        hit = {id}
        grew = True
        while grew:
            new = {t for t, ds in self.deps.items() if t not in hit and any(d in hit for d in ds)}
            grew = bool(new)
            hit |= new
        return [t for t in self.deps if t in hit and t != id]
