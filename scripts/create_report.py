#!/usr/bin/env python3
from pathlib import Path


def find_font() -> str:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            pdfmetrics.registerFont(TTFont("CourseFont", path))
            return "CourseFont"
    return "Helvetica"


def line_to_paragraph(line: str, styles):
    if line.startswith("# "):
        return Paragraph(line[2:], styles["Title"])
    if line.startswith("## "):
        return Paragraph(line[3:], styles["Heading2"])
    if line.startswith("- "):
        return Paragraph("• " + line[2:], styles["BodyText"])
    if line.startswith("```"):
        return Spacer(1, 4)
    if not line.strip():
        return Spacer(1, 8)
    return Paragraph(line, styles["BodyText"])


def main() -> None:
    global A4, PageBreak, Paragraph, SimpleDocTemplate, Spacer, TTFont, getSampleStyleSheet, pdfmetrics
    source = Path("docs/report.md")
    target = Path("output/course_report.pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer
    except ModuleNotFoundError:
        write_minimal_pdf(target, source)
        print(f"Minimal PDF report written to {target}. Install reportlab for styled Cyrillic output.")
        return
    font = find_font()
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = font
        style.leading = max(style.leading, style.fontSize + 3)
    doc = SimpleDocTemplate(str(target), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    for line in source.read_text(encoding="utf-8").splitlines():
        story.append(line_to_paragraph(line, styles))
        if line.startswith("# "):
            story.append(PageBreak())
    doc.build(story)
    print(f"PDF report written to {target}")


def write_minimal_pdf(target: Path, source: Path) -> None:
    text = source.read_text(encoding="utf-8")
    lines = [
        "Course report: Big Data RAG Pipeline for CloudSim Plus",
        "Full Russian report source: docs/report.md",
        "Install dependencies from requirements.txt and rerun scripts/create_report.py",
        "",
    ]
    for line in text.splitlines():
        ascii_line = line.encode("latin-1", errors="replace").decode("latin-1")
        lines.append(ascii_line[:100])
    pages = []
    for start in range(0, len(lines), 42):
        body = ["BT", "/F1 10 Tf", "50 800 Td"]
        for line in lines[start:start + 42]:
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            body.append(f"({safe}) Tj")
            body.append("0 -16 Td")
        body.append("ET")
        pages.append("\n".join(body).encode("latin-1", errors="replace"))
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    page_refs = []
    objects.append(None)
    for page in pages:
        content_id = len(objects) + 2
        page_id = len(objects) + 1
        page_refs.append(f"{page_id} 0 R")
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 {content_id + 1} 0 R >> >> /Contents {content_id} 0 R >>".encode())
        objects.append(f"<< /Length {len(page)} >>\nstream\n".encode() + page + b"\nendstream")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(page_refs)}] /Count {len(page_refs)} >>".encode()
    output = [b"%PDF-1.4\n"]
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in output))
        output.append(f"{idx} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = sum(len(part) for part in output)
    output.append(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.append(f"{offset:010d} 00000 n \n".encode())
    output.append(f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    target.write_bytes(b"".join(output))


if __name__ == "__main__":
    main()
