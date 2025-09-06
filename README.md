# 📄 Convertidor Markdown → PDF

Este proyecto es una aplicación de escritorio en **Python** que convierte archivos **Markdown (.md)** a **PDF** con renderizado de diagramas **Mermaid**, utilizando un entorno gráfico construido con **Tkinter**.

Incluye soporte para listas de tareas, definiciones, notas al pie y encabezados con anclas. Está diseñado para generar documentos PDF listos para impresión en tamaño **A4**, con estilos inspirados en GitHub.

---

## 🚀 Características

- Interfaz gráfica simple e intuitiva con **Tkinter**.
- Conversión de Markdown a PDF con:
  - ✅ Soporte para **Mermaid.js** (diagramas).
  - ✅ Estilos GitHub (github-markdown-css).
  - ✅ Soporte opcional para **listas de tareas**, **definiciones** y **notas al pie**.
- Exportación en **PDF** con márgenes configurados para impresión.
- Previsualización automática y opción de abrir el PDF generado.
- Manejo de errores en caso de que falte **Playwright Chromium**.

---

## 📦 Requisitos

Antes de usar la aplicación, asegúrate de tener instalado:

- **Python 3.9+**
- Dependencias principales (instalar con `pip`):

```bash
pip install markdown-it-py mdit-py-plugins playwright
```

- Instalar navegador Chromium de Playwright:

```bash
python -m playwright install chromium
```

---

## ▶️ Uso

1. Ejecutar el programa:

```bash
python main.py
```

2. Desde la interfaz:

   - Selecciona el archivo **Markdown (.md)**.
   - Elige la carpeta de salida.
   - Opcionalmente define el nombre del PDF.
   - Haz clic en **Exportar PDF**.

3. Al finalizar, el programa ofrecerá abrir el archivo generado.

---

## 📂 Estructura

```
.
├── main.py           # Archivo principal con la aplicación Tkinter
├── README.md         # Documentación del proyecto
└── requirements.txt  # Dependencias
```
