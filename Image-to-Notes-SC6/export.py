from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer


def make_pdf(project, notes):
    file = BytesIO()
    report = SimpleDocTemplate(file, title=project["title"], pagesize=(612, 792),
                               leftMargin=50, rightMargin=50, topMargin=55, bottomMargin=52)
    title = ParagraphStyle("title", fontName="Times-Bold", fontSize=25, leading=30)
    body = ParagraphStyle("body", fontSize=12, leading=17)
    small = ParagraphStyle("source", fontSize=10, leading=14, textColor=colors.HexColor("#13605b"))
    story = [Paragraph(escape(project["title"]), title), Spacer(1, 6),
             Paragraph(escape(project["subject"] + " / " + project["topic"]), small),
             Spacer(1, 24)]
    for row in notes:
        label = f'{row["number"]}.  {row["name"]}  |  Page {row["page"]}, sentence {row["position"]}'
        source = Paragraph(escape(label), small)
        source.keepWithNext = True
        story.append(source)
        story.append(Paragraph(escape(row["text"]), body))
        story.append(Spacer(1, 17))
    report.build(story)
    file.seek(0)
    return file
