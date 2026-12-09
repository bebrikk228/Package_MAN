"""Unit tests for Stage 5 Mermaid diagram generation and PNG output."""

from pathlib import Path
import tempfile
import unittest

from dep_graph import build_bfs_graph, parse_test_repository
from main import run
from visualizer import (
    generate_mermaid_text,
    render_fallback_png,
    save_graph_png,
)

EXIT_SUCCESS = 0
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class TestVisualizer(unittest.TestCase):
    """Test suite verifying Mermaid text generation and PNG file creation."""

    def test_generate_mermaid_text(self) -> None:
        """Verify Mermaid flowchart TD output contains nodes and edges."""
        repo = "A: B C\nB: D\nC: D\n"
        graph = build_bfs_graph(parse_test_repository(repo), "A")
        mermaid = generate_mermaid_text(graph)
        self.assertTrue(mermaid.startswith("flowchart TD"))
        self.assertIn('N0["A"]', mermaid)
        self.assertIn("N0 --> N1", mermaid)
        self.assertIn("N0 --> N2", mermaid)

    def test_render_fallback_png_signature(self) -> None:
        """Verify standalone PNG renderer produces valid PNG header."""
        repo = "A: B C\nB: D\n"
        graph = build_bfs_graph(parse_test_repository(repo), "A")
        png_bytes = render_fallback_png(graph)
        self.assertTrue(png_bytes.startswith(PNG_SIGNATURE))

    def test_cli_generates_png_file(self) -> None:
        """Verify end-to-end CLI run writes a non-empty PNG output file."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            repo_path = Path(tmp_dir) / "repo.txt"
            out_png = Path(tmp_dir) / "output.png"
            repo_path.write_text("A: B C\nB: D\n", encoding="utf-8")
            argv = [
                "-p",
                "A",
                "-r",
                str(repo_path),
                "-t",
                "-v",
                "1.0.0",
                "-o",
                str(out_png),
            ]
            self.assertEqual(run(argv), EXIT_SUCCESS)
            self.assertTrue(out_png.is_file())
            self.assertTrue(out_png.read_bytes().startswith(PNG_SIGNATURE))


if __name__ == "__main__":
    unittest.main()
