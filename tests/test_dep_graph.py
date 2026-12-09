"""Unit tests for Stage 3 non-recursive BFS and test repository mode."""

from pathlib import Path
import tempfile
import unittest

from dep_graph import (
    DependencyGraphError,
    build_bfs_graph,
    parse_test_repository,
)
from main import run

EXIT_SUCCESS = 0
EXIT_ERROR = 1


class TestDependencyGraph(unittest.TestCase):
    """Test suite for transitive BFS graph and cycle handling."""

    def test_transitive_bfs_order(self) -> None:
        """Verify breadth-first traversal order on an acyclic graph."""
        repo_text = "A: B C\nB: D E\nC: F\n"
        full_graph = parse_test_repository(repo_text)
        result = build_bfs_graph(full_graph, "A")
        self.assertEqual(result.order, ["A", "B", "C", "D", "E", "F"])
        self.assertEqual(result.cycles, [])

    def test_cyclic_dependencies_do_not_loop(self) -> None:
        """Verify cycles and self-loops terminate cleanly in BFS."""
        repo_text = "A: B\nB: C\nC: A B\nD: D\n"
        full_graph = parse_test_repository(repo_text)
        result = build_bfs_graph(full_graph, "A")
        self.assertEqual(result.order, ["A", "B", "C"])
        self.assertIn(("C", "A"), result.cycles)
        self.assertIn(("C", "B"), result.cycles)
        self.assertNotIn("D", result.order)

    def test_invalid_lowercase_package_in_test_repo(self) -> None:
        """Verify error when test repo contains non-uppercase names."""
        with self.assertRaises(DependencyGraphError):
            parse_test_repository("A: b\n")

    def test_missing_root_in_test_repo(self) -> None:
        """Verify error when root package is absent in test repo."""
        full_graph = parse_test_repository("A: B\n")
        with self.assertRaises(DependencyGraphError):
            build_bfs_graph(full_graph, "Z")

    def test_cli_test_mode_execution(self) -> None:
        """Verify end-to-end CLI run on a temporary test repository."""
        with tempfile.NamedTemporaryFile("w", delete=False) as tmp:
            tmp.write("A: B C\nB: D\nC: D\nD: B\n")
            tmp_path = tmp.name
        try:
            argv = ["-p", "A", "-r", tmp_path, "-t", "-v", "1.0.0"]
            self.assertEqual(run(argv), EXIT_SUCCESS)
            bad_argv = ["-p", "Z", "-r", tmp_path, "-t", "-v", "1.0.0"]
            self.assertEqual(run(bad_argv), EXIT_ERROR)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
