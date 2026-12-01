from pathlib import Path
import re
import unicodedata
import fitz  # PyMuPDF

FRONT_MATTER_KEYWORDS = {
    "cover", "title page", "copyright", "dedication", "contents",
    "table of contents", "epigraph", "maps", "map", "foreword",
    "preface", "introduction", "dramatis personae", "cast of characters",
    "praise", "acclaim", "reviews", "critical acclaim", "advance praise",
    "what people are saying", "blurbs", "front matter", "half title",
}

BACK_MATTER_KEYWORDS = {
    "acknowledgments", "acknowledgements", "about the author",
    "also by", "other books", "preview", "excerpt", "sneak peek",
    "glossary", "appendix", "appendices", "index", "bibliography",
    "notes", "colophon", "credits", "praise", "reviews", "reading group guide",
}


def detect_story_page_range(doc: fitz.Document) -> tuple[int, int]:
    """Automatically detects 1-indexed (start_page, end_page) for the main narrative."""
    total_pages = len(doc)
    toc = doc.get_toc()  # Returns [[level, title, page_1_indexed], ...]

    # Tier 1: Use embedded PDF bookmarks / Table of Contents if present
    if toc:
        start_page = 1
        end_page = total_pages

        for _, title, page_num in toc:
            clean_title = re.sub(r"[^a-z0-9\s]", "", title.lower()).strip()
            if not clean_title:
                continue
            if any(kw == clean_title or clean_title.startswith(kw + " ") for kw in FRONT_MATTER_KEYWORDS):
                continue
            # First non-front-matter entry (e.g., "Prologue", "Chapter 1", "I", "Part One")
            start_page = max(1, page_num)
            break

        for _, title, page_num in toc:
            if page_num <= start_page:
                continue
            clean_title = re.sub(r"[^a-z0-9\s]", "", title.lower()).strip()
            if any(kw == clean_title or clean_title.startswith(kw) for kw in BACK_MATTER_KEYWORDS):
                end_page = max(start_page, page_num - 1)
                break

        return start_page, end_page

    # Tier 2: Heuristic fallback when PDF has no embedded ToC
    start_page = 1
    for idx in range(min(25, total_pages)):
        text = doc[idx].get_text("text")
        lower_text = text.lower()
        # Skip copyright, ISBN, and Table of Contents pages
        if any(marker in lower_text for marker in ("isbn", "all rights reserved", "table of contents", "printed in")):
            continue
        # Look for explicit chapter/prologue headers or dense narrative prose (>150 words)
        if re.search(r"(?im)^\s*(prologue|chapter\s+(1|one|i)\b|part\s+(1|one|i)\b)", text) or len(text.split()) > 150:
            start_page = idx + 1
            break

    end_page = total_pages
    for idx in range(total_pages - 1, max(start_page, total_pages - 25), -1):
        lines = [line.strip().lower() for line in doc[idx].get_text("text").splitlines() if line.strip()]
        first_lines = " ".join(lines[:3])
        if any(kw in first_lines for kw in BACK_MATTER_KEYWORDS):
            end_page = idx  # Page before this back-matter section
        elif len(" ".join(lines).split()) > 120:
            # Stop trimming once we hit a dense narrative page
            break

    return start_page, end_page


def extract_single_pdf(
    pdf_path: Path,
    header_margin_ratio: float = 0.08,
    footer_margin_ratio: float = 0.92,
) -> str:
    doc = fitz.open(pdf_path)
    start_page, end_page = detect_story_page_range(doc)

    raw_pages: list[str] = []

    for page_idx in range(start_page - 1, end_page):
        page = doc[page_idx]
        page_height = page.rect.height
        top_cutoff = page_height * header_margin_ratio
        bottom_cutoff = page_height * footer_margin_ratio

        blocks = page.get_text("blocks")
        page_lines: list[str] = []

        for x0, y0, x1, y1, text, _, block_type in blocks:
            if block_type != 0:
                continue
            if y0 < top_cutoff or y1 > bottom_cutoff:
                continue

            cleaned_block = text.strip()
            if re.fullmatch(r"[\divxlcIVXLC\-–—\s]+", cleaned_block):
                continue

            page_lines.append(cleaned_block)

        raw_pages.append("\n\n".join(page_lines))

    doc.close()

    full_text = "\n\n".join(raw_pages)
    full_text = unicodedata.normalize("NFKC", full_text)
    full_text = re.sub(r"([a-zA-Z])-\s*\n\s*([a-zA-Z])", r"\1\2", full_text)

    paragraphs = re.split(r"\n{2,}", full_text)
    cleaned_paragraphs: list[str] = []

    for para in paragraphs:
        joined = re.sub(r"\s*\n\s*", " ", para).strip()
        joined = re.sub(r"\s{2,}", " ", joined)

        if len(joined) < 25 and joined.isupper():
            continue
        if joined:
            cleaned_paragraphs.append(joined)

    print(
        f"  [OK] {pdf_path.name} (pages {start_page}–{end_page}): "
        f"{len(cleaned_paragraphs):,} paragraphs"
    )
    return "\n\n".join(cleaned_paragraphs)


def folder_pdfs_to_clean_txt(input_dir: str, output_txt_path: str) -> None:
    pdf_files = sorted(Path(input_dir).glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No .pdf files found in {input_dir}")

    all_books_text: list[str] = []

    for pdf_path in pdf_files:
        book_text = extract_single_pdf(pdf_path=pdf_path)
        if book_text:
            all_books_text.append(book_text)

    combined_corpus = "\n\n===BOOK_BOUNDARY===\n\n".join(all_books_text)

    with open(output_txt_path, "w", encoding="utf-8") as f:
        f.write(combined_corpus)

    print(
        f"\nCombined {len(all_books_text)} PDFs -> {output_txt_path} "
        f"({len(combined_corpus.split()):,} total words)"
    )


if __name__ == "__main__":
    folder_pdfs_to_clean_txt(
        input_dir="./books",
        output_txt_path="cleaned_novel.txt",
    )