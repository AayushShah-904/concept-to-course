"""
pdf_export.py – Converts a Markdown file into PDF bytes using fpdf2.
"""

import logging
from fpdf import FPDF

logger = logging.getLogger(__name__)

async def markdown_file_to_pdf_bytes(markdown_path: str) -> bytes:
    """
    Reads a markdown file from disk and converts it into a PDF.
    Returns the PDF as raw bytes.
    """
    logger.info("Converting markdown to PDF: %s", markdown_path)
    
    with open(markdown_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    # Need standard fonts or fpdf will fail on Unicode.
    # fpdf2's built-in Helvetica supports basic text, but we can also use DejaVu if available.
    # Using built-in for now.
    
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    
    # fpdf2 supports basic markdown via write_html() if you convert it, 
    # but the simplest built-in way to parse and render Markdown directly is:
    # `pdf.write_html(markdown(text))` via the `markdown` library, OR
    # simply use standard fpdf2 formatting cells if we want pure fpdf2.
    # Wait, fpdf2 *has* a markdown parser built in, let's use it!
    # Wait, fpdf2 supports a subset of HTML or you can parse Markdown yourself.
    # Actually, `pdf.write_html()` supports some HTML. Let's see if there's a simpler way.
    # Another approach recommended by `fpdf2` documentation is using multi_cell with markdown=True
    
    pdf.set_font("Helvetica", size=12)
    # The `markdown=True` parameter in multi_cell supports bold (**), italic (*), and underline (_)
    # It doesn't support headers (##), lists (-), etc automatically, but we can process it line-by-line.
    
    # Since the requirements say use "fpdf2 with its Markdown integration", let's process paragraphs.
    # Or just use the standard font and line-by-line formatting.
    
    for line in md_text.splitlines():
        if line.startswith("# "):
            pdf.set_font("Helvetica", style="B", size=24)
            pdf.multi_cell(0, 10, text=line[2:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=12)
        elif line.startswith("## "):
            pdf.set_font("Helvetica", style="B", size=18)
            pdf.multi_cell(0, 10, text=line[3:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=12)
        elif line.startswith("### "):
            pdf.set_font("Helvetica", style="B", size=14)
            pdf.multi_cell(0, 10, text=line[4:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=12)
        elif line.startswith("---"):
            # Add a horizontal line
            y = pdf.get_y()
            pdf.line(10, y, 200, y)
            pdf.ln(5)
        elif line.strip() == "":
            pdf.ln(5)
        else:
            # Body text, support basic **bold** and *italic* using markdown=True
            # Wait, markdown=True is available in multi_cell since fpdf2 2.5
            try:
                pdf.multi_cell(0, 8, text=line, markdown=True, new_x="LMARGIN", new_y="NEXT")
            except TypeError:
                # If markdown=True is not supported in the installed version
                pdf.multi_cell(0, 8, text=line, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
