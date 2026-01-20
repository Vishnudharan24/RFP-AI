import pdfplumber
import re
from typing import Dict, Any, List
from uuid import uuid4

def extract_words_from_page(page):
    return page.extract_words(
        use_text_flow=True,
        keep_blank_chars=False
    )

def group_into_paragraphs(words, y_threshold=5):
    paragraphs = []
    current = []

    for w in words:
        if not current:
            current.append(w)
            continue

        prev = current[-1]
        same_line: bool = abs(w["top"] - prev["top"]) < y_threshold

        if same_line:
            current.append(w)
        else:
            paragraphs.append(current)
            current = [w]

    if current:
        paragraphs.append(current)

    return paragraphs

def is_bullet(text):
    return bool(
        re.match(r"^(\•|\-|\–|\d+\.|[a-zA-Z]\)|\([ivx]+\))\s+", text)
    )

def classify_table_type(table):
    """Classify table type based on header row content"""
    if not table or len(table) == 0:
        return "unknown"

    # Get first row (header) and normalize
    header_text = " ".join([str(cell).lower() if cell else "" for cell in table[0]])

    # Classification rules
    if any(keyword in header_text for keyword in ["score", "points", "rating", "evaluation"]):
        return "scoring"
    elif any(keyword in header_text for keyword in ["schedule", "timeline", "date", "milestone"]):
        return "timeline"
    elif any(keyword in header_text for keyword in ["price", "cost", "budget", "fee"]):
        return "pricing"
    elif any(keyword in header_text for keyword in ["requirement", "criteria", "specification"]):
        return "requirements"
    else:
        return "general"

def extract_tables_from_page(page, page_number, blocks, global_order):
    """Extract tables from a page and add them to blocks"""
    tables = page.extract_tables()

    for table_idx, table in enumerate(tables):
        # Classify table type once per table
        table_type = classify_table_type(table)

        for row_idx, row in enumerate(table):
            # Clean cell values
            cells = [str(cell).strip() if cell else "" for cell in row]

            # Normalize cells by replacing line breaks with spaces
            cells_normalized = [" ".join(cell.split()) for cell in cells]

            blocks.append({
                "block_id": uuid4(),
                "block_type": "table_row",
                "page": page_number,
                "table_index": table_idx,
                "row_index": row_idx,
                "order": global_order,
                "is_header": row_idx == 0,
                "table_type": table_type,
                "cells": cells,
                "cells_normalized": cells_normalized,
                "text": " | ".join(cells)
            })
            global_order += 1

    return global_order

def is_heading(text):
    return (
        text.isupper() or
        re.match(r"^\d+(\.\d+)*\s+", text)
    )

def add_text_block(blocks, paragraph_text, block_type, page_number, current_section, bbox, global_order):
    """Helper function to add a text block"""
    blocks.append({

        "block_id": uuid4(),
        "text": paragraph_text,
        "block_type": block_type,
        "page": page_number,
        "section": current_section,
        "bbox": bbox,
        "order": global_order
    })
    return global_order + 1

def parse_pdf(pdf_path: str):
    """
    Main function to parse PDF and extract structured blocks

    Args:
        pdf_path: Path to the PDF file

    Returns:
        List of block dictionaries containing text, metadata, and structure info
    """
    blocks = []
    global_order = 0
    current_section = None

    with pdfplumber.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            # Extract words from page
            words = extract_words_from_page(page)

            if not words:
                continue

            # Group words into lines
            lines = group_into_paragraphs(words, y_threshold=5)

            # Process each line
            for line_words in lines:
                # Combine words into text
                paragraph_text = " ".join(w["text"] for w in line_words)

                # Calculate bounding box
                bbox = {
                    "x0": min(w["x0"] for w in line_words),
                    "y0": min(w["top"] for w in line_words),
                    "x1": max(w["x1"] for w in line_words),
                    "y1": max(w["bottom"] for w in line_words)
                }

                # Determine block type
                if is_heading(paragraph_text):
                    block_type = "heading"
                    current_section = paragraph_text
                elif is_bullet(paragraph_text):
                    block_type = "bullet"
                else:
                    block_type = "paragraph"

                # Add text block
                global_order = add_text_block(
                    blocks, 
                    paragraph_text, 
                    block_type, 
                    page_number, 
                    current_section, 
                    bbox, 
                    global_order
                )

            # Extract tables from page
            global_order = extract_tables_from_page(page, page_number, blocks, global_order)

    return blocks

if __name__ == "__main__":
    import json

    input_file = input("Enter the input filepath : ")
    output_file = input("Enter the output filepath : ")

    # Parse the PDF
    blocks = parse_pdf(input_file)

    # Save result in json
    with open(output_file, "w") as f:
        json.dump(blocks, f, indent=4, default=str)

    # Display results
    print(f"Total blocks extracted: {len(blocks)}")
    print("\nFirst 5 blocks:")
    for i, block in enumerate(blocks[:5]):
        print(f"\n--- Block {i+1} ---")
        print(f"Type: {block['block_type']}")
        print(f"Page: {block['page']}")
        print(f"Text: {block['text'][:100]}...") 

