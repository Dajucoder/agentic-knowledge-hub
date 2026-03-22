from __future__ import annotations

import csv
from pathlib import Path

from app.services.llm import LLMService
from app.utils.text import normalize_text


class DocumentParser:
    def __init__(self) -> None:
        self.llm = LLMService()

    def parse(self, path: str) -> list[dict]:
        file_path = Path(path)
        suffix = file_path.suffix.lower()

        if suffix in {".txt", ".md"}:
            return [{"page": 1, "type": "text", "content": file_path.read_text(encoding="utf-8")}]
        if suffix == ".csv":
            rows: list[str] = []
            with file_path.open("r", encoding="utf-8") as handle:
                reader = csv.reader(handle)
                for row in reader:
                    rows.append(" | ".join(row))
            return [{"page": 1, "type": "table", "content": "\n".join(rows)}]
        if suffix == ".pdf":
            return self._parse_pdf(file_path)
        if suffix in {".png", ".jpg", ".jpeg"}:
            return self._parse_image(file_path)
        return [{"page": 1, "type": "text", "content": file_path.read_text(encoding="utf-8", errors="ignore")}]

    def _parse_pdf(self, path: Path) -> list[dict]:
        pages: list[dict] = []
        rendered_pages: list[dict] = []
        try:
            import fitz

            with fitz.open(path) as doc:
                for idx, page in enumerate(doc, start=1):
                    text = normalize_text(page.get_text("text"))
                    if text:
                        pages.append({"page": idx, "type": "text", "content": text})
                    elif self.llm._build_client() is not None:
                        pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
                        image_path = path.with_name(f"{path.stem}-page-{idx}.png")
                        pix.save(str(image_path))
                        content = self.llm.describe_image(str(image_path))
                        try:
                            image_path.unlink(missing_ok=True)
                        except Exception:
                            pass
                        rendered_pages.append(
                            {
                                "page": idx,
                                "type": "image",
                                "content": content,
                            }
                        )
            if pages:
                return pages + rendered_pages
            if rendered_pages:
                return rendered_pages
        except Exception:
            pass

        try:
            import pdfplumber

            with pdfplumber.open(path) as pdf:
                for idx, page in enumerate(pdf.pages, start=1):
                    text = normalize_text(page.extract_text() or "")
                    if text:
                        pages.append({"page": idx, "type": "text", "content": text})
            if pages:
                return pages
        except Exception:
            pass

        try:
            from unstructured.partition.pdf import partition_pdf

            elements = partition_pdf(filename=str(path))
            content = "\n".join(normalize_text(str(item)) for item in elements if str(item).strip())
            if content:
                return [{"page": 1, "type": "text", "content": content}]
        except Exception:
            pass

        return [{"page": 1, "type": "text", "content": ""}]

    def _parse_image(self, path: Path) -> list[dict]:
        description = self.llm.describe_image(str(path))
        return [{"page": 1, "type": "image", "content": description}]
