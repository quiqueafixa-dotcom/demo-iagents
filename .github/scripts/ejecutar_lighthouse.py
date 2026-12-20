#!/usr/bin/env python3
"""Sirve el sitio en local, ejecuta Lighthouse y redacta un resumen en español."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "lighthouse-report"
PORT = 8080
PAGES = [
    ("Inicio", f"http://127.0.0.1:{PORT}/"),
    ("Blog", f"http://127.0.0.1:{PORT}/blog.html"),
    ("Artículo del blog", f"http://127.0.0.1:{PORT}/blog-leads-5-minutos.html"),
    ("Aviso legal", f"http://127.0.0.1:{PORT}/aviso-legal.html"),
    ("Landing Costera", f"http://127.0.0.1:{PORT}/landing-captacion-costera.html"),
    ("Formulario de valoración", f"http://127.0.0.1:{PORT}/valoracion.html"),
]
CATEGORIES = [
    ("performance", "Rendimiento"),
    ("accessibility", "Accesibilidad"),
    ("best-practices", "Buenas prácticas"),
    ("seo", "SEO"),
]
AUDIT_ES = {
    "largest-contentful-paint": "La imagen o el bloque principal tarda demasiado en aparecer. Conviene comprimir la imagen hero y priorizar su carga.",
    "first-contentful-paint": "El primer contenido visible tarda en pintarse. Reduce CSS o JavaScript que bloquee el inicio.",
    "cumulative-layout-shift": "Hay elementos que se mueven al cargar. Reserva el espacio de imágenes y banners.",
    "total-blocking-time": "Hay scripts que bloquean la página. Retrasa los que no sean imprescindibles.",
    "speed-index": "La página tarda en mostrar el contenido principal. Optimiza imágenes y recursos críticos.",
    "interactive": "La página tarda en quedar lista para usarse.",
    "render-blocking-resources": "Hay CSS o JavaScript que retrasan el primer pintado. Carga primero solo lo imprescindible.",
    "unused-css-rules": "Se descarga CSS que esta página no usa. Separa estilos por página cuando sea posible.",
    "unused-javascript": "Se descarga JavaScript que no se usa en esta visita. Retrasa etiquetas de analítica hasta el consentimiento.",
    "uses-optimized-images": "Hay imágenes que se pueden comprimir más.",
    "modern-image-formats": "Algunas imágenes podrían servirse en WebP o AVIF para pesar menos.",
    "uses-responsive-images": "Algunas imágenes se envían más grandes de lo necesario para móvil.",
    "offscreen-images": "Conviene aplazar la carga de imágenes que no se ven al abrir la página.",
    "efficient-animated-content": "Hay animaciones o vídeos que pesan demasiado.",
    "uses-text-compression": "El servidor de prueba no comprime el texto. En producción, nginx ya tiene gzip; conviene confirmarlo también en el hosting real.",
    "uses-long-cache-ttl": "Los archivos estáticos deberían cachearse más tiempo en el navegador.",
    "server-response-time": "El servidor tarda en responder.",
    "font-display": "Las fuentes deberían usar `font-display: swap` para mostrar texto mientras cargan.",
    "color-contrast": "Hay textos con poco contraste respecto al fondo.",
    "image-alt": "Hay imágenes sin texto alternativo.",
    "link-name": "Hay enlaces sin un texto comprensible.",
    "button-name": "Hay botones sin un nombre accesible.",
    "label": "Hay campos de formulario sin etiqueta.",
    "heading-order": "Los encabezados no siguen un orden lógico.",
    "html-has-lang": "Falta el idioma de la página.",
    "meta-description": "Falta la meta description.",
    "document-title": "Falta el título de la página.",
    "cache-insight": "Los archivos estáticos deberían cachearse más tiempo en el navegador. En la prueba local esto puede salir peor que en producción.",
    "image-delivery-insight": "Hay imágenes que se pueden servir más ligeras o en un formato más eficiente.",
    "lcp-discovery-insight": "La imagen principal tarda en descubrirse. Conviene declararla pronto y no retrasar su carga.",
    "network-dependency-tree-insight": "Hay recursos encadenados que retrasan la carga. Reduce dependencias críticas al inicio.",
    "render-blocking-insight": "Hay CSS o JavaScript que retrasan el primer pintado. Carga primero solo lo imprescindible.",
    "document-latency-insight": "El documento tarda en llegar. En la prueba local el servidor es sencillo; en producción conviene confirmar el tiempo de respuesta real.",
    "unsized-images": "Algunas imágenes no tienen ancho y alto explícitos, lo que puede provocar saltos visuales.",
    "unminified-css": "El CSS se puede minificar para que pese menos.",
    "unminified-javascript": "El JavaScript se puede minificar para que pese menos.",
    "select-name": "Hay desplegables del formulario sin una etiqueta asociada.",
    "landmark-one-main": "La página no tiene una zona principal `<main>`, lo que dificulta la navegación con lectores de pantalla.",
    "bf-cache": "La página impide restaurarse al usar Atrás/Adelante. Revisa scripts que bloqueen esa caché del navegador.",
    "crawlable-anchors": "Hay enlaces que Google no puede rastrear bien.",
    "is-crawlable": "La página está bloqueada para los buscadores.",
    "robots-txt": "Hay un problema con robots.txt.",
    "canonical": "Revisa el enlace canonical.",
    "hreflang": "Revisa las etiquetas de idioma hreflang.",
    "errors-in-console": "La página muestra errores en la consola del navegador.",
    "inspector-issues": "El navegador detectó problemas al cargar la página.",
    "csp-xss": "Falta una política de seguridad de contenidos más estricta.",
    "third-party-cookies": "Hay cookies de terceros que conviene revisar.",
    "bootup-time": "JavaScript tarda demasiado en ejecutarse al abrir la página.",
    "mainthread-work-breakdown": "El navegador trabaja demasiado en el hilo principal al cargar.",
    "dom-size": "La página tiene demasiados elementos HTML.",
    "duplicated-javascript": "Hay JavaScript duplicado.",
    "legacy-javascript": "Se envía JavaScript antiguo a navegadores modernos.",
    "uses-rel-preconnect": "Conviene preconectar a los orígenes externos más importantes.",
    "prioritize-lcp-image": "La imagen principal debería cargarse con prioridad.",
    "lcp-lazy-loaded": "La imagen principal no debería cargarse en diferido.",
    "target-size": "Hay botones o enlaces demasiado pequeños para pulsarlos bien en el móvil.",
    "tap-targets": "Hay zonas táctiles demasiado juntas o pequeñas.",
}


def wait_for_server(url: str, attempts: int = 30) -> None:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError(f"No se pudo arrancar el servidor local en {url}")


def score_pct(value) -> int | None:
    if value is None:
        return None
    return int(round(float(value) * 100))


def status_label(score: int | None) -> str:
    if score is None:
        return "sin nota"
    if score >= 90:
        return "bien"
    if score >= 50:
        return "mejorable"
    return "urgente"


def collect_improvements(report: dict, limit: int = 5) -> list[str]:
    audits = report.get("audits") or {}
    ranked = []
    for audit_id, audit in audits.items():
        score = audit.get("score")
        if score is None or score >= 0.9:
            continue
        if audit.get("scoreDisplayMode") in {"informative", "manual", "notApplicable"}:
            continue
        # En el servidor local de prueba estas notas dependen más del runner que de la web.
        if audit_id in {"document-latency-insight", "cache-insight"}:
            continue
        ranked.append((score, audit_id, audit))
    ranked.sort(key=lambda item: item[0])
    suggestions = []
    seen = set()
    for _, audit_id, audit in ranked:
        text = AUDIT_ES.get(audit_id)
        if not text:
            title = (audit.get("title") or audit_id).rstrip(".")
            text = f"{title}."
        elif not text.endswith("."):
            text = f"{text}."
        if text in seen:
            continue
        seen.add(text)
        suggestions.append(text)
        if len(suggestions) >= limit:
            break
    return suggestions


def page_notes(report: dict) -> list[str]:
    notes = []
    requests = ((report.get("audits") or {}).get("network-requests") or {}).get("details") or {}
    for item in requests.get("items") or []:
        url = item.get("url") or ""
        status = item.get("statusCode")
        if status and int(status) >= 400 and url.endswith("/favicon.ico"):
            notes.append(
                "El navegador pide `/favicon.ico` y no lo encuentra. Añadir un favicon en la raíz evita ese error 404."
            )
        if "challenges.cloudflare.com" in url and status and int(status) >= 400:
            notes.append(
                "Cloudflare Turnstile puede fallar en la prueba local porque el dominio no es el de producción. Conviene revisarlo en la web publicada."
            )
    # unique, preserve order
    unique = []
    for note in notes:
        if note not in unique:
            unique.append(note)
    return unique


def run_lighthouse(url: str, slug: str) -> dict:
    json_path = OUT / f"{slug}.report.json"
    html_path = OUT / f"{slug}.report.html"
    chrome_flags = "--headless --no-sandbox --disable-gpu --disable-dev-shm-usage"
    lighthouse_bin = shutil.which("lighthouse")
    launcher = [lighthouse_bin] if lighthouse_bin else ["npx", "--yes", "lighthouse@13.9.1"]
    command = [
        *launcher,
        url,
        "--quiet",
        "--form-factor=mobile",
        "--screenEmulation.mobile=true",
        "--only-categories=performance,accessibility,best-practices,seo",
        "--output=json",
        "--output=html",
        f"--output-path={OUT / slug}",
        f"--chrome-flags={chrome_flags}",
    ]
    env = os.environ.copy()
    chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable") or shutil.which("chromium")
    if chrome:
        env["CHROME_PATH"] = chrome
    completed = subprocess.run(command, cwd=ROOT, env=env, check=False)
    if completed.returncode != 0 or not json_path.exists():
        raise RuntimeError(f"Lighthouse no pudo auditar {url}")
    # Lighthouse escribe slug.report.json y slug.report.html cuando output-path es un prefijo.
    if not html_path.exists():
        generated_html = OUT / f"{slug}.html"
        if generated_html.exists():
            generated_html.rename(html_path)
    return json.loads(json_path.read_text(encoding="utf-8"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    results = []
    try:
        wait_for_server(f"http://127.0.0.1:{PORT}/")
        for name, url in PAGES:
            slug = (
                name.lower()
                .replace(" ", "-")
                .replace("á", "a")
                .replace("é", "e")
                .replace("í", "i")
                .replace("ó", "o")
                .replace("ú", "u")
            )
            print(f"Auditando {name}: {url}")
            report = run_lighthouse(url, slug)
            categories = report.get("categories") or {}
            scores = {
                key: score_pct((categories.get(key) or {}).get("score"))
                for key, _ in CATEGORIES
            }
            results.append(
                {
                    "name": name,
                    "url": url,
                    "scores": scores,
                    "improvements": collect_improvements(report),
                    "notes": page_notes(report),
                }
            )
    finally:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()

    (OUT / "resumen.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "## Auditoría Lighthouse (móvil)",
        "",
        "Lighthouse se ha ejecutado sirviendo esta copia del sitio en el propio runner, en vista móvil.",
        "Las notas van de 0 a 100. En local pueden ser algo distintas a producción porque aquí no se replica exactamente el hosting real.",
        "",
        "| Página | Rendimiento | Accesibilidad | Buenas prácticas | SEO |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for item in results:
        scores = item["scores"]
        lines.append(
            "| {name} | {performance} | {accessibility} | {best} | {seo} |".format(
                name=item["name"],
                performance=scores["performance"] if scores["performance"] is not None else "—",
                accessibility=scores["accessibility"] if scores["accessibility"] is not None else "—",
                best=scores["best-practices"] if scores["best-practices"] is not None else "—",
                seo=scores["seo"] if scores["seo"] is not None else "—",
            )
        )
    lines.append("")
    lines.append("### Lectura rápida")
    lines.append("")
    for item in results:
        bits = []
        for key, label in CATEGORIES:
            score = item["scores"][key]
            bits.append(f"{label.lower()} {score if score is not None else '—'} ({status_label(score)})")
        lines.append(f"- **{item['name']}**: " + "; ".join(bits) + ".")
    lines.append("")
    lines.append("### Principales mejoras sugeridas")
    lines.append("")
    any_improvement = False
    for item in results:
        if not item["improvements"]:
            continue
        any_improvement = True
        lines.append(f"**{item['name']}**")
        for suggestion in item["improvements"]:
            lines.append(f"- {suggestion}")
        for note in item.get("notes") or []:
            lines.append(f"- {note}")
        lines.append("")
    if not any_improvement:
        lines.append("Lighthouse no ha marcado mejoras urgentes en las páginas auditadas.")
        lines.append("")
    lines.extend(
        [
            "### Cómo ver el informe completo",
            "",
            "En esta ejecución de GitHub Actions, abre la sección **Artifacts** y descarga `informe-lighthouse`.",
            "Dentro hay un informe HTML por página, pensado para abrirlo en el navegador.",
            "",
        ]
    )

    summary = "\n".join(lines)
    (OUT / "resumen.md").write_text(summary, encoding="utf-8")
    github_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if github_summary:
        with open(github_summary, "a", encoding="utf-8") as handle:
            handle.write(summary + "\n")
    print(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
