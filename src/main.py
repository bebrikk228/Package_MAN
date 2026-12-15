"""Entry point for Stage 4 dependency and reverse dependency analysis."""

from pathlib import Path
import sys
from typing import Sequence

from apk_parser import (
    ApkRepositoryError,
    build_apk_adjacency,
    extract_index_from_bytes,
    fetch_apkindex_text,
)
from cli import AppConfig, parse_config
from dep_graph import (
    DependencyGraph,
    DependencyGraphError,
    build_bfs_graph,
    build_reverse_bfs_graph,
    parse_test_repository,
)
from validator import ConfigValidationError

EXIT_SUCCESS = 0
EXIT_ERROR = 1
GZIP_SUFFIX = ".gz"


def load_test_graph(config: AppConfig) -> dict[str, list[str]]:
    """Load repository adjacency graph from a local test file."""
    try:
        raw_bytes = Path(config.repository).read_bytes()
    except OSError as exc:
        raise DependencyGraphError(
            f"Cannot read test repository: {exc}"
        ) from exc
    if config.repository.endswith(GZIP_SUFFIX):
        index_text = extract_index_from_bytes(raw_bytes)
        return build_apk_adjacency(index_text, config.package, config.version)
    return parse_test_repository(raw_bytes.decode("utf-8"))


def load_full_graph(config: AppConfig) -> dict[str, list[str]]:
    """Load repository adjacency graph in test or live Alpine mode."""
    if config.test_mode:
        return load_test_graph(config)
    index_text = fetch_apkindex_text(config.repository)
    return build_apk_adjacency(index_text, config.package, config.version)


def format_edges(graph: DependencyGraph, reverse: bool) -> list[str]:
    """Format adjacency list lines for forward or reverse traversal."""
    header = "Reverse dependencies:" if reverse else "Dependencies:"
    lines = [header]
    for pkg in graph.order:
        deps = graph.adjacency.get(pkg, [])
        joined = ", ".join(deps) if deps else "none"
        lines.append(f"  {pkg}: {joined}")
    return lines


def format_graph_output(
    graph: DependencyGraph, reverse: bool = False
) -> str:
    """Format BFS traversal order, edges, and cycle info for console."""
    prefix = "Reverse BFS" if reverse else "BFS"
    lines = [f"{prefix} traversal order: {' -> '.join(graph.order)}"]
    if reverse:
        dependents = [pkg for pkg in graph.order if pkg != graph.root]
        summary = ", ".join(dependents) if dependents else "none"
        lines.append(f"Packages depending on {graph.root}: {summary}")
    lines.extend(format_edges(graph, reverse))
    if graph.cycles:
        cycle_strs = [f"{src} -> {dst}" for src, dst in graph.cycles]
        lines.append(f"Cycles / shared edges detected: {', '.join(cycle_strs)}")
    return "\n".join(lines)


def run(argv: Sequence[str] | None = None) -> int:
    """Execute the CLI application for Stage 4."""
    try:
        config = parse_config(argv)
        full_graph = load_full_graph(config)
        if config.reverse:
            dep_graph = build_reverse_bfs_graph(full_graph, config.package)
        else:
            dep_graph = build_bfs_graph(full_graph, config.package)
    except (
        ConfigValidationError,
        ApkRepositoryError,
        DependencyGraphError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(format_graph_output(dep_graph, reverse=config.reverse))
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(run())
