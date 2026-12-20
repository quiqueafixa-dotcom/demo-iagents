#!/usr/bin/env python3
"""Genera un resumen en español de la validación HTML y de metadatos."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

RULE_ES = {
    "close-order": "Hay etiquetas mal cerradas o cruzadas.",
    "void-content": "Una etiqueta vacía tiene contenido que no debería tener.",
    "element-permitted-content": "Hay un elemento dentro de otro que HTML no permite.",
    "element-required-attributes": "Falta un atributo obligatorio en una etiqueta.",
    "no-dup-id": "Hay identificadores id repetidos.",
    "missing-doctype": "Falta la declaración DOCTYPE.",
    "heading-level": "Los encabezados saltan de nivel (por ejemplo, de h2 a h4).",
    "input-missing-label": "Un campo de formulario no tiene etiqueta asociada.",
    "valid-autocomplete": "El valor autocomplete de un campo no es válido.",
    "attr-quotes": "Hay atributos sin comillas o con un estilo inconsistente.",
}


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def relpath(file_path: str) -> str:
    path = Path(file_path)
    workspace = os.environ.get("GITHUB_WORKSPACE")
    candidates = [Path.cwd()]
    if workspace:
        candidates.append(Path(workspace))
    for root in candidates:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
    marker = "/workspace/"
    if marker in file_path:
        return file_path.split(marker, 1)[1]
    return path.as_posix().lstrip("./")


def main() -> int:
    html_report = load_json(Path(sys.argv[1]), [])
    meta_report = load_json(Path(sys.argv[2]), [])
    summary_path = Path(sys.argv[3])

    html_errors = []
    html_warnings = []
    for page in html_report:
        file_name = relpath(page.get("filePath", ""))
        for message in page.get("messages", []):
            item = {
                "file": file_name,
                "line": message.get("line"),
                "rule": message.get("ruleId", ""),
                "text": message.get("message", ""),
                "severity": message.get("severity", 2),
            }
            if item["severity"] >= 2:
                html_errors.append(item)
            else:
                html_warnings.append(item)

    meta_errors = []
    meta_warnings = []
    for page in meta_report:
        for text in page.get("errors", []):
            meta_errors.append({"file": page["file"], "text": text})
        for text in page.get("warnings", []):
            meta_warnings.append({"file": page["file"], "text": text})

    lines = [
        "## Validación de HTML y metadatos",
        "",
        "Esta comprobación revisa que las páginas estén bien formadas y tengan los datos básicos que necesitan el navegador y Google.",
        "",
        f"- Páginas revisadas: **{len(meta_report)}**",
        f"- Errores de HTML: **{len(html_errors)}**",
        f"- Avisos de HTML: **{len(html_warnings)}**",
        f"- Errores de metadatos: **{len(meta_errors)}**",
        f"- Avisos de metadatos: **{len(meta_warnings)}**",
        "",
    ]

    if not html_errors and not meta_errors:
        lines.append("No se han encontrado errores graves de sintaxis ni metadatos básicos ausentes.")
        lines.append("")
    else:
        lines.append("### Qué hay que corregir")
        lines.append("")
        for item in html_errors:
            hint = RULE_ES.get(item["rule"], item["text"])
            lines.append(
                f"- `{item['file']}` (línea {item['line']}): {hint} Detalle técnico: {item['text']}"
            )
        for item in meta_errors:
            lines.append(f"- `{item['file']}`: {item['text']}")
        lines.append("")

    improvements = []
    rule_counts = Counter(item["rule"] for item in html_warnings + html_errors)
    if rule_counts.get("element-required-attributes"):
        improvements.append(
            "Añadir un atributo `title` al iframe oculto de Google Tag Manager, por ejemplo `title=\"Google Tag Manager\"`. Así la página cumple HTML y es más accesible."
        )
    if rule_counts.get("element-permitted-content"):
        improvements.append(
            "En el formulario de valoración, el botón de envío contiene un `<div>`. Conviene cambiarlo por un `<span>` para que el HTML sea válido."
        )
    if rule_counts.get("input-missing-label"):
        improvements.append(
            "Asociar cada campo del formulario de valoración con una etiqueta visible o un `aria-label`. Facilita el uso con lectores de pantalla."
        )
    if rule_counts.get("heading-level"):
        improvements.append(
            "En `funerarias.html`, revisar el orden de los encabezados para no saltar niveles."
        )
    if any("canonical" in item["text"] for item in meta_warnings):
        improvements.append(
            "Añadir enlace canonical en las páginas legales (`aviso-legal.html`, `privacidad.html`, `cookies.html` y `condiciones.html`) para indicar a Google la URL oficial."
        )
    if any("BOM" in item["text"] for item in meta_warnings):
        improvements.append(
            "Guardar `valoracion.html` y `deploy-clinicas/index.html` sin marca BOM UTF-8."
        )
    if any("description" in item["text"].lower() for item in meta_warnings):
        improvements.append(
            "Completar la meta description de las páginas que aún no la tienen, sobre todo si vuelven a publicarse."
        )

    if html_warnings or meta_warnings or improvements:
        lines.append("### Mejoras recomendadas")
        lines.append("")
        for text in improvements:
            lines.append(f"- {text}")
        if html_warnings:
            lines.append("")
            lines.append("Avisos de HTML:")
            for item in html_warnings[:20]:
                hint = RULE_ES.get(item["rule"], item["text"])
                lines.append(f"- `{item['file']}` (línea {item['line']}): {hint}")
            if len(html_warnings) > 20:
                lines.append(f"- … y {len(html_warnings) - 20} avisos más en el informe completo.")
        if meta_warnings:
            lines.append("")
            lines.append("Avisos de metadatos:")
            for item in meta_warnings:
                lines.append(f"- `{item['file']}`: {item['text']}")
        lines.append("")

    lines.extend(
        [
            "### Cómo leer el resultado",
            "",
            "- Un **error** indica un problema real de HTML o un metadato básico que falta.",
            "- Un **aviso** no impide publicar, pero señala una mejora concreta.",
            "- El informe completo queda guardado como artefacto de esta ejecución.",
            "",
        ]
    )

    summary_path.write_text("\n".join(lines), encoding="utf-8")
    github_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary:
        with open(github_summary, "a", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")

    print(summary_path.read_text(encoding="utf-8"))
    return 1 if html_errors or meta_errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
