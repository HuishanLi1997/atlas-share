import os
from pathlib import Path
from flask import Flask, request, send_file, jsonify, Response

app = Flask(__name__)

BASE_DIR = Path("/var/www/atlas-ai.top/share-files")
MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB

BASE_DIR.mkdir(parents=True, exist_ok=True)


def fmt_size(b):
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    return f"{b / (1024 * 1024):.2f} MB"


def no_cache(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.route("/", methods=["GET"])
def index():
    response = send_file(Path(__file__).parent / "index.html")
    return no_cache(response)


@app.route("/api/files", methods=["GET"])
def list_files():
    files = []
    for f in sorted(BASE_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if f.is_file():
            files.append({
                "name": f.name,
                "size": fmt_size(f.stat().st_size),
                "raw_size": f.stat().st_size,
                "mtime": f.stat().st_mtime,
            })
    return jsonify(files)


@app.route("/api/upload", methods=["POST"])
def upload():
    if "files" not in request.files:
        return jsonify({"success": False, "message": "未找到文件"}), 400

    files = request.files.getlist("files")
    if not files or files[0].filename == "":
        return jsonify({"success": False, "message": "未选择文件"}), 400

    uploaded = []
    for file in files:
        if file.filename == "":
            continue

        content = file.read()
        if len(content) > MAX_FILE_SIZE:
            return jsonify({"success": False, "message": f"{file.filename} 超过 100MB 限制"}), 413

        safe_name = Path(file.filename).name
        if not safe_name:
            safe_name = "unnamed"

        # handle duplicate names
        target = BASE_DIR / safe_name
        if target.exists():
            stem = Path(safe_name).stem
            suffix = Path(safe_name).suffix
            counter = 1
            while True:
                new_name = f"{stem}_{counter}{suffix}"
                target = BASE_DIR / new_name
                if not target.exists():
                    break
                counter += 1

        with open(target, "wb") as f:
            f.write(content)
        uploaded.append(target.name)

    return jsonify({"success": True, "message": f"成功上传 {len(uploaded)} 个文件"})


@app.route("/download/<path:filename>", methods=["GET"])
def download(filename):
    file_path = BASE_DIR / filename
    if not file_path.exists() or not file_path.is_file():
        return jsonify({"success": False, "message": "文件不存在"}), 404
    return send_file(file_path, as_attachment=True, download_name=filename)


@app.route("/api/delete/<path:filename>", methods=["POST"])
def delete(filename):
    file_path = BASE_DIR / filename
    if not file_path.exists() or not file_path.is_file():
        return jsonify({"success": False, "message": "文件不存在"}), 404
    try:
        file_path.unlink()
        return jsonify({"success": True, "message": "删除成功"})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5002)
