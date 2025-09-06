import os
import re
import sys
import threading
import subprocess
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright, Error as PlaywrightError

# ---------------- Plugins con fallback ----------------


def _attach_anchors(md: MarkdownIt) -> MarkdownIt:
    try:
        from mdit_py_plugins.anchor import anchor_plugin
        return md.use(anchor_plugin, permalink=True, permalinkSymbol="¶")
    except Exception:
        try:
            from mdit_py_plugins.anchors import anchors
            return md.use(anchors, permalink=True, permalinkSymbol="¶")
        except Exception:
            return md


def _use_tasklists(md: MarkdownIt) -> MarkdownIt:
    try:
        from mdit_py_plugins.tasklists import tasklists_plugin as _plug
        return md.use(_plug, enabled=True, label=True)
    except Exception:
        try:
            from mdit_py_plugins.tasklists import tasklists as _plug
            return md.use(_plug, enabled=True, label=True)
        except Exception:
            return md


def _use_deflist(md: MarkdownIt) -> MarkdownIt:
    try:
        from mdit_py_plugins.deflist import deflist_plugin as _plug
        return md.use(_plug)
    except Exception:
        try:
            from mdit_py_plugins.deflist import deflist as _plug
            return md.use(_plug)
        except Exception:
            return md


def _use_footnote(md: MarkdownIt) -> MarkdownIt:
    try:
        from mdit_py_plugins.footnote import footnote_plugin as _plug
        return md.use(_plug)
    except Exception:
        try:
            from mdit_py_plugins.footnote import footnote as _plug
            return md.use(_plug)
        except Exception:
            return md


# ---------------- Recursos ----------------
GITHUB_CSS = "https://cdn.jsdelivr.net/npm/github-markdown-css@5.6.1/github-markdown-light.css"
MERMAID_JS = "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"

# Usamos placeholders seguros __BASE__/__CONTENT__/... para evitar .format()
HTML_TEMPLATE = """<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <base href="file://__BASE__/">
  <link rel="stylesheet" href="__GITHUB_CSS__">
  <style>
    :root {
      --page-padding: 20mm;
      --content-max: 850px;
      --font: system-ui,-apple-system,Segoe UI,Roboto,Ubuntu,Cantarell,Noto Sans,"Helvetica Neue",Arial;
    }
    body {
      font-family: var(--font);
      -webkit-print-color-adjust: exact;
      print-color-adjust: exact;
      background: #fff;
    }
    .page {
      box-sizing: border-box;
      padding: var(--page-padding);
      margin: 0 auto;
    }
    .markdown-body {
      box-sizing: border-box;
      max-width: var(--content-max);
      margin: 0 auto;
    }

    /* Headings: evitar títulos viudos y cortes feos */
    .markdown-body h1,
    .markdown-body h2,
    .markdown-body h3 {
      margin-top: 0.6em;
      margin-bottom: 0.35em;
      page-break-inside: avoid;
      break-inside: avoid;
    }
    /* Mantener el primer bloque siguiente en la misma página */
    .markdown-body h1 + *,
    .markdown-body h2 + *,
    .markdown-body h3 + * {
      page-break-before: avoid;
      break-before: avoid-page;
    }
    /* Diagramas Mermaid y SVG sin cortes internos */
    .markdown-body .mermaid,
    .markdown-body svg {
      page-break-inside: avoid;
      break-inside: avoid;
      display: block;
      margin: 12px 0;
    }
    /* Tablas y bloques de código */
    .markdown-body table,
    .markdown-body pre {
      page-break-inside: avoid;
      break-inside: avoid;
    }
    /* Párrafos: huérfanos/viudas */
    .markdown-body p { orphans: 3; widows: 3; }

    @media print {
      .markdown-body h1,
      .markdown-body h2,
      .markdown-body h3 { break-after: avoid-page; }
      a::after { content: ""; } /* evitar URLs impresas */
    }
  </style>
</head>
<body>
  <div class="page">
    <article class="markdown-body">
      __CONTENT__
    </article>
  </div>

  <script src="__MERMAID_JS__"></script>
  <script>
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "loose",
      theme: "default"
    });
    async function renderMermaid() {
      const nodes = document.querySelectorAll('.mermaid');
      let idx = 0;
      for (const el of nodes) {
        const code = el.textContent;
        const id = "mmd-" + (idx++);
        try {
          const {svg} = await mermaid.render(id, code);
          const wrapper = document.createElement('div');
          wrapper.innerHTML = svg;
          el.replaceWith(wrapper);
        } catch (e) {
          console.error("Mermaid error:", e);
        }
      }
      window.__MERMAID_DONE__ = true;
    }
    renderMermaid();
  </script>
</body>
</html>
"""


