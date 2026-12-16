
from pathlib import Path
from io import BytesIO
from uuid import uuid4
import sqlite3
import warnings

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from PIL import Image, ImageOps, ImageEnhance, UnidentifiedImageError
from pydantic import BaseModel, Field

# --------------------------------------------------
# CONFIGURACIÓN
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "storage" / "uploads"
OUTPUT_DIR = BASE_DIR / "storage" / "outputs"
DB_PATH = BASE_DIR / "storage" / "magia.db"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 20 * 1024 * 1024
MAX_DIMENSION = 6000
MAX_PIXELS = 36_000_000

Image.MAX_IMAGE_PIXELS = MAX_PIXELS

ALLOWED_FORMATS = {
    "JPEG": ".jpg",
    "PNG": ".png",
    "WEBP": ".webp",
}

app = FastAPI(
    title="MagIA Studio",
    version="0.1.0"
)


# --------------------------------------------------
# BASE DE DATOS
# --------------------------------------------------

def get_db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


@app.on_event("startup")
def initialize_database():
    with get_db() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                original_id TEXT NOT NULL,
                format TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()


# --------------------------------------------------
# MODELO DE EDICIÓN
# --------------------------------------------------

class EditSettings(BaseModel):
    brightness: float = Field(default=1.0, ge=0, le=2)
    contrast: float = Field(default=1.0, ge=0, le=2)
    saturation: float = Field(default=1.0, ge=0, le=2)
    sharpness: float = Field(default=1.0, ge=0, le=3)
    width: int | None = Field(default=None, ge=1, le=MAX_DIMENSION)
    format: str = Field(default="PNG", pattern="^(PNG|JPEG|WEBP)$")


# --------------------------------------------------
# UTILIDADES
# --------------------------------------------------

def find_original(image_id: str) -> Path:
    # Los identificadores se generan internamente.
    if not image_id.isalnum() or len(image_id) != 32:
        raise HTTPException(400, "Identificador de imagen inválido.")

    matches = list(UPLOAD_DIR.glob(f"{image_id}.*"))

    if not matches:
        raise HTTPException(404, "No se encontró la imagen.")

    return matches[0]


def open_safe_image(path: Path) -> Image.Image:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            with Image.open(path) as source:
                if source.format not in ALLOWED_FORMATS:
                    raise HTTPException(415, "Formato de imagen no permitido.")

                if source.width > MAX_DIMENSION or source.height > MAX_DIMENSION:
                    raise HTTPException(413, "La imagen supera las dimensiones permitidas.")

                if source.width * source.height > MAX_PIXELS:
                    raise HTTPException(413, "La imagen contiene demasiados píxeles.")

                source.load()
                image = ImageOps.exif_transpose(source)
                return image.copy()

    except Image.DecompressionBombWarning:
        raise HTTPException(413, "La imagen es demasiado grande.")
    except UnidentifiedImageError:
        raise HTTPException(400, "El archivo no es una imagen válida.")
    except OSError:
        raise HTTPException(400, "No se pudo leer la imagen.")


def prepare_image(image: Image.Image, settings: EditSettings):
    # Trabajar en RGB/RGBA para aplicar los ajustes.
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")

    image = ImageEnhance.Brightness(image).enhance(settings.brightness)
    image = ImageEnhance.Contrast(image).enhance(settings.contrast)
    image = ImageEnhance.Color(image).enhance(settings.saturation)
    image = ImageEnhance.Sharpness(image).enhance(settings.sharpness)

    if settings.width and settings.width != image.width:
        ratio = settings.width / image.width
        new_height = max(1, round(image.height * ratio))

        if new_height > MAX_DIMENSION:
            raise HTTPException(
                422,
                "El redimensionamiento supera la altura máxima de 6000 píxeles."
            )

        image = image.resize(
            (settings.width, new_height),
            Image.Resampling.LANCZOS
        )

    return image


# --------------------------------------------------
# INTERFAZ WEB
# --------------------------------------------------

HTML = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MagIA Studio</title>

