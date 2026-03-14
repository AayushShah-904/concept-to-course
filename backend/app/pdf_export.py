"""
pdf_export.py – Converts a Markdown file into PDF bytes using fpdf2.

FIX 1: Helvetica crashes on Unicode chars (–, →, smart quotes, etc.)
FIX 2: DejaVu fonts may not be bundled in all fpdf2 builds — this version
       downloads them on first use into a local fonts/ folder next to the project.
FIX 3: If download also fails, falls back to Helvetica with Unicode chars
       sanitised to ASCII equivalents so the PDF never hard-crashes.
"""

import logging
import re
import urllib.request
from pathlib import Path
from fpdf import FPDF

logger = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────
_HERE = Path(__file__).resolve().parent   # …/app/
BASE_DIR = _HERE.parent                   # …/<project_root>/
GENERATED_DIR = BASE_DIR / "generated"
FONTS_DIR = BASE_DIR / "fonts"

# ── DejaVu font download URLs ─────────────────────────────────────────────────
_DEJAVU_URLS = {
    "DejaVuSans.ttf":
        "https://github.com/dejavu-fonts/dejavu-fonts/raw/main/fonts/ttf/DejaVuSans.ttf",
    "DejaVuSans-Bold.ttf":
        "https://github.com/dejavu-fonts/dejavu-fonts/raw/main/fonts/ttf/DejaVuSans-Bold.ttf",
    "DejaVuSans-Oblique.ttf":
        "https://github.com/dejavu-fonts/dejavu-fonts/raw/main/fonts/ttf/DejaVuSans-Oblique.ttf",
    "DejaVuSans-BoldOblique.ttf":
        "https://github.com/dejavu-fonts/dejavu-fonts/raw/main/fonts/ttf/DejaVuSans-BoldOblique.ttf",
}


def _ensure_dejavu_fonts() -> Path:
    """
    Returns a Path to the folder containing DejaVu .ttf files.
    Checks fpdf2's bundled fonts first; if not there, downloads to fonts/.
    """
    # Check fpdf2 bundled directory
    try:
        import fpdf as _fpdf_pkg
        bundled = Path(_fpdf_pkg.__file__).parent / "fonts"
        if (bundled / "DejaVuSans.ttf").exists():
            return bundled
    except Exception:
        pass

    # Download to project-local fonts/ folder
    FONTS_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in _DEJAVU_URLS.items():
        dest = FONTS_DIR / filename
        if not dest.exists():
            logger.info("Downloading font %s …", filename)
            urllib.request.urlretrieve(url, dest)
            logger.info("Font saved → %s", dest)

    return FONTS_DIR


def _sanitize(text: str) -> str:
    """Replace common Unicode punctuation with ASCII so Helvetica doesn't crash."""
    return (
        text
        .replace("\u2013", "-")
        .replace("\u2014", "--")
        .replace("\u2018", "'").replace("\u2019", "'")
        .replace("\u201c", '"').replace("\u201d", '"')
        .replace("\u2022", "*")
        .replace("\u2192", "->").replace("\u2190", "<-")
        .replace("\u00b0", "deg")
    )


async def markdown_file_to_pdf_bytes(markdown_path: str) -> bytes:
    """
    Reads a markdown file from disk and converts it into a PDF.
    Returns the PDF as raw bytes.
    """
    logger.info("Converting markdown to PDF: %s", markdown_path)

    with open(markdown_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # ── Load Unicode font (DejaVu) ────────────────────────────────────────────
    use_unicode = True
    try:
        font_dir = _ensure_dejavu_fonts()
        pdf.add_font("DejaVu",  style="",   fname=str(font_dir / "DejaVuSans.ttf"))
        pdf.add_font("DejaVu",  style="B",  fname=str(font_dir / "DejaVuSans-Bold.ttf"))
        pdf.add_font("DejaVu",  style="I",  fname=str(font_dir / "DejaVuSans-Oblique.ttf"))
        pdf.add_font("DejaVu",  style="BI", fname=str(font_dir / "DejaVuSans-BoldOblique.ttf"))
        font_name = "DejaVu"
        logger.info("DejaVu fonts loaded from %s", font_dir)
    except Exception as exc:
        logger.warning("DejaVu unavailable (%s) — using Helvetica + ASCII sanitiser.", exc)
        font_name = "Helvetica"
        use_unicode = False

    def set_heading(size: int) -> None:
        pdf.set_font(font_name, style="B", size=size)

    def set_body() -> None:
        pdf.set_font(font_name, size=11)

    def write(text: str, height: int = 7, markdown: bool = False) -> None:
        if not use_unicode:
            text = _sanitize(text)
        try:
            pdf.multi_cell(0, height, text=text, markdown=markdown,
                           new_x="LMARGIN", new_y="NEXT")
        except TypeError:
            pdf.multi_cell(0, height, text=text, new_x="LMARGIN", new_y="NEXT")

    set_body()

    # ── Render line by line ───────────────────────────────────────────────────
    for line in md_text.splitlines():

        if line.startswith("# "):
            set_heading(22); write(line[2:], height=12); set_body()

        elif line.startswith("## "):
            set_heading(16); write(line[3:], height=10); set_body()

        elif line.startswith("### "):
            set_heading(13); write(line[4:], height=9); set_body()

        elif line.startswith("---"):
            y = pdf.get_y()
            pdf.line(10, y, 200, y)
            pdf.ln(4)

        elif line.startswith("!["):
            match = re.search(r'\!\[.*?\]\((.*?)\)', line)
            if match:
                img_url = match.group(1)
                rel = re.sub(r'^/static/', '', img_url)
                local_path = GENERATED_DIR / rel
                if local_path.exists():
                    pdf.ln(4)
                    try:
                        pdf.image(str(local_path), w=pdf.epw)
                    except Exception as exc:
                        logger.error("Failed to embed image %s: %s", local_path, exc)
                    pdf.ln(4)

        elif line.strip() == "":
            pdf.ln(4)

        else:
            write(line, height=7, markdown=True)

    return bytes(pdf.output())