def md_to_html(md_text: str) -> str:
    # linkify si está linkify-it-py; si no, no rompe
    try:
        import linkify_it  # noqa: F401
        md = MarkdownIt("gfm-like", {"linkify": True})
    except Exception:
        md = MarkdownIt("gfm-like", {"linkify": False})

    md = _attach_anchors(md)
    md = _use_tasklists(md)
    md = _use_deflist(md)
    md = _use_footnote(md)

    html = md.render(md_text)

    # Regex robusto para bloques mermaid
    pattern = re.compile(
        r'<pre(?:\s+[^>]*)?>\s*<code\s+class="[^"]*\blanguage-mermaid\b[^"]*">([\s\S]*?)</code>\s*</pre>',
        flags=re.IGNORECASE
    )
    html = pattern.sub(
        lambda m: f'<div class="mermaid">{m.group(1)}</div>', html)
    return html


def build_html_document(html_content: str, base_dir: Path) -> str:
    html = HTML_TEMPLATE
    html = html.replace("__BASE__", str(
        base_dir.resolve()).replace("\\", "/").rstrip("/"))
    html = html.replace("__CONTENT__", html_content)
    html = html.replace("__GITHUB_CSS__", GITHUB_CSS)
    html = html.replace("__MERMAID_JS__", MERMAID_JS)
    return html


def export_pdf_from_md(input_md: Path, output_pdf: Path):
    if not input_md.exists():
        raise FileNotFoundError(f"No existe el archivo: {input_md}")

    md_text = input_md.read_text(encoding="utf-8")
    html_content = md_to_html(md_text)
    full_html = build_html_document(html_content, base_dir=input_md.parent)

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except PlaywrightError as e:
            raise RuntimeError(
                "Chromium de Playwright no está instalado.\n"
                "Ejecuta:\n  python -m pip install playwright\n  python -m playwright install chromium"
            ) from e

        page = browser.new_page()

        # Captura de errores del navegador (útil para Mermaid)
        console_errors = []
        page.on("console", lambda msg: console_errors.append(
            f"[{msg.type}] {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("pageerror", lambda exc: console_errors.append(
            f"[pageerror] {exc}"))

        page.set_content(full_html, wait_until="networkidle")
        page.wait_for_function(
            "() => window.__MERMAID_DONE__ === true", timeout=30000)

        if console_errors:
            # No detenemos, pero te avisamos (opcional: raise para forzar atención)
            print("\n".join(console_errors))

        page.pdf(
            path=str(output_pdf),
            format="A4",
            margin={"top": "10mm", "right": "10mm",
                    "bottom": "12mm", "left": "10mm"},
            print_background=True,
        )
        browser.close()

# ---------------- Tkinter ----------------


