#!/usr/bin/env python3
"""Comprueba metadatos básicos de las páginas HTML del repositorio."""

from __future__ import annotations

import json
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP_DIRS = {".git", ".github", "node_modules"}

# Páginas especiales: se validan idioma, charset, viewport y título,
# pero no se exige descripción ni canonical.
SPECIAL_PAGES = {
    "404.html",
    "privacidad-colaboradores.html",
    "funerarias.html",
}


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doctype = False
        self.html_lang = ""
        self.charset = ""
        self.viewport = ""
        self.description = ""
        self.canonical = ""
        self.robots = ""
        self.title_parts: list[str] = []
        self._in_title = False
        self.h1_count = 0

    def handle_decl(self, decl: str) -> None:
        if decl.lower().startswith("doctype"):
            self.doctype = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = {key.lower(): (value or "") for key, value in attrs}
        if tag == "html":
            self.html_lang = data.get("lang", "").strip()
        elif tag == "meta":
            if "charset" in data:
                self.charset = data.get("charset", "").strip()
            name = data.get("name", "").lower()
            if name == "viewport":
                self.viewport = data.get("content", "").strip()
            elif name == "description":
                self.description = data.get("content", "").strip()
            elif name == "robots":
                self.robots = data.get("content", "").strip().lower()
            http_equiv = data.get("http-equiv", "").lower()
            if http_equiv == "content-type" and "charset=" in data.get("content", "").lower():
                self.charset = data.get("content", "")
        elif tag == "link" and data.get("rel", "").lower() == "canonical":
            self.canonical = data.get("href", "").strip()
        elif tag == "title":
            self._in_title = True
        elif tag == "h1":
            self.h1_count += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)

    @property
    def title(self) -> str:
        return " ".join(part.strip() for part in self.title_parts).strip()


def html_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*.html"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        files.append(path)
    return sorted(files)


def check_page(path: Path) -> dict:
    rel = path.relative_to(ROOT).as_posix()
    raw = path.read_bytes()
    parser = PageParser()
    parser.feed(raw.decode("utf-8-sig"))
    errors: list[str] = []
    warnings: list[str] = []

    if raw.startswith(b"\xef\xbb\xbf"):
        warnings.append("El archivo empieza con una marca BOM UTF-8; conviene guardarlo sin BOM.")
    if not parser.doctype:
        errors.append("Falta la declaración <!DOCTYPE html>.")
    if not parser.html_lang:
        errors.append("Falta el atributo lang en <html>.")
    if not parser.charset:
        errors.append("Falta la etiqueta meta charset.")
    if not parser.viewport:
        errors.append("Falta la etiqueta meta viewport.")
    if not parser.title:
        errors.append("Falta un título <title> no vacío.")
    elif len(parser.title) > 70:
        warnings.append(
            f"El título tiene {len(parser.title)} caracteres; Google suele recortar a partir de ~60-70."
        )

    special = rel in SPECIAL_PAGES or "noindex" in parser.robots
    if not special:
        if not parser.description:
            errors.append("Falta la meta description.")
        elif len(parser.description) < 50:
            warnings.append("La meta description es demasiado corta.")
        elif len(parser.description) > 170:
            warnings.append(
                f"La meta description tiene {len(parser.description)} caracteres; conviene dejarla por debajo de 160."
            )
        if not parser.canonical:
            warnings.append("Falta el enlace canonical.")
        if parser.h1_count == 0:
            warnings.append("La página no tiene un encabezado <h1>.")
        elif parser.h1_count > 1:
            warnings.append(f"La página tiene {parser.h1_count} encabezados <h1>.")
    elif rel == "funerarias.html":
        if not parser.description:
            warnings.append(
                "Página antigua redirigida en producción: no tiene meta description ni canonical."
            )

    return {
        "file": rel,
        "title": parser.title,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    results = [check_page(path) for path in html_files()]
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("metadatos.json")
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    error_count = sum(len(item["errors"]) for item in results)
    warning_count = sum(len(item["warnings"]) for item in results)
    print(f"Páginas revisadas: {len(results)}")
    print(f"Errores de metadatos: {error_count}")
    print(f"Avisos de metadatos: {warning_count}")
    for item in results:
        for message in item["errors"]:
            print(f"ERROR {item['file']}: {message}")
        for message in item["warnings"]:
            print(f"AVISO {item['file']}: {message}")
    return 1 if error_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
