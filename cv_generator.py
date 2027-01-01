import os
import re
from html import escape
from pathlib import Path

import reportlab
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Table, TableStyle

# README.md and README.fr.md are the single source of content for the GitHub profile and the PDFs.
BASE_DIR = Path(__file__).resolve().parent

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
                               textColor=accent, spaceBefore=4, spaceAfter=2.5, keepWithNext=True)
style_company = ParagraphStyle("company", fontName="CV-Bold", fontSize=10.5, leading=13,
                               textColor=ink, spaceBefore=2, spaceAfter=1, keepWithNext=True)
style_text = ParagraphStyle("text", fontName="CV", fontSize=9.3, leading=10.5,
                            textColor=ink, spaceAfter=1.5, alignment=TA_LEFT)
style_bullet = ParagraphStyle("bullet", parent=style_text, leftIndent=11,
                              bulletIndent=1, bulletFontName="CV", bulletFontSize=9.5,
                              spaceAfter=1)
style_entry = ParagraphStyle("entry", parent=style_company, fontName="CV",
                             spaceBefore=0, spaceAfter=0)
style_period = ParagraphStyle("period", parent=style_entry, fontName="CV-Italic",
                              fontSize=9.5, alignment=TA_RIGHT)
style_intro = ParagraphStyle("intro", parent=style_text, keepWithNext=True)
style_skill = ParagraphStyle("skill", parent=style_text, spaceAfter=1.5)
style_tech = ParagraphStyle("tech", parent=style_text, spaceBefore=1.5)


def inline(text):
    """Convert the inline Markdown used by the CV to ReportLab markup."""
    text = escape(text, quote=False)
    # Show short addresses in the PDF; the link itself keeps the full URL.
    text = re.sub(r"\[https://(?:www\.)?([^\]]+?)/?\]", r"[\1]", text)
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


def build(readme, output, pdf_sections, languages, languages_label, bulleted):
    text = (BASE_DIR / readme).read_text(encoding="utf-8")
    # What follows the horizontal rule is a page footer, not CV content.
    lines = text.split("\n---\n")[0].splitlines()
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

    width = A4[0] - 3.0 * cm - 12  # page minus side margins and frame padding
    included = set()
    for heading, body in sections:
        key = next((k for k in pdf_sections if heading == k or heading.endswith(" " + k)), None)
        if key is None:
            continue
        included.add(key)
        # In the PDF, languages follow education without a separate heading; the README keeps both sections.
        content.append(Paragraph(pdf_sections[key], style_section))
        content.append(HRFlowable(width="100%", thickness=0.6, color=accent,
                                  spaceBefore=0, spaceAfter=3.5))
        content[-1].keepWithNext = True

        entries = [[]]
        for line in body:
            if line.startswith("### "):
                entries.append([])
            entries[-1].append(line)

        for entry in entries:
            if entry and entry[0].startswith("### "):
                # Employer first, dates in their own column, so the career reads at a glance.
                company, period = entry[0][4:].split(" — ", 1)
                company = company.strip("*")
                has_role = len(entry) > 1 and entry[1].startswith("**")
                role = entry[1].strip("*") if has_role else ""
                left = f"<b>{inline(company)}</b>" + (f"  ·  {inline(role)}" if role else "")
                row = Table([[Paragraph(left, style_entry),
                              Paragraph(inline(period.strip("_")), style_period)]],
                            colWidths=[width - 2.8 * cm, 2.8 * cm],
                            spaceBefore=2.5, spaceAfter=1)
                row.setStyle(TableStyle([
                    ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                    ("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
                row.keepWithNext = True
                content.append(row)
                entry = entry[2:] if has_role else entry[1:]
                first = True
            else:
                first = False
            for line in entry:
                if line.startswith("- "):
                    is_bullet = key in bulleted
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
        str(BASE_DIR / output), pagesize=A4,
        rightMargin=1.5 * cm, leftMargin=1.5 * cm,
        topMargin=0.8 * cm, bottomMargin=0.7 * cm, initialFontName="CV",
        title=f"{name} - CV", author=name, subject=title,
    )


    # No page number: on a one-page CV it only adds noise, and text extraction reads it first.
    doc.build(content)


def titles(*names):
    return {n: n for n in names}


build("README.md", "Younes_Boulkaddid_CV.pdf",
      titles("Professional Summary", "Technical Skills", "Professional Experience",
             "Projects", "Education", "Languages"),
      "Languages", "<b>Languages</b>: ", ("Professional Experience", "Projects"))
build("README.fr.md", "Younes_Boulkaddid_CV_FR.pdf",
      titles("Profil", "Compétences techniques", "Expérience professionnelle",
             "Projets", "Formation", "Langues"),
      "Langues", "<b>Langues</b> : ", ("Expérience professionnelle", "Projets"))