class MD2PDFApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Markdown → PDF (Mermaid) - Convertidor")
        self.geometry("720x280")
        self.resizable(True, False)

        self.input_path = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.output_name = tk.StringVar()
        self.status_var = tk.StringVar(value="Listo.")
        self.progress_var = tk.IntVar(value=0)

        self._build_ui()

    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}
        frm = ttk.Frame(self)
        frm.pack(fill="both", expand=True, **pad)

        ttk.Label(frm, text="Archivo Markdown (.md):", font=(
            "Segoe UI", 10, "bold")).grid(row=0, column=0, sticky="w")
        row1 = ttk.Frame(frm)
        row1.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        row1.columnconfigure(0, weight=1)
        ttk.Entry(row1, textvariable=self.input_path).grid(
            row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(row1, text="Examinar…",
                   command=self.browse_md).grid(row=0, column=1)

        ttk.Label(frm, text="Carpeta de salida:", font=(
            "Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w")
        row2 = ttk.Frame(frm)
        row2.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        row2.columnconfigure(0, weight=1)
        ttk.Entry(row2, textvariable=self.output_dir).grid(
            row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(row2, text="Elegir carpeta…",
                   command=self.browse_output_dir).grid(row=0, column=1)

        ttk.Label(frm, text="Nombre del PDF (opcional):").grid(
            row=4, column=0, sticky="w")
        ttk.Entry(frm, textvariable=self.output_name).grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(frm, text="Si se deja vacío, se usará el nombre del .md.").grid(
            row=5, column=2, sticky="w")

        actions = ttk.Frame(frm)
        actions.grid(row=6, column=0, columnspan=3, sticky="ew", pady=(4, 6))
        actions.columnconfigure(0, weight=1)
        ttk.Button(actions, text="Exportar PDF", command=self.export_pdf).grid(
            row=0, column=0, sticky="w")
        ttk.Button(actions, text="Abrir carpeta de salida", command=self.open_output_dir).grid(
            row=0, column=1, sticky="w", padx=(8, 0))

        ttk.Progressbar(frm, maximum=100, variable=self.progress_var).grid(
            row=7, column=0, columnspan=3, sticky="ew", pady=(10, 4))
        ttk.Label(frm, textvariable=self.status_var).grid(
            row=8, column=0, columnspan=3, sticky="w")

        self._set_default_dir()

    def _set_default_dir(self):
        try:
            self.output_dir.set(str(Path.home() / "Documents"))
        except Exception:
            self.output_dir.set(os.getcwd())

    def browse_md(self):
        path = filedialog.askopenfilename(title="Seleccionar Markdown", filetypes=[
                                          ("Markdown", "*.md"), ("Todos los archivos", "*.*")])
        if path:
            self.input_path.set(path)
            md = Path(path)
            self.output_name.set(md.with_suffix(".pdf").name)
            self.output_dir.set(str(md.parent))

    def browse_output_dir(self):
        path = filedialog.askdirectory(title="Elegir carpeta de salida")
        if path:
            self.output_dir.set(path)

    def open_output_dir(self):
        out_dir = self.output_dir.get().strip()
        if not out_dir or not Path(out_dir).exists():
            messagebox.showwarning(
                "Atención", "La carpeta de salida no existe.")
            return
        if sys.platform.startswith("win"):
            os.startfile(out_dir)  # type: ignore
        elif sys.platform == "darwin":
            subprocess.run(["open", out_dir], check=False)
        else:
            subprocess.run(["xdg-open", out_dir], check=False)

    def export_pdf(self):
        md_path = self.input_path.get().strip()
        out_dir = self.output_dir.get().strip()
        out_name = self.output_name.get().strip() or Path(
            md_path).with_suffix(".pdf").name

        if not md_path:
            messagebox.showwarning(
                "Atención", "Selecciona un archivo Markdown.")
            return
        input_md = Path(md_path)

        out_dir_path = Path(out_dir) if out_dir else input_md.parent
        output_pdf = (out_dir_path / out_name).with_suffix(".pdf")

        if not input_md.exists():
            messagebox.showerror("Error", f"No existe el archivo:\n{input_md}")
            return
        out_dir_path.mkdir(parents=True, exist_ok=True)

        threading.Thread(target=self._do_convert, args=(
            input_md, output_pdf), daemon=True).start()

    def _do_convert(self, input_md: Path, output_pdf: Path):
        try:
            self._set_status("Convirtiendo…", 10)
            export_pdf_from_md(input_md, output_pdf)
            self._set_status(f"✓ PDF generado: {output_pdf}", 100)
            if messagebox.askyesno("Conversión completa", f"PDF generado:\n{output_pdf}\n\n¿Deseas abrirlo?"):
                try:
                    webbrowser.open_new_tab(output_pdf.as_uri())
                except Exception:
                    if sys.platform.startswith("win"):
                        os.startfile(str(output_pdf))  # type: ignore
                    elif sys.platform == "darwin":
                        subprocess.run(["open", str(output_pdf)], check=False)
                    else:
                        subprocess.run(
                            ["xdg-open", str(output_pdf)], check=False)
        except RuntimeError as e:
            self._set_status("Error durante la conversión.", 0)
            messagebox.showerror("Playwright no encontrado", f"{e}")
        except Exception as e:
            self._set_status("Error durante la conversión.", 0)
            messagebox.showerror("Error", f"Ocurrió un error:\n{e}")

    def _set_status(self, text: str, progress: int):
        self.status_var.set(text)
        self.progress_var.set(progress)


def main():
    app = MD2PDFApp()
    app.mainloop()


if __name__ == "__main__":
    main()
