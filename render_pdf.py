from html import escape
from pathlib import Path
import re
import subprocess


def section(block, language):
    title, date, *rows = block.strip().splitlines()
    parts = [f'<section lang="{language}"><header>{escape(date)}</header><h1>{escape(title)}</h1>']
    table = False
    for row in rows:
        if not row or row.startswith(("Source: ", "ஆதாரம்: ")):
            continue
        if row.startswith("|---"):
            continue
        if row.startswith("|"):
            if not table:
                parts.append("<table>")
            tag = "td" if table else "th"
            cells = "".join(f"<{tag}>{escape(value)}</{tag}>" for value in row.strip("|").split("|"))
            parts.append(f"<tr>{cells}</tr>")
            if table:
                parts.append("</table>")
            table = not table
            continue
        content = re.sub(r"\[([^\]]+)\]\((https://[^\s)]+)\)", r'<a href="\2">\1</a>', escape(row))
        if row.startswith("6. "):
            parts.append('<div class="break"></div>')
        tag = "h2" if re.match(r"^[1-6]\. ", row) else "p"
        parts.append(f"<{tag}>{content}</{tag}>")
    return "".join(parts) + "</section>"


report = Path("trilingual.md").read_text(encoding="utf-8")
blocks = re.split(r"^## ", report, flags=re.M)[1:]
html = """<!doctype html><meta charset="utf-8"><style>
@page{size:A4;margin:14mm}
body{font:10pt/1.45 'Noto Sans','Noto Sans Tamil','Noto Sans Malayalam';color:#173249;
     print-color-adjust:exact;margin:0}
section+section,.break{break-before:page}
header{border-top:5px solid #08766b;padding-top:10px;color:#08766b;font-weight:bold}
h1{font-size:20pt;margin:9px 0}h2{font-size:13pt;margin:14px 0 6px;color:#08766b;break-after:avoid}
p{margin:4px 0;break-inside:avoid}table{width:100%;border-collapse:collapse;break-inside:avoid;
font-size:9pt;margin:7px 0}th,td{padding:5px;background:#e3f4ef;text-align:center}
th{background:#14354a;color:white}a{color:#126b69}section:has(.break) .break~p{font-size:9pt}
</style>"""
for block, language in zip(blocks, ("en", "ta", "ml"), strict=True):
    html += section(block, language)
page = Path("briefing.html").resolve()
page.write_text(html, encoding="utf-8")
subprocess.run(["google-chrome", "--headless", "--disable-background-networking",
                "--no-pdf-header-footer", "--print-to-pdf=briefing.pdf", page.as_uri()],
               check=True, timeout=90)
