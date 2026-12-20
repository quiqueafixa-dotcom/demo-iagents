#!/usr/bin/env python3
"""Genera un resumen en español del comprobador de enlaces."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def clean_path(source: str) -> str:
    return source.replace("\\", "/").replace("/workspace/", "").lstrip("./")


def status_text(entry: dict) -> str:
    status = entry.get("status") or {}
    if isinstance(status, dict):
        return status.get("text") or str(status.get("code") or "error")
    return str(status)


def main() -> int:
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    summary_path = Path(sys.argv[2])

    error_map = report.get("error_map") or {}
    timeout_map = report.get("timeout_map") or {}
    broken = []
    for source, entries in error_map.items():
        for entry in entries:
            broken.append(
                {
                    "file": clean_path(source),
                    "url": entry.get("url", ""),
                    "status": status_text(entry),
                    "line": (entry.get("span") or {}).get("line"),
                }
            )
    for source, entries in timeout_map.items():
        for entry in entries:
            broken.append(
                {
                    "file": clean_path(source),
                    "url": entry.get("url", ""),
                    "status": "Tiempo de espera agotado",
                    "line": (entry.get("span") or {}).get("line"),
                }
            )

    lines = [
        "## Comprobación de enlaces",
        "",
        "Se revisan los enlaces internos de las páginas HTML, los subdominios de iAgents Digital y los enlaces externos principales.",
        "LinkedIn, Facebook, Instagram, X/Twitter y WhatsApp (`wa.me`) se omiten porque suelen bloquear comprobaciones automáticas.",
        "",
        f"- Enlaces revisados: **{report.get('total', 0)}**",
        f"- Enlaces únicos: **{report.get('unique', 0)}**",
        f"- Correctos: **{report.get('successful', 0)}**",
        f"- Omitidos a propósito: **{report.get('excludes', 0)}**",
        f"- Rotos o con error: **{len(broken)}**",
        "",
    ]

    if not broken:
        lines.append("No se han encontrado enlaces rotos.")
        lines.append("")
    else:
        lines.append("### Enlaces que hay que revisar")
        lines.append("")
        for item in broken:
            location = f"`{item['file']}`"
            if item["line"]:
                location += f" (línea {item['line']})"
            lines.append(f"- {location}: `{item['url']}` → {item['status']}")
        lines.append("")
        lines.append("### Qué hacer")
        lines.append("")
        lines.append("- Si el enlace es interno, corregir la ruta o restaurar el archivo que falta.")
        lines.append("- Si es un formulario o un subdominio, comprobar que sigue publicado.")
        lines.append("- Si es una web externa, actualizar o retirar el enlace.")
        lines.append("")

    lines.extend(
        [
            "### Cómo leer el resultado",
            "",
            "- Un enlace roto hace fallar esta comprobación para que no pase desapercibido.",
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
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
