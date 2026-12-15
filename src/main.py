"""Entry point for Stage 5 Mermaid diagram generation and PNG rendering."""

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
    DependencyGraphError,
    build_bfs_graph,
    build_reverse_bfs_graph,
    parse_test_repository,
)
from validator import ConfigValidationError
from visualizer import generate_mermaid_text, save_graph_png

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


def run(argv: Sequence[str] | None = None) -> int:
    """Execute the CLI application for Stage 5."""
    try:
        config = parse_config(argv)
        full_graph = load_full_graph(config)
        if config.reverse:
            dep_graph = build_reverse_bfs_graph(full_graph, config.package)
        else:
            dep_graph = build_bfs_graph(full_graph, config.package)
        mermaid_code = generate_mermaid_text(dep_graph)
        saved_path = save_graph_png(mermaid_code, dep_graph, config.output)
    except (
        ConfigValidationError,
        ApkRepositoryError,
        DependencyGraphError,
        OSError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    print(mermaid_code)
    print(f"Saved PNG diagram to: {saved_path}")
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(run())
