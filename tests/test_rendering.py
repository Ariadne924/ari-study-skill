"""Rendering contract for mixed Chinese prose, Markdown tables and TeX."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/".agents/skills/ari-study-skill/scripts"))
from rendering import problems
from preview import convert


class RenderingTests(unittest.TestCase):
    def test_math_and_bold_totals(self):
        text = r"""**条件** $x_{i}$ 和 $\mathbf{X}$

$$
\begin{aligned}
A &= B \\
  &= C
\end{aligned}
$$
"""
        counts = dict(inline=0, display=0, strong=0)
        self.assertEqual(list(problems(text, counts)), [])
        self.assertEqual(counts, dict(inline=2, display=1, strong=1))

    def test_inline_math_errors(self):
        for text in (r"$ x$", r"$a }$", r"标题 $a", r"\frac{1}{2}", r"$**b**$"):
            with self.subTest(text=text):
                self.assertTrue(list(problems(text)))

    def test_table(self):
        self.assertTrue(list(problems(r"| $P(A|B)$ |")))
        self.assertEqual(list(problems(r"| $P(A\mid B)$ | $\lVert x\rVert$ |")), [])

    def test_fence_code_and_money(self):
        tick = chr(96)
        text = "~~~python\n$unclosed **\n~~~\n"+tick+"$"+tick+r" 和 \$20"
        self.assertEqual(list(problems(text)), [])

    def test_display_pairing(self):
        for text in ("$$\nx", "$$x$$", "$$\n\\begin{aligned}x\\end{matrix}\n$$"):
            with self.subTest(text=text):
                self.assertTrue(list(problems(text)))

    def test_lost_emphasis_fails_export(self):
        with TemporaryDirectory() as root:
            file = Path(root)/"chapter.md"
            file.write_text("**概念**", encoding="utf-8")
            with patch("preview.subprocess.run", return_value=SimpleNamespace(stdout="<p>概念</p>")):
                with self.assertRaisesRegex(ValueError, "数量不符"):
                    convert(file, {})


if __name__ == "__main__":
    unittest.main()