<style>
:root {
    --bg: #0d0f12;
    --panel: #15181d;
    --panel2: #1d2229;
    --border: #292f38;
    --text: #edf0f5;
    --muted: #929ba8;
    --accent: #8b9cff;
    --accent2: #6679f5;
}

* { box-sizing: border-box; }

body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: Inter, Segoe UI, Arial, sans-serif;
    min-height: 100vh;
}

.app {
    min-height: 100vh;
    display: grid;
    grid-template-columns: 245px minmax(0, 1fr);
}

.sidebar {
    background: #111419;
    border-right: 1px solid var(--border);
    padding: 24px 17px;
    display: flex;
    flex-direction: column;
    gap: 25px;
}

.brand {
    display: flex;
    align-items: center;
    gap: 11px;
    font-size: 19px;
    font-weight: 700;
    letter-spacing: -.5px;
}

.logo {
    width: 34px;
    height: 34px;
    border-radius: 11px;
    display: grid;
    place-items: center;
    background: linear-gradient(135deg, #7188ff, #a18bff);
    color: white;
    font-size: 19px;
}

.nav-label {
    color: var(--muted);
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 1.3px;
    margin: 0 0 10px 8px;
}

.nav-item {
    padding: 11px 12px;
    border-radius: 9px;
    background: var(--panel2);
    font-size: 13px;
    color: var(--text);
}

.sidebar-bottom {
    margin-top: auto;
    color: var(--muted);
    font-size: 12px;
    line-height: 1.6;
}

.main {
    padding: 30px clamp(18px, 4vw, 55px);
    min-width: 0;
}

.topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 28px;
}

.topbar h1 {
    margin: 0;
    font-size: 23px;
    letter-spacing: -.6px;
}

.version {
    color: var(--muted);
    font-size: 12px;
    border: 1px solid var(--border);
    padding: 7px 10px;
    border-radius: 20px;
}

.workspace {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 290px;
    gap: 20px;
    align-items: start;
}

.canvas-panel, .controls {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 15px;
}

