"""Transitive dependency graph builder using iterative BFS."""

from collections import deque
from dataclasses import dataclass
import re

TEST_PKG_PATTERN = re.compile(r"^[A-Z]+$")
COLON_SEPARATOR = ":"


class DependencyGraphError(Exception):
    """Raised when test repository format or graph lookup is invalid."""


@dataclass(frozen=True)
class DependencyGraph:
    """Represents a resolved transitive dependency subgraph."""

    root: str
    adjacency: dict[str, list[str]]
    order: list[str]
    cycles: list[tuple[str, str]]


def parse_test_line(line: str, line_num: int) -> tuple[str, list[str]]:
    """Parse a single 'PACKAGE: DEP1 DEP2' line from a test repo file."""
    if COLON_SEPARATOR not in line:
        raise DependencyGraphError(
            f"Invalid syntax on line {line_num}: missing ':'."
        )
    raw_pkg, raw_deps = line.split(COLON_SEPARATOR, 1)
    pkg = raw_pkg.strip()
    if not TEST_PKG_PATTERN.match(pkg):
        raise DependencyGraphError(
            f"Invalid test package name '{pkg}' on line {line_num}."
        )
    deps: list[str] = []
    for token in raw_deps.split():
        if not TEST_PKG_PATTERN.match(token):
            raise DependencyGraphError(
                f"Invalid dependency '{token}' on line {line_num}."
            )
        if token not in deps:
            deps.append(token)
    return pkg, deps


def parse_test_repository(content: str) -> dict[str, list[str]]:
    """Parse full test repository text into an adjacency dictionary."""
    graph: dict[str, list[str]] = {}
    for line_num, raw_line in enumerate(content.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        pkg, deps = parse_test_line(stripped, line_num)
        existing = graph.setdefault(pkg, [])
        for dep in deps:
            if dep not in existing:
                existing.append(dep)
            graph.setdefault(dep, [])
    if not graph:
        raise DependencyGraphError("Test repository file is empty.")
    return graph


def invert_adjacency_graph(
    full_graph: dict[str, list[str]],
) -> dict[str, list[str]]:
    """Invert graph edges so each package maps to its dependents."""
    inverted: dict[str, list[str]] = {pkg: [] for pkg in full_graph}
    for pkg, deps in full_graph.items():
        for dep in deps:
            dependents = inverted.setdefault(dep, [])
            if pkg not in dependents:
                dependents.append(pkg)
    return inverted


def build_bfs_graph(
    full_graph: dict[str, list[str]], root: str
) -> DependencyGraph:
    """Build transitive dependency subgraph via non-recursive BFS."""
    if root not in full_graph:
        raise DependencyGraphError(
            f"Root package '{root}' not found in repository."
        )
    visited: set[str] = {root}
    queue: deque[str] = deque([root])
    order: list[str] = []
    adjacency: dict[str, list[str]] = {}
    cycles: list[tuple[str, str]] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        neighbors = list(full_graph.get(current, []))
        adjacency[current] = neighbors
        for dep in neighbors:
            if dep in visited:
                cycles.append((current, dep))
                continue
            visited.add(dep)
            queue.append(dep)
    return DependencyGraph(
        root=root,
        adjacency=adjacency,
        order=order,
        cycles=cycles,
    )


def build_reverse_bfs_graph(
    full_graph: dict[str, list[str]], target: str
) -> DependencyGraph:
    """Build reverse dependency subgraph via non-recursive BFS."""
    if target not in full_graph:
        raise DependencyGraphError(
            f"Target package '{target}' not found in repository."
        )
    inverted = invert_adjacency_graph(full_graph)
    return build_bfs_graph(inverted, target)
