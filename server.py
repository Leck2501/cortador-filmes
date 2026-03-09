import math
import os
import re
import shutil
import subprocess
import uuid
import zipfile
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ALLOWED_EXTENSIONS = {"mp4", "mov", "mkv", "avi", "webm", "m4v"}

UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = Flask(__name__, static_folder=str(BASE_DIR), static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024 * 1024  # 5GB


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def run_ffmpeg(cmd):
    process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if process.returncode != 0:
        raise RuntimeError(process.stderr[-1800:] or "Erro ao executar FFmpeg.")
    return process


def ffprobe_duration(file_path: Path) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(file_path)
    ]
    process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if process.returncode != 0:
        raise RuntimeError(process.stderr or "Não foi possível ler a duração do vídeo.")
    return float(process.stdout.strip())


def sanitize_text(text: str) -> str:
    text = text.replace("\\", r"\\")
    text = text.replace(":", r"\:")
    text = text.replace("'", r"\'")
    text = text.replace(",", r"\,")
    text = text.replace("%", r"\%")
    text = text.replace("[", r"\[")
    text = text.replace("]", r"\]")
    return text


def get_watermark_coords(position: str):
    mapping = {
        "topright": ("w-tw-30", "30"),
        "topleft": ("30", "30"),
        "bottomright": ("w-tw-30", "h-th-30"),
        "bottomleft": ("30", "h-th-30"),
    }
    return mapping.get(position, mapping["topright"])


@app.route("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.route("/health")
def health():
    return jsonify({"ok": True, "message": "Servidor online"})


@app.route("/download/<job_id>/<filename>")
def download(job_id, filename):
    return send_from_directory(OUTPUT_DIR / job_id, filename, as_attachment=True)


@app.route("/api/process", methods=["POST"])
def process_video():
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        return jsonify({"success": False, "error": "FFmpeg/FFprobe não encontrado no servidor."}), 500

    file = request.files.get("video")
    film_name = (request.form.get("filmName") or "Filme").strip()
    watermark = (request.form.get("watermark") or "@canal").strip()
    duration = int(request.form.get("duration") or 60)
    watermark_pos = request.form.get("watermarkPos") or "topright"

    if not file or not file.filename:
        return jsonify({"success": False, "error": "Envie um vídeo válido."}), 400
    if not allowed_file(file.filename):
        return jsonify({"success": False, "error": "Formato de vídeo não suportado."}), 400

    job_id = uuid.uuid4().hex[:12]
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    safe_name = secure_filename(file.filename)
    input_path = UPLOAD_DIR / f"{job_id}_{safe_name}"
    file.save(input_path)

    try:
        total_duration = ffprobe_duration(input_path)
        parts_count = max(1, math.ceil(total_duration / duration))
        water_x, water_y = get_watermark_coords(watermark_pos)

        rendered_files = []
        for i in range(parts_count):
            start_time = i * duration
            title_text = sanitize_text(f"Parte {i+1} - {film_name}")
            watermark_text = sanitize_text(watermark)
            output_name = f"parte_{i+1:02d}_{secure_filename(film_name.lower().replace(' ', '_')) or 'filme'}.mp4"
            output_path = job_dir / output_name

            drawtext_title = (
                f"drawtext=fontfile='{FONT_PATH}':text='{title_text}':"
                "fontcolor=white:fontsize=38:borderw=3:bordercolor=black:"
                "box=1:boxcolor=black@0.35:boxborderw=18:x=(w-text_w)/2:y=h-110"
            )
            drawtext_watermark = (
                f"drawtext=fontfile='{FONT_PATH}':text='{watermark_text}':"
                "fontcolor=white@0.82:fontsize=26:borderw=2:bordercolor=black@0.6:"
                f"x={water_x}:y={water_y}"
            )
            vf = f"{drawtext_title},{drawtext_watermark}"

            cmd = [
                "ffmpeg", "-y",
                "-ss", str(start_time),
                "-i", str(input_path),
                "-t", str(duration),
                "-vf", vf,
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
                "-c:a", "aac",
                "-b:a", "128k",
                "-movflags", "+faststart",
                str(output_path),
            ]
            run_ffmpeg(cmd)
            rendered_files.append(output_path)

        zip_path = job_dir / f"cortes_{job_id}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for item in rendered_files:
                zipf.write(item, arcname=item.name)

        files = [{"name": p.name, "url": f"/download/{job_id}/{p.name}"} for p in rendered_files]
        return jsonify({
            "success": True,
            "parts_count": len(rendered_files),
            "files": files,
            "zip_url": f"/download/{job_id}/{zip_path.name}",
            "job_id": job_id,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if input_path.exists():
            input_path.unlink(missing_ok=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
