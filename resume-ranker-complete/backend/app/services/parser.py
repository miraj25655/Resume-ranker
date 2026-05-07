"""
File Parser Service.
Extracts plain text from PDF and DOCX resume files.
Uses pdfplumber for PDFs and python-docx for DOCX files.
"""

import os
import re
import pdfplumber
import csv
from docx import Document


def extract_text(file_path: str) -> str:
    """
    Extract raw text from a PDF or DOCX file.

    Args:
        file_path: Absolute path to the file on disk.

    Returns:
        Cleaned plain-text string, or empty string on failure.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        return _extract_pdf(file_path)
    elif ext == ".docx":
        return _extract_docx(file_path)
    elif ext == ".csv":
        return _extract_csv(file_path)
    else:
        return ""


def _extract_pdf(file_path: str) -> str:
    """Extract text from a PDF file using pdfplumber."""
    text_parts = []
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        print(f"[Parser] PDF extraction error for {file_path}: {e}")

    return _clean_text("\n".join(text_parts))


def _extract_docx(file_path: str) -> str:
    """Extract text from a DOCX file using python-docx."""
    text_parts = []
    try:
        doc = Document(file_path)
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text.strip())

        # Also extract text from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text.strip():
                        text_parts.append(cell.text.strip())
    except Exception as e:
        print(f"[Parser] DOCX extraction error for {file_path}: {e}")

    return _clean_text("\n".join(text_parts))


def _extract_csv(file_path: str) -> str:
    """Extract text from a CSV file by joining all rows and columns."""
    text_parts = []
    try:
        with open(file_path, mode='r', encoding='utf-8', errors='ignore') as f:
            reader = csv.reader(f)
            for row in reader:
                # Filter out empty cells and join with space
                row_text = " ".join([cell.strip() for cell in row if cell.strip()])
                if row_text:
                    text_parts.append(row_text)
    except Exception as e:
        print(f"[Parser] CSV extraction error for {file_path}: {e}")

    return _clean_text("\n".join(text_parts))


def _clean_text(text: str) -> str:
    """
    Remove excessive whitespace and normalize the extracted text.
    """
    # Replace multiple spaces/tabs with single space
    text = re.sub(r"[ \t]+", " ", text)
    # Replace 3+ newlines with double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
