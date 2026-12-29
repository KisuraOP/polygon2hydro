from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from p2h.polygon.markup import html_to_markdown, tex_block_to_markdown, tex_to_markdown


class TestStatementMarkdown(unittest.TestCase):
    def test_html_to_markdown_heading_list_and_image(self) -> None:
        text = """
        <html><body>
        <h2>Title</h2>
        <p>Hello<br>World</p>
        <ul><li>A</li><li>B</li></ul>
        <img src="a.png" width="80%" />
        </body></html>
        """
        md = html_to_markdown(text)
        self.assertIn("## Title", md)
        self.assertIn("Hello\nWorld", md)
        self.assertIn("- A", md)
        self.assertIn("- B", md)
        self.assertIn('<img src="a.png" width="80%" />', md)

    def test_html_to_markdown_empty_fallback(self) -> None:
        md = html_to_markdown("<style>.x{}</style><script>1</script>")
        self.assertEqual(md, "# Description\n\n(Empty statement)\n")

    def test_tex_to_markdown_sections_and_fallback(self) -> None:
        tex = """
        \\section{Description}
        Some text
        \\begin{itemize}
        \\item one
        \\item two
        \\end{itemize}
        """
        md = tex_to_markdown(tex)
        self.assertIn("# Description", md)
        self.assertIn("Some text", md)
        self.assertIn("- one", md)
        self.assertIn("- two", md)

        fallback = tex_to_markdown("% comment only")
        self.assertEqual(fallback, "# Description\n\n(Statement conversion fallback from TeX)\n")

    def test_tex_block_to_markdown_image_and_list(self) -> None:
        tex = """
        \\begin{center}
        \\includegraphics[width=60\\%]{fig.png}
        \\end{center}
        \\begin{enumerate}
        \\item alpha
        \\item beta
        \\end{enumerate}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn('<img src="file://fig.png" width="60%" />', md)
        self.assertIn("1. alpha", md)
        self.assertIn("2. beta", md)

    def test_tex_block_to_markdown_image_textwidth_width(self) -> None:
        tex = r"""
        \begin{center}
        \includegraphics[width=0.8\textwidth]{harbin2.jpg}
        \end{center}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn('<img src="file://harbin2.jpg" width="80%" />', md)
        self.assertNotIn('<img src="file://harbin2.jpg"/>', md)

    def test_tex_block_to_markdown_image_textwidth_non_integer_width(self) -> None:
        tex = r"""
        \begin{center}
        \includegraphics[width=0.625\textwidth]{harbin3.jpg}
        \end{center}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn('<img src="file://harbin3.jpg" width="62.5%" />', md)
        self.assertNotIn('<img src="file://harbin3.jpg"/>', md)

    def test_tex_texttt_and_t_are_unified_to_math_texttt(self) -> None:
        tex = r"""
        \\t{Yes}
        \\texttt{Yes}
        $\\t{Yes}$
        $\\texttt{Yes}$
        """
        md = tex_to_markdown(tex)
        self.assertIn("$\\texttt{Yes}$", md)
        self.assertNotIn("\\t{Yes}", md)
        self.assertEqual(md.count("$\\texttt{Yes}$"), 4)

    def test_tex_block_texttt_and_t_are_unified_to_math_texttt(self) -> None:
        tex = r"""
        \\t{No}
        \\texttt{No}
        $\\t{No}$
        $\\texttt{No}$
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("$\\texttt{No}$", md)
        self.assertNotIn("\\t{No}", md)
        self.assertEqual(md.count("$\\texttt{No}$"), 4)

    def test_tex_block_legacy_tt_macro_becomes_texttt(self) -> None:
        # Real case: magic-and-crab writes "\tt{fflush(stdout);}" in a list item.
        tex = r"""
        \begin{itemize}
          \item C：\tt{fflush(stdout);}
          \item C++：\tt{std::cout.flush();}
        \end{itemize}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("$\\texttt{fflush(stdout);}$", md)
        self.assertIn("$\\texttt{std::cout.flush();}$", md)
        self.assertNotIn("\\tt{", md)

    def test_tex_legacy_font_switches(self) -> None:
        md = tex_block_to_markdown(
            r"\bf{Bold} \it{Italic} \em{Emph} \sf{PlainSf} \rm{PlainRm} {\tt GroupForm}"
        )
        self.assertIn("**Bold**", md)
        self.assertIn("*Italic*", md)
        self.assertIn("*Emph*", md)
        self.assertIn("PlainSf", md)
        self.assertIn("PlainRm", md)
        self.assertIn("$\\texttt{GroupForm}$", md)
        self.assertNotIn("\\bf", md)
        self.assertNotIn("\\tt", md)

    def test_inline_display_math_is_expanded_to_block(self) -> None:
        # markdown-it only renders $$...$$ as display math when the delimiters
        # own their lines; an inline "$$ a $$" stays literal on Hydro.
        md = tex_block_to_markdown("使得：\n$$ \\mathbf{A} = \\lambda \\mathbf{B} $$\n即满足：")
        self.assertNotIn("$$ \\mathbf", md)
        self.assertIn("$$\n\\mathbf{A} = \\lambda \\mathbf{B}\n$$", md)
        # blank line separates the block from the surrounding paragraph
        self.assertIn("\n\n$$\n", md)
        self.assertIn("\n$$\n\n", md)

    def test_display_math_inside_code_block_is_untouched(self) -> None:
        md = tex_block_to_markdown(
            "\\begin{verbatim}\nprintf(\"$$x$$\");\n\\end{verbatim}"
        )
        self.assertIn("$$x$$", md)

    def test_code_is_literal_in_both_tex_pipelines(self) -> None:
        code = '  printf("%d\\n", x % 10);\n\n\n  mask = ~mask;\n' + r"\textbf{literal} $$x$$"
        for env in ("verbatim", "lstlisting", "BVerbatim"):
            options = "" if env == "verbatim" else r"[fontsize=\small]"
            tex = (
                f"Before % hidden\n\\begin{{{env}}}{options}\n"
                f"{code}\n\\end{{{env}}}\n\\textbf{{After}}"
            )
            for convert in (tex_block_to_markdown, tex_to_markdown):
                with self.subTest(env=env, convert=convert.__name__):
                    md = convert(tex.replace("\n", "\r\n"))
                    self.assertIn(f"```text\n{code}\n```", md)
                    self.assertIn("**After**", md)
                    self.assertNotIn("hidden", md)

    def test_commented_opener_and_literal_fences(self) -> None:
        tex = (
            "% \\begin{verbatim}\n__P2H_CODE_0__\n"
            "\\begin{verbatim}\n```\n\\end{verbatim}\n"
            "\\begin{verbatim}\na % b\n\\end{verbatim}"
        )
        for convert in (tex_block_to_markdown, tex_to_markdown):
            md = convert(tex)
            self.assertIn("__P2H_CODE_0__", md)
            self.assertIn("````text\n```\n````", md)
            self.assertIn("```text\na % b\n```", md)
            self.assertNotIn("verbatim", md)

    def test_listing_inside_numbered_item_keeps_its_own_lines(self) -> None:
        tex = (
            "\\begin{enumerate}\n\\item Code:\n"
            "\\begin{lstlisting}\nx = n % 10;\n\\end{lstlisting}\n"
            "Next line\n\\item Done\n\\end{enumerate}"
        )
        self.assertEqual(
            tex_block_to_markdown(tex),
            "1. Code:\n   ```text\n   x = n % 10;\n   ```\n   Next line\n2. Done",
        )

    def test_tex_block_matrix_is_normalized_to_array(self) -> None:
        tex = r"""
        $$
        \begin{matrix}
        00 \to \square & cnt=1

        01 \to 00 \to \square & cnt=2

        10 \to 11 \to 01 \to 00 \to \square & cnt=4

        11 \to 01 \to 00 \to \square & cnt=3
        \end{matrix}
        $$
        """
        md = tex_block_to_markdown(tex)
        self.assertIn(r"\begin{array}{ll}", md)
        self.assertIn(r"\end{array}", md)
        self.assertNotIn(r"\begin{matrix}", md)
        self.assertNotIn(r"\end{matrix}", md)
        self.assertNotIn(" arrow ", md)
        self.assertIn(r"\to", md)
        self.assertGreaterEqual(md.count(r"\\"), 3)

    def test_tex_to_markdown_matrix_is_normalized_to_array(self) -> None:
        tex = r"""
        \section{Note}
        $$
        \begin{matrix}
        a & b
        c & d
        \end{matrix}
        $$
        """
        md = tex_to_markdown(tex)
        self.assertIn(r"\begin{array}{ll}", md)
        self.assertIn(r"\end{array}", md)
        self.assertNotIn(r"\begin{matrix}", md)
        self.assertNotIn(r"\end{matrix}", md)
        self.assertIn("a & b", md)
        self.assertIn(r"\\", md)
        self.assertIn("c & d", md)
        self.assertIn("$$", md)
        self.assertIn("# Note", md)

    def test_tex_block_to_markdown_inline_math_arrow_is_normalized(self) -> None:
        tex = r"""
        \begin{enumerate}
        \item 接着 $(9,9,9,3,3,8,7,2,2,1)\rightarrow (9,9,9,3,3,1,1,1,1,1)$；
        \end{enumerate}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn(r"\to", md)
        self.assertNotIn(r"\rightarrow", md)
        self.assertNotIn("arrow", md)

    def test_tex_to_markdown_inline_math_arrow_is_normalized(self) -> None:
        tex = r"""
        \section{Note}
        接着 $(9,9,9,3,3,8,7,2,2,1)\rightarrow (9,9,9,3,3,1,1,1,1,1)$；
        """
        md = tex_to_markdown(tex)
        self.assertIn(r"\to", md)
        self.assertNotIn(r"\rightarrow", md)
        self.assertNotIn("arrow", md)
        self.assertIn("# Note", md)

    def test_tex_block_epigraph_is_converted_to_blockquote(self) -> None:
        tex = r"""
        \epigraph{
        不要再 Ultra了

        Ultra 是加拿大人研制的新型**

        加拿大人往你的电脑里安装大炮

        当你 Ultra 时大炮就会被点燃

        真是细思极恐

        加拿大人研发的机器人会自动生成 Ultra 图

        无需任何人力就能让你的孩子上瘾
        }{------ 节选自 Ultra 圣经}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("> 不要再 Ultra了  ", md)
        self.assertIn("> 无需任何人力就能让你的孩子上瘾  ", md)
        self.assertIn("> ——节选自 Ultra 圣经", md)
        self.assertNotIn(r"\epigraph", md)

    def test_tex_to_markdown_epigraph_is_converted_to_blockquote(self) -> None:
        tex = r"""
        \section{Note}
        \epigraph{A line

B line}{--- Source}
        """
        md = tex_to_markdown(tex)
        self.assertIn("# Note", md)
        self.assertIn("> A line  ", md)
        self.assertIn("> B line  ", md)
        self.assertIn("> ——Source", md)
        self.assertNotIn(r"\epigraph", md)

    def test_tex_block_bverbatim_is_converted_to_code_block(self) -> None:
        tex = r"""
        \begin{BVerbatim}
        line 1
          line 2
        \end{BVerbatim}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("```text", md)
        self.assertIn("line 1", md)
        self.assertIn("  line 2", md)
        self.assertNotIn(r"\begin{BVerbatim}", md)

    def test_tex_to_markdown_bverbatim_with_options_is_converted_to_code_block(self) -> None:
        tex = r"""
        \section{Code}
        \begin{BVerbatim}[fontsize=\small]
        print(1)
        \end{BVerbatim}
        """
        md = tex_to_markdown(tex)
        self.assertIn("# Code", md)
        self.assertIn("```text", md)
        self.assertIn("print(1)", md)
        self.assertNotIn(r"\begin{BVerbatim}", md)
        self.assertNotIn(r"\end{BVerbatim}", md)


