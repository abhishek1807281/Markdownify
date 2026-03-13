import os
import re
import asyncio
import base64
from pathlib import Path
from markitdown import MarkItDown
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ── Directories ──────────────────────────────────────────
IMAGES_DIR = Path("../extracted_images")
IMAGES_DIR.mkdir(exist_ok=True)


def get_converter():
    """Purely local MarkItDown converter (no LLM)."""
    return MarkItDown()


def get_openai_client():
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


# ── Image extraction & description ──────────────────────

def extract_images_from_pdf(pdf_path: str, session_id: str) -> list[dict]:
    """
    Extract all images from a PDF using PyMuPDF.
    Returns list of {page, index, path, description}.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("PyMuPDF not installed — skipping image extraction.")
        return []

    images = []
    doc = fitz.open(pdf_path)
    img_dir = IMAGES_DIR / session_id
    img_dir.mkdir(exist_ok=True)

    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        image_list = page.get_images(full=True)

        for img_idx, img_info in enumerate(image_list):
            xref = img_info[0]
            try:
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]

                # Skip tiny images (likely icons/bullets, < 5KB)
                if len(image_bytes) < 5000:
                    continue

                img_filename = f"page{page_num + 1}_img{img_idx + 1}.{image_ext}"
                img_path = img_dir / img_filename

                with open(img_path, "wb") as f:
                    f.write(image_bytes)

                images.append({
                    "page": page_num + 1,
                    "index": img_idx + 1,
                    "path": str(img_path),
                    "ext": image_ext,
                    "bytes": image_bytes,
                })
            except Exception as e:
                print(f"  ⚠ Failed to extract image xref={xref} on page {page_num + 1}: {e}")

    doc.close()
    return images


def describe_image(image_bytes: bytes, ext: str) -> str:
    """
    Use GPT-4o vision to describe an image.
    Returns a text description for embedding in Markdown.
    """
    try:
        client = get_openai_client()
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Describe this image in detail for a document analyst. "
                                "If it's a chart or graph, extract ALL data points, labels, values, and trends. "
                                "If it's a diagram, describe the structure and relationships. "
                                "If it's a photo, describe what it shows. "
                                "Be thorough — this description will replace the image in a text-only document."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}"},
                        },
                    ],
                }
            ],
            max_tokens=1000,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"  ⚠ Vision description failed: {e}")
        return "[Image could not be described]"


# ── Table extraction ────────────────────────────────────

def extract_tables_from_pdf(pdf_path: str) -> dict[int, list[str]]:
    """
    Extract tables from a PDF using pdfplumber.
    Returns {page_number: [markdown_table_1, markdown_table_2, ...]}.
    """
    try:
        import pdfplumber
    except ImportError:
        print("pdfplumber not installed — skipping table extraction.")
        return {}

    tables_by_page = {}

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            if not tables:
                continue

            md_tables = []
            for table in tables:
                if not table or len(table) < 2:
                    continue

                # Clean cells: replace None with empty string
                cleaned = []
                for row in table:
                    cleaned.append([str(cell).strip() if cell else "" for cell in row])

                # Build Markdown table
                header = cleaned[0]
                md = "| " + " | ".join(header) + " |\n"
                md += "| " + " | ".join(["---"] * len(header)) + " |\n"
                for row in cleaned[1:]:
                    # Pad row if shorter than header
                    while len(row) < len(header):
                        row.append("")
                    md += "| " + " | ".join(row[:len(header)]) + " |\n"

                md_tables.append(md)

            if md_tables:
                tables_by_page[page_num + 1] = md_tables

    return tables_by_page


# ── Main enriched conversion ────────────────────────────

async def convert_to_markdown(source: str, session_id: str = "") -> str:
    """
    Enhanced conversion pipeline:
    1. Basic text → Markdown (MarkItDown)
    2. Extract & describe images (PyMuPDF + GPT-4o Vision)
    3. Extract tables (pdfplumber) and insert clean Markdown tables
    
    Returns a single, rich Markdown string.
    """
    source_path = Path(source)
    ext = source_path.suffix.lower()
    is_pdf = ext == ".pdf"

    loop = asyncio.get_event_loop()

    # ── Step 1: Base text conversion ──
    def _run_base_conversion():
        md_engine = get_converter()
        result = md_engine.convert(source)
        return result.text_content

    print(f"📄 Converting: {source}")
    base_markdown = await loop.run_in_executor(None, _run_base_conversion)

    if not is_pdf:
        # For non-PDFs, base conversion is sufficient
        return base_markdown

    # ── Step 2: Extract and describe images (PDF only) ──
    image_sections = []
    if session_id:
        def _extract_images():
            return extract_images_from_pdf(source, session_id)

        images = await loop.run_in_executor(None, _extract_images)

        if images:
            print(f"  🖼️ Found {len(images)} images — describing with Vision...")
            for img in images:
                desc = await loop.run_in_executor(
                    None,
                    lambda b=img["bytes"], e=img["ext"]: describe_image(b, e)
                )
                section = (
                    f"\n\n---\n"
                    f"**[Extracted Image — Page {img['page']}, Image {img['index']}]**\n\n"
                    f"{desc}\n\n"
                    f"---\n"
                )
                image_sections.append({"page": img["page"], "content": section})
            print(f"  ✅ All images described.")

    # ── Step 3: Extract tables (PDF only) ──
    def _extract_tables():
        return extract_tables_from_pdf(source)

    tables_by_page = await loop.run_in_executor(None, _extract_tables)

    if tables_by_page:
        print(f"  📊 Found tables on {len(tables_by_page)} pages.")

    # ── Step 4: Assemble enriched Markdown ──
    enriched = base_markdown

    # Append extracted tables at the end, grouped by page
    if tables_by_page:
        enriched += "\n\n---\n## 📊 Extracted Tables\n"
        for page_num in sorted(tables_by_page.keys()):
            enriched += f"\n### Tables from Page {page_num}\n\n"
            for table_md in tables_by_page[page_num]:
                enriched += table_md + "\n"

    # Append image descriptions at the end, grouped by page
    if image_sections:
        enriched += "\n\n---\n## 🖼️ Extracted Image Descriptions\n"
        for img_sec in sorted(image_sections, key=lambda x: x["page"]):
            enriched += img_sec["content"]

    return enriched
