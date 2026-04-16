# Formateador MD → PDF

Herramienta de línea de comandos para:

- **Convertir** archivos Markdown (`.md`) a PDF con estilo profesional.
- **Fusionar** múltiples PDFs en un único documento.

Soporta diagramas **Mermaid** embebidos en el Markdown, tablas, bloques de código, blockquotes y más.

---

## Requisitos del sistema

- Python 3.9 o superior
- En Windows, WeasyPrint requiere las bibliotecas GTK. Descarga el instalador desde:
  <https://github.com/tschoonj/GTK-for-Windows-Runtime-Environment-Installer/releases>

---

## Instalación

### 1. Crear y activar un entorno virtual (recomendado)

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 2. Instalar dependencias Python

```bash
pip install -r requirements.txt
```

### 3. Instalar los navegadores de Playwright

Playwright necesita descargar Chromium la primera vez:

```bash
playwright install chromium
```

---

## Uso

### Convertir Markdown a PDF

```bash
# Un solo archivo (el PDF se genera junto al .md)
python main.py convert documento.md

# Varios archivos
python main.py convert intro.md capitulo1.md capitulo2.md

# Especificar directorio de salida
python main.py convert *.md --output-dir ./salida
python main.py convert *.md -d ./salida
```

### Fusionar varios PDFs

```bash
# Resultado en combinado.pdf (por defecto)
python main.py merge parte1.pdf parte2.pdf parte3.pdf

# Especificar archivo de salida
python main.py merge parte1.pdf parte2.pdf -o informe_completo.pdf
python main.py merge parte1.pdf parte2.pdf --output informe_completo.pdf
```

---

## Diagramas Mermaid

Incluye diagramas Mermaid directamente en tu Markdown con la sintaxis de bloque de código:

````markdown
```mermaid
flowchart LR
    A[Inicio] --> B{¿Condición?}
    B -- Sí --> C[Proceso]
    B -- No --> D[Fin]
    C --> D
```
````

El convertidor renderiza cada diagrama a PNG usando Playwright + Chromium headless
y lo incrusta en el PDF resultante.

---

## Estructura del proyecto

```
Formateador MD-PDF/
├── main.py              # CLI principal
├── requirements.txt     # Dependencias Python
├── README.md
└── src/
    ├── __init__.py
    ├── converter.py     # Lógica de conversión MD → PDF
    └── merger.py        # Lógica de fusión de PDFs
```

---

## Dependencias

| Paquete       | Versión mínima | Uso                                      |
|---------------|----------------|------------------------------------------|
| mistune       | 3.0.0          | Parser Markdown → HTML                   |
| weasyprint    | 61.0           | Renderizado HTML → PDF                   |
| pypdf         | 4.0.0          | Fusión de PDFs                           |
| playwright    | 1.40.0         | Renderizado de diagramas Mermaid a PNG   |

---

## Solución de problemas

**WeasyPrint no encuentra las fuentes GTK (Windows)**
Asegúrate de haber instalado el runtime de GTK para Windows y de que esté en el PATH.

**Playwright no encuentra Chromium**
Ejecuta `playwright install chromium` para descargarlo.

**Los diagramas Mermaid no se renderizan**
Verifica que tengas conexión a Internet durante la conversión (se carga mermaid.js
desde `cdn.jsdelivr.net`). Si necesitas modo offline, descarga el script y ajusta
la ruta en `src/converter.py`.