class TestSectioningAndEmphasis(unittest.TestCase):
    """Real statement shapes from Polygon run-twice problems."""

    def test_block_sectioning_commands_become_headings(self) -> None:
        tex = r"""
        \subsubsection*{第一次运行}

        第一行包含一个字符串。
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("### 第一次运行", md)
        self.assertNotIn(r"\subsubsection", md)
        self.assertNotIn("*{第一次运行}", md)

    def test_block_sectioning_levels(self) -> None:
        md = tex_block_to_markdown(
            r"\section*{A}" + "\n\n" + r"\subsection*{B}" + "\n\n" + r"\paragraph{C}" + "\n"
        )
        self.assertIn("## A", md)
        self.assertIn("### B", md)
        self.assertIn("**C**", md)

    def test_whole_statement_keeps_subsubsection_heading(self) -> None:
        tex = r"""
        \begin{problem}{T}{in}{out}{1s}{256MB}
        \section{输入格式}
        \subsubsection*{第一次运行}
        内容。
        \end{problem}
        """
        md = tex_to_markdown(tex)
        self.assertIn("# 输入格式", md)
        self.assertIn("### 第一次运行", md)
        self.assertNotIn(r"\subsubsection", md)

    def test_emphasis_padding_is_trimmed(self) -> None:
        md = tex_block_to_markdown(r"\textbf{第一阶段：编码 $(op=1)$ } 给定原始字符串。")
        # ``**x **`` would not close and would render literal asterisks; the
        # padding must be gone while the surrounding text stays untouched.
        self.assertIn("**第一阶段：编码 $(op=1)$**", md)
        self.assertNotIn("$ **", md)
        self.assertIn("** 给定原始字符串。", md)

    def test_emphasis_with_leading_padding(self) -> None:
        md = tex_block_to_markdown(r"见 \textit{ 标题仅供参考 } 说明。")
        self.assertIn("*标题仅供参考*", md)

    def test_encrypt_statement_shape_has_no_raw_tex(self) -> None:
        tex = r"""
        你的程序会运行两次。

        \subsubsection*{第一次运行}

        对于第一次运行，第一行包含一个字符串 \t{send}，第二行包含字符串 $s$（$1\le |s|\le 100$）。

        \subsubsection*{第二次运行}

        对于第二次运行，第一行包含一个字符串 \t{recv}。
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("### 第一次运行", md)
        self.assertIn("### 第二次运行", md)
        self.assertIn(r"$\texttt{send}$", md)
        # No TeX control sequence may survive outside inline math.
        outside_math = _strip_math(md)
        self.assertNotRegex(outside_math, r"\\[a-zA-Z]{2,}")