.canvas-panel {
    min-height: 570px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.canvas-header {
    padding: 16px 19px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    color: var(--muted);
    font-size: 12px;
}

.canvas-area {
    flex: 1;
    min-height: 470px;
    display: grid;
    place-items: center;
    padding: 24px;
    background-color: #111419;
    background-image:
      linear-gradient(45deg, #1b2027 25%, transparent 25%),
      linear-gradient(-45deg, #1b2027 25%, transparent 25%),
      linear-gradient(45deg, transparent 75%, #1b2027 75%),
      linear-gradient(-45deg, transparent 75%, #1b2027 75%);
    background-size: 22px 22px;
    background-position: 0 0, 0 11px, 11px -11px, -11px 0;
}

.empty-state {
    text-align: center;
    max-width: 340px;
}

.upload-icon {
    width: 58px;
    height: 58px;
    border: 1px solid #343d4b;
    background: #202631;
    border-radius: 17px;
    display: grid;
    place-items: center;
    font-size: 25px;
    margin: 0 auto 18px;
}

.empty-state h2 {
    font-size: 17px;
    margin: 0 0 9px;
}

.empty-state p {
    color: var(--muted);
    font-size: 13px;
    line-height: 1.6;
    margin: 0 0 19px;
}

#preview {
    display: none;
    max-width: 100%;
    max-height: 520px;
    object-fit: contain;
    box-shadow: 0 12px 50px #0008;
}

.controls {
    padding: 18px;
}

.controls h2 {
    font-size: 14px;
    margin: 0 0 20px;
}

.control {
    margin-bottom: 21px;
}

.control-head {
    display: flex;
    justify-content: space-between;
    font-size: 12px;
    margin-bottom: 9px;
}

.control-head span:last-child {
    color: var(--muted);
    font-variant-numeric: tabular-nums;
}

input[type=range] {
    width: 100%;
    accent-color: var(--accent);
    cursor: pointer;
}

input[type=number], select {
    width: 100%;
    background: var(--panel2);
    color: var(--text);
    border: 1px solid var(--border);
    padding: 10px;
    border-radius: 8px;
    outline: none;
}

.field-label {
    display: block;
    color: var(--muted);
    font-size: 11px;
    margin-bottom: 8px;
}

.field {
    margin: 17px 0;
}

.btn {
    border: 0;
    border-radius: 9px;
    padding: 11px 15px;
    cursor: pointer;
    font-weight: 600;
    font-size: 12px;
    transition: .2s;
}

.btn:hover { filter: brightness(1.12); }

.btn-primary {
    background: var(--accent);
    color: #101322;
}

.btn-secondary {
    background: var(--panel2);
    border: 1px solid var(--border);
    color: var(--text);
}

.btn-wide { width: 100%; }

.btn:disabled {
    opacity: .4;
    cursor: not-allowed;
}

.actions {
    display: flex;
    gap: 8px;
    margin-top: 20px;
}

.actions .btn { flex: 1; }

.status {
    color: var(--muted);
    font-size: 11px;
    line-height: 1.5;
    margin-top: 13px;
    min-height: 18px;
}

.history {
    margin-top: 24px;
    border-top: 1px solid var(--border);
    padding-top: 17px;
}

.history h3 {
    font-size: 12px;
    margin: 0 0 10px;
}

.history-item {
    font-size: 11px;
    color: var(--muted);
    padding: 7px 0;
    border-bottom: 1px solid #242a32;
    overflow-wrap: anywhere;
}

#fileInput { display: none; }

@media(max-width: 950px) {
    .workspace { grid-template-columns: 1fr; }
    .controls { max-width: none; }
}

@media(max-width: 650px) {
    .app { grid-template-columns: 1fr; }
    .sidebar { display: none; }
    .main { padding: 20px 14px; }
    .canvas-panel { min-height: 400px; }
    .canvas-area { min-height: 320px; }
}
</style>
</head>

<body>
<div class="app">

<aside class="sidebar">
    <div class="brand">
        <div class="logo">✦</div>
        MagIA Studio
    </div>

    <div>
        <p class="nav-label">Espacio de trabajo</p>
        <div class="nav-item">▧ &nbsp; Editor de imágenes</div>
    </div>

    <div class="sidebar-bottom">
        <strong>MagIA Studio 0.1</strong><br>
        Procesamiento local<br>
        Motor: Pillow / CPU
    </div>
</aside>

<main class="main">
    <header class="topbar">
        <h1>Editor de imágenes</h1>
        <span class="version">Versión 0.1 · Local</span>
    </header>

    <section class="workspace">
        <div class="canvas-panel">
            <div class="canvas-header">
                <span>LIENZO</span>
                <span id="imageInfo">Sin imagen</span>
            </div>

            <div class="canvas-area">
                <div class="empty-state" id="emptyState">
                    <div class="upload-icon">↥</div>
                    <h2>Comienza con una imagen</h2>
                    <p>Importa una fotografía para empezar a editarla con MagIA Studio.</p>
                    <button class="btn btn-primary"
                        onclick="document.getElementById('fileInput').click()">
                        Seleccionar imagen
                    </button>
                </div>

                <img id="preview" alt="Vista previa de la imagen">
            </div>
        </div>

        <aside class="controls">
            <h2>Ajustes de imagen</h2>

            <div class="control">
                <div class="control-head">
                    <label for="brightness">Brillo</label>
                    <span id="brightnessValue">1.00</span>
                </div>
                <input id="brightness" type="range"
                    min="0" max="2" step="0.05" value="1">
            </div>

            <div class="control">
                <div class="control-head">
                    <label for="contrast">Contraste</label>
                    <span id="contrastValue">1.00</span>
                </div>
                <input id="contrast" type="range"
                    min="0" max="2" step="0.05" value="1">
            </div>

            <div class="control">
                <div class="control-head">
                    <label for="saturation">Saturación</label>
                    <span id="saturationValue">1.00</span>
                </div>
                <input id="saturation" type="range"
                    min="0" max="2" step="0.05" value="1">
            </div>

            <div class="control">
                <div class="control-head">
                    <label for="sharpness">Nitidez</label>
                    <span id="sharpnessValue">1.00</span>
                </div>
                <input id="sharpness" type="range"
                    min="0" max="3" step="0.05" value="1">
            </div>

            <div class="field">
                <label class="field-label" for="width">Ancho de salida (px)</label>
                <input id="width" type="number"
                    min="1" max="6000" placeholder="Original">
            </div>

            <div class="field">
                <label class="field-label" for="format">Formato de exportación</label>
                <select id="format">
                    <option value="PNG">PNG</option>
                    <option value="JPEG">JPG</option>
                    <option value="WEBP">WEBP</option>
                </select>
            </div>

            <div class="actions">
                <button class="btn btn-secondary" id="resetBtn">
                    Restablecer
                </button>
                <button class="btn btn-primary" id="exportBtn" disabled>
                    Exportar
                </button>
            </div>

            <div class="status" id="status">
                Selecciona una imagen para habilitar la edición.
            </div>

            <div class="history">
                <h3>Exportaciones recientes</h3>
                <div id="historyList">Todavía no hay exportaciones.</div>
            </div>
        </aside>
    </section>

    <input id="fileInput" type="file"
        accept="image/jpeg,image/png,image/webp">
</main>
</div>

<script>
const $ = id => document.getElementById(id);

let currentImageId = null;
let currentObjectUrl = null;

const controls = [
    "brightness", "contrast", "saturation", "sharpness"
];

function getSettings() {
    return {
        brightness: Number($("brightness").value),
        contrast: Number($("contrast").value),
        saturation: Number($("saturation").value),
        sharpness: Number($("sharpness").value),
        width: $("width").value ? Number($("width").value) : null,
        format: $("format").value
    };
}

function updatePreview() {
    const settings = getSettings();

    controls.forEach(name => {
        $(name + "Value").textContent =
            Number($(name).value).toFixed(2);
    });

    $("preview").style.filter =
        `brightness(${settings.brightness}) ` +
        `contrast(${settings.contrast}) ` +
        `saturate(${settings.saturation})`;

    if (currentImageId) {
        $("status").textContent =
            "Vista previa activa. La nitidez se aplicará al exportar.";
    }
}

controls.forEach(name => {
    $(name).addEventListener("input", updatePreview);
});

$("fileInput").addEventListener("change", async event => {
    const file = event.target.files[0];
    if (!file) return;

    if (file.size > 20 * 1024 * 1024) {
        $("status").textContent = "El archivo supera el límite de 20 MB.";
        event.target.value = "";
        return;
    }

    $("status").textContent = "Cargando imagen...";

    const formData = new FormData();
    formData.append("file", file);

    try {
        const response = await fetch("/api/upload", {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "No se pudo cargar la imagen.");
        }

        currentImageId = data.id;

        if (currentObjectUrl) URL.revokeObjectURL(currentObjectUrl);

        currentObjectUrl = URL.createObjectURL(file);
        $("preview").src = currentObjectUrl;
        $("preview").style.display = "block";
        $("emptyState").style.display = "none";

        $("imageInfo").textContent =
            `${data.width} × ${data.height} px`;

        $("exportBtn").disabled = false;
        $("status").textContent = "Imagen cargada correctamente.";
        $("fileInput").value = "";

        resetSettings();
    } catch (error) {
        $("status").textContent = error.message;
    }
});

function resetSettings() {
    controls.forEach(name => $(name).value = 1);
    $("width").value = "";
    $("format").value = "PNG";
    updatePreview();
}

$("resetBtn").addEventListener("click", resetSettings);

$("exportBtn").addEventListener("click", async () => {
    if (!currentImageId) return;

    $("exportBtn").disabled = true;
    $("status").textContent = "Procesando y exportando...";

    try {
        const response = await fetch(
            `/api/export/${currentImageId}`,
            {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(getSettings())
            }
        );

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Error al exportar.");
        }

        const blob = await response.blob();
        const disposition = response.headers.get("Content-Disposition");
        const match = disposition && disposition.match(/filename="?([^"]+)"?/);
        const filename = match ? match[1] : "magia-export";

        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        link.click();
        URL.revokeObjectURL(url);

        $("status").textContent = "Exportación completada.";
        loadHistory();
    } catch (error) {
        $("status").textContent = error.message;
    } finally {
        $("exportBtn").disabled = false;
    }
});

async function loadHistory() {
    try {
        const response = await fetch("/api/history");
        const items = await response.json();

        $("historyList").innerHTML = "";

        if (!items.length) {
            $("historyList").textContent = "Todavía no hay exportaciones.";
            return;
        }

        items.forEach(item => {
            const div = document.createElement("div");
            div.className = "history-item";
            div.textContent = `${item.filename} · ${item.format}`;
            $("historyList").appendChild(div);
        });
    } catch {
        $("historyList").textContent = "No se pudo cargar el historial.";
    }
}

loadHistory();
</script>
</body>
</html>
"""


# --------------------------------------------------
# RUTAS
# --------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def home():
    return HTML


@app.post("/api/upload")
async def upload_image(file: UploadFile = File(...)):
    extension = Path(file.filename or "").suffix.lower()

    if extension not in (".jpg", ".jpeg", ".png", ".webp"):
        raise HTTPException(415, "Solo se permiten JPG, PNG y WEBP.")

    content = await file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(413, "El archivo supera el límite de 20 MB.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            with Image.open(BytesIO(content)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise HTTPException(415, "Formato de imagen no válido.")

                if image.width > MAX_DIMENSION or image.height > MAX_DIMENSION:
                    raise HTTPException(413, "La imagen supera 6000 píxeles por lado.")

                if image.width * image.height > MAX_PIXELS:
                    raise HTTPException(413, "La imagen contiene demasiados píxeles.")

                image.verify()

            with Image.open(BytesIO(content)) as image:
                width, height = image.size

    except Image.DecompressionBombWarning:
        raise HTTPException(413, "La imagen es demasiado grande.")
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "El archivo no es una imagen válida.")

    image_id = uuid4().hex
    destination = UPLOAD_DIR / f"{image_id}{extension}"
    destination.write_bytes(content)

    return {
        "id": image_id,
        "width": width,
        "height": height,
        "message": "Imagen cargada correctamente."
    }


@app.post("/api/export/{image_id}")
def export_image(image_id: str, settings: EditSettings):
    original_path = find_original(image_id)
    image = open_safe_image(original_path)
    image = prepare_image(image, settings)

    output_id = uuid4().hex

    extension = {
        "PNG": ".png",
        "JPEG": ".jpg",
        "WEBP": ".webp"
    }[settings.format]

    filename = f"magia_{output_id[:8]}{extension}"
    output_path = OUTPUT_DIR / filename

    save_options = {}

    if settings.format == "JPEG":
        if image.mode in ("RGBA", "LA"):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            image = background
        else:
            image = image.convert("RGB")

        save_options = {"quality": 95, "optimize": True}

    elif settings.format == "WEBP":
        save_options = {"quality": 92, "method": 4}

    image.save(output_path, format=settings.format, **save_options)

    with get_db() as db:
        db.execute("""
            INSERT INTO history (filename, original_id, format)
            VALUES (?, ?, ?)
        """, (filename, image_id, settings.format))
        db.commit()

    media_type = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "WEBP": "image/webp"
    }[settings.format]

    return FileResponse(
        output_path,
        media_type=media_type,
        filename=filename
    )


@app.get("/api/history")
def get_history():
    with get_db() as db:
        rows = db.execute("""
            SELECT filename, format, created_at
            FROM history
            ORDER BY id DESC
            LIMIT 10
        """).fetchall()

    return [dict(row) for row in rows]


# --------------------------------------------------
# EJECUCIÓN
# --------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000
    )
