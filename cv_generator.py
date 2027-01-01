import os
import re
from html import escape
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate

# README.md is the single source of content for both the GitHub profile and the PDF.
BASE_DIR = Path(__file__).resolve().parent
output_path_final = str(BASE_DIR / "Younes_Boulkaddid_CV.pdf")

font_options = [
    ("/usr/share/fonts/truetype/liberation", (
        "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf",
        "LiberationSans-Italic.ttf", "LiberationSans-BoldItalic.ttf")),
    (os.path.join(os.path.dirname(reportlab.__file__), "fonts"), (
        "Vera.ttf", "VeraBd.ttf", "VeraIt.ttf", "VeraBI.ttf")),
]
for directory, files in font_options:
    if all(os.path.isfile(os.path.join(directory, f)) for f in files):
        for name, filename in zip(("CV", "CV-Bold", "CV-Italic", "CV-BoldItalic"), files):
            pdfmetrics.registerFont(TTFont(name, os.path.join(directory, filename)))
        break
pdfmetrics.registerFontFamily(
    "CV", normal="CV", bold="CV-Bold", italic="CV-Italic", boldItalic="CV-BoldItalic"
)

arrow_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
if os.path.isfile(arrow_path):
    pdfmetrics.registerFont(TTFont("CV-Arrow", arrow_path))

ink = colors.HexColor("#1c1c1c")
accent = colors.HexColor("#4c1d75")

style_header = ParagraphStyle("header", fontName="CV-Bold", fontSize=21, leading=24,
                              textColor=ink, spaceAfter=3)
style_title = ParagraphStyle("title", fontName="CV-Bold", fontSize=12, leading=15,
                             textColor=accent, spaceAfter=5)
style_contact = ParagraphStyle("contact", fontName="CV", fontSize=9.5, leading=12.5,
                               textColor=ink, spaceAfter=1)
style_section = ParagraphStyle("section", fontName="CV-Bold", fontSize=12, leading=13.5,
                               textColor=accent, spaceBefore=3, spaceAfter=1, keepWithNext=True)
style_company = ParagraphStyle("company", fontName="CV-Bold", fontSize=10.5, leading=13,
                               textColor=ink, spaceBefore=2, spaceAfter=1, keepWithNext=True)
style_text = ParagraphStyle("text", fontName="CV", fontSize=9.6, leading=11,
                            textColor=ink, spaceAfter=1.5, alignment=TA_LEFT)
style_bullet = ParagraphStyle("bullet", parent=style_text, leftIndent=11,
                              bulletIndent=1, bulletFontName="CV", bulletFontSize=9.5,
                              spaceAfter=1)
style_intro = ParagraphStyle("intro", parent=style_text, keepWithNext=True)
style_skill = ParagraphStyle("skill", parent=style_text, spaceAfter=1.5)
style_tech = ParagraphStyle("tech", parent=style_text, spaceBefore=1.5)


def inline(text):
    """Convert the inline Markdown used by the CV to ReportLab markup."""
    text = escape(text, quote=False)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)]+)\)",
        lambda m: f'<link href="{m.group(2)}" color="#4c1d75">{m.group(1)}</link>',
        text,
    )
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])_(.+?)_(?![\w*])", r"<i>\1</i>", text)
    # Liberation Sans renders this arrow poorly; use an embedded fallback font.
    if os.path.isfile(arrow_path):
        text = text.replace("↔", '<font name="CV-Arrow">↔</font>')
    else:
        text = text.replace("↔", "&lt;-&gt;")
    return text


lines = (BASE_DIR / "README.md").read_text(encoding="utf-8").splitlines()
header = []
sections = []
for line in lines:
    if line.startswith("## "):
        sections.append((line[3:].strip(), []))
    elif not sections:
        if line.strip():
            header.append(line.strip())
    elif line.strip():
        sections[-1][1].append(line.strip())

name = header[0].removeprefix("# ").strip()
title = header[1].strip("*")
content = [
    Paragraph(escape(name), style_header),
    Paragraph(inline(title), style_title),
    Paragraph(inline(header[2]), style_contact),
    Paragraph(inline(header[3]), style_contact),
]

pdf_sections = {
    "Professional Summary": "Professional Summary",
    "Technical Skills": "Technical Skills",
    "Professional Experience": "Professional Experience",
    "Projects": "Projects",
    "Education": "Education",
    "Languages": "Languages",
}

included = set()
for heading, body in sections:
    key = next((k for k in pdf_sections if heading == k or heading.endswith(" " + k)), None)
    if key is None:
        continue
    included.add(key)
    # In the PDF, languages follow education without a separate heading; the README keeps both sections.
    if key == "Languages":
        content[-1].keepWithNext = True
        lang = " ".join(body).replace("French: native. English: professional.", "French (native), English (professional)")
        content.append(Paragraph("<b>Languages</b>: " + inline(lang), style_text))
        continue
    content.append(Paragraph(pdf_sections[key], style_section))
    content.append(HRFlowable(width="100%", thickness=0.6, color=accent,
                              spaceBefore=0, spaceAfter=3))
    content[-1].keepWithNext = True

    entries = [[]]
    for line in body:
        if line.startswith("### "):
            entries.append([])
        entries[-1].append(line)

    for entry in entries:
        if entry and entry[0].startswith("### "):
            # One line for the role, employer and dates keeps the CV compact.
            company, period = entry[0][4:].split(" — ", 1)
            role = entry[1].removeprefix("**").removesuffix("**")
            heading_text = (
                f"<b>{inline(role)}</b> — {inline(period)}"
                if company == f"**{role}**"
                else f"<b>{inline(role)}</b> — {inline(company)} — {inline(period)}"
            )
            content.append(Paragraph(
                heading_text,
                ParagraphStyle("entry", parent=style_company, fontName="CV"),
            ))
            entry = entry[2:]
            first = True
        else:
            first = False
        for line in entry:
            if line.startswith("- "):
                is_bullet = key in ("Professional Experience", "Projects")
                if is_bullet:
                    content.append(Paragraph(inline(line[2:]), style_bullet, bulletText="•"))
                else:
                    content.append(Paragraph(inline(line[2:]), style_skill))
            elif line.startswith("**Tech**"):
                content.append(Paragraph(inline(line), style_tech))
            else:
                style = style_intro if first else style_text
                content.append(Paragraph(inline(line), style))
            first = False

missing = set(pdf_sections) - included
if missing:
    raise ValueError(f"Missing README sections: {', '.join(sorted(missing))}")

doc = SimpleDocTemplate(
    output_path_final, pagesize=A4,
    rightMargin=1.7 * cm, leftMargin=1.7 * cm,
    topMargin=1.1 * cm, bottomMargin=1.0 * cm, initialFontName="CV",
    title=f"{name} - CV", author=name, subject=title,
)


# No page number: on a one-page CV it only adds noise, and text extraction reads it first.
doc.build(content)
output_path_final
