import os
import json
import subprocess

LATEX_HEADER_TEMPLATE = r"""
\documentclass{{article}}
\usepackage[utf8]{{inputenc}}
\usepackage[czech]{{babel}}
\usepackage{{enumitem}}
\begin{{document}}
\title{{{program_name} ({program_code})}}
\date{{}}
\maketitle
"""

LATEX_FOOTER = r"""
\end{document}
"""

def escape_latex(text):
    replace_map = [
        ('\\', r'\textbackslash{}'),
        ('&', r'\&'),
        ('%', r'\%'),
        ('$', r'\$'),
        ('#', r'\#'),
        ('_', r'\_'),
        ('{', r'\{'),
        ('}', r'\}'),
        ('~', r'\textasciitilde{}'),
        ('^', r'\^{}'),
    ]
    for char, repl in replace_map:
        text = text.replace(char, repl)
    return text

def json_to_latex(json_path, tex_path):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    program_name = escape_latex(data.get("program", ""))
    program_code = escape_latex(data.get("zkratka", ""))

    tex_lines = [LATEX_HEADER_TEMPLATE.format(program_name=program_name, program_code=program_code)]

    okruhy = data.get("okruhy", [])
    for okruh in okruhy:
        section_title = f"{okruh.get('kod', '')} -- {okruh.get('nazev', '')}"
        tex_lines.append(f"\\section{{{escape_latex(section_title)}}}")

        if okruh.get("popis"):
            tex_lines.append(escape_latex(okruh["popis"]))

        tex_lines.append("\\begin{enumerate}[leftmargin=*, label=\\arabic*.]")
        otazky = okruh.get("otazky", [])
        otazky_popis = okruh.get("otazky_popis", [])
        for idx, otazka in enumerate(otazky):
            tex_lines.append(f"  \\item \\textbf{{{escape_latex(otazka)}}}")
            popis = otazky_popis[idx] if idx < len(otazky_popis) else ""
            if popis.strip():
                tex_lines.append(f"    \\\\ \\textit{{{escape_latex(popis)}}}")
        tex_lines.append("\\end{enumerate}")

    tex_lines.append(LATEX_FOOTER)

    with open(tex_path, "w", encoding="utf-8") as f:
        f.write('\n'.join(tex_lines))

def run_pdflatex(tex_path):
    # Spustí pdflatex, výstup PDF bude ve stejném adresáři
    try:
        subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", tex_path],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        print(f"PDF vytvořen pro {tex_path}")
    except subprocess.CalledProcessError as e:
        print(f"Chyba při překladu {tex_path}: {e}")

def main():
    input_dir = "data2TeX"
    tex_files = []
    for fname in os.listdir(input_dir):
        if fname.endswith(".json"):
            json_path = os.path.join(input_dir, fname)
            tex_path = os.path.splitext(json_path)[0] + ".tex"
            json_to_latex(json_path, tex_path)
            tex_files.append(tex_path)
            print(f"Vytvořen {tex_path}")

    # Překlad všech tex souborů na PDF
    for tex_path in tex_files:
        run_pdflatex(tex_path)

if __name__ == "__main__":
    main()
