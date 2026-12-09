"""Unit tests for Stage 3-4 non-recursive BFS and reverse dependencies."""

from pathlib import Path
import tempfile
import unittest

from dep_graph import (
    DependencyGraphError,
    build_bfs_graph,
    build_reverse_bfs_graph,
    parse_test_repository,
)
from main import run

EXIT_SUCCESS = 0
EXIT_ERROR = 1


class TestDependencyGraph(unittest.TestCase):
    """Test suite for transitive BFS graph, cycles, and reverse lookup."""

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

    def test_reverse_dependencies_bfs(self) -> None:
        """Verify reverse dependency discovery via non-recursive BFS."""
        repo_text = "A: B C\nB: D\nC: D E\nD: E\n"
        full_graph = parse_test_repository(repo_text)
        rev_d = build_reverse_bfs_graph(full_graph, "D")
        self.assertEqual(rev_d.order, ["D", "B", "C", "A"])
        rev_a = build_reverse_bfs_graph(full_graph, "A")
        self.assertEqual(rev_a.order, ["A"])

    def test_reverse_dependencies_with_cycle(self) -> None:
        """Verify reverse BFS handles cyclic dependencies cleanly."""
        repo_text = "A: B\nB: C\nC: B\n"
        full_graph = parse_test_repository(repo_text)
        rev_c = build_reverse_bfs_graph(full_graph, "C")
        self.assertEqual(rev_c.order, ["C", "B", "A"])
        self.assertIn(("B", "C"), rev_c.cycles)

    def test_invalid_lowercase_package_in_test_repo(self) -> None:
        """Verify error when test repo contains non-uppercase names."""
        with self.assertRaises(DependencyGraphError):
            parse_test_repository("A: b\n")

    def test_missing_root_in_test_repo(self) -> None:
        """Verify error when root package is absent in test repo."""
        full_graph = parse_test_repository("A: B\n")
        with self.assertRaises(DependencyGraphError):
            build_bfs_graph(full_graph, "Z")

    def test_cli_test_and_reverse_execution(self) -> None:
        """Verify end-to-end CLI run in forward and reverse modes."""
        with tempfile.NamedTemporaryFile("w", delete=False) as tmp:
            tmp.write("A: B C\nB: D\nC: D\nD: B\n")
            tmp_path = tmp.name
        try:
            argv = ["-p", "A", "-r", tmp_path, "-t", "-v", "1.0.0"]
            self.assertEqual(run(argv), EXIT_SUCCESS)
            rev_argv = [
                "-p",
                "D",
                "-r",
                tmp_path,
                "-t",
                "-v",
                "1.0.0",
                "-R",
            ]
            self.assertEqual(run(rev_argv), EXIT_SUCCESS)
            bad_argv = ["-p", "Z", "-r", tmp_path, "-t", "-v", "1.0.0"]
            self.assertEqual(run(bad_argv), EXIT_ERROR)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