def _strip_math(markdown: str) -> str:
    """Drop math spans and code fences, leaving only prose to inspect."""
    text = markdown.replace("```", "\n")
    text = re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)
    return re.sub(r"\$[^$\n]*\$", "", text)


class TestTablesAndNestedEmphasis(unittest.TestCase):
    """Content shapes found in contest-65134's statements."""

    def test_nested_textbf_does_not_leak(self) -> None:
        tex = (
            r"\textbf{应特别注意\textbf{音高类别}和\textbf{音级}的格式，"
            r"且本题涉及的英文字母均为大写。}"
        )
        md = tex_block_to_markdown(tex)
        self.assertNotIn(r"\textbf", md)
        # Bold inside bold is flattened: the outer delimiter already covers
        # the entire sentence, as the author wrote it.
        self.assertEqual(
            md,
            "**应特别注意音高类别和音级的格式，且本题涉及的英文字母均为大写。**",
        )

    def test_nested_emph_inside_textbf(self) -> None:
        md = tex_block_to_markdown(r"\textbf{注意\textit{这里}的格式}")
        self.assertNotIn(r"\textbf", md)
        self.assertNotIn(r"\textit", md)
        self.assertIn("注意", md)
        self.assertIn("这里", md)

    def test_center_with_image_definition_and_text_keeps_all(self) -> None:
        tex = r"""
        \begin{center}
            \def \htmlPixelsInCm {45}
            \includegraphics[width=5cm]{image3.png}
        \end{center}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn('<img src="file://image3.png"/>', md)
        self.assertNotIn(r"\def", md)
        self.assertNotIn("htmlPixelsInCm", md)

    def test_center_with_table_is_not_dropped(self) -> None:
        tex = r"""
        对应关系如下表所示：

        \begin{center}
        \begin{tabular}{|c|c|c|}
        \hline
        编号 & 1 & 2 \\
        \hline
        音级 & I & \#I \\
        \hline
        \end{tabular}
        \end{center}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("对应关系如下表所示", md)
        self.assertIn("| 编号 | 1 | 2 |", md)
        self.assertIn("| 音级 | I | \\#I |", md)
        self.assertNotIn(r"\begin{tabular}", md)
        self.assertNotIn(r"\hline", md)

    def test_plain_table_outside_center(self) -> None:
        tex = r"""
        \begin{tabular}{|l|l|}
        a & b \\
        c & d \\
        \end{tabular}
        """
        md = tex_block_to_markdown(tex)
        self.assertIn("| a | b |", md)
        self.assertIn("| c | d |", md)

    def test_single_column_tabular_falls_back_to_text(self) -> None:
        tex = r"""
        \begin{tabular}{|c|}
        only line \\
        \end{tabular}
        """
        md = tex_block_to_markdown(tex)
        self.assertNotIn(r"\begin{tabular}", md)
        self.assertIn("only line", md)


if __name__ == "__main__":
    unittest.main()
