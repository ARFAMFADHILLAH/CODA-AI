import os
import shutil
import subprocess
from datetime import datetime

import requests

# Folder default yang aman untuk pencarian/rapihin (dibatasi agar tidak menyapu seluruh disk)
DEFAULT_USER_DIR = os.path.expanduser("~")
SAFE_SEARCH_DIRS = [
    os.path.join(DEFAULT_USER_DIR, "Desktop"),
    os.path.join(DEFAULT_USER_DIR, "Documents"),
    os.path.join(DEFAULT_USER_DIR, "Downloads"),
    os.path.join(DEFAULT_USER_DIR, "Pictures"),
    os.path.join(DEFAULT_USER_DIR, "Videos"),
    os.path.join(DEFAULT_USER_DIR, "Music"),
]

FILE_CATEGORIES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg", ".heic"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".md", ".ppt", ".pptx", ".xls", ".xlsx", ".csv"},
    "Videos": {".mp4", ".mkv", ".mov", ".avi", ".webm"},
    "Audio": {".mp3", ".wav", ".m4a", ".flac", ".ogg"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
    "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".yml", ".yaml", ".sql", ".ps1"},
}

SENSITIVE_ACTIONS = {"rapihin_file_execute", "kirim_ke_n8n"}


def _resolve_path(path_str):
    if not path_str:
        return None
    expanded = os.path.expanduser(os.path.expandvars(path_str.strip().strip('"').strip("'")))
    return os.path.abspath(expanded)


def _is_within(path, parent):
    try:
        return os.path.commonpath([os.path.abspath(path), os.path.abspath(parent)]) == os.path.abspath(parent)
    except Exception:
        return False


def is_safe_path(path, allowed_roots=None):
    """Batasi operasi file ke area user yang aman."""
    roots = allowed_roots or [DEFAULT_USER_DIR]
    resolved = _resolve_path(path)
    if not resolved:
        return False
    return any(_is_within(resolved, root) for root in roots)


def buka_aplikasi(permintaan):
    """Membuka aplikasi populer di Windows."""
    aplikasi = (permintaan or "").lower()
    try:
        if "vscode" in aplikasi or "code" in aplikasi:
            subprocess.Popen(["code"], shell=True)
            return "Membuka Visual Studio Code."
        if "notepad" in aplikasi or "catatan" in aplikasi:
            subprocess.Popen(["notepad"])
            return "Membuka Notepad."
        if "kalkulator" in aplikasi or "calc" in aplikasi:
            subprocess.Popen(["calc"])
            return "Membuka Kalkulator."
        if "chrome" in aplikasi or "browser" in aplikasi:
            subprocess.Popen(["cmd", "/c", "start", "chrome"], shell=False)
            return "Membuka Google Chrome."
        if "explorer" in aplikasi or "folder" in aplikasi:
            subprocess.Popen(["explorer"])
            return "Membuka File Explorer."
        if "terminal" in aplikasi or "cmd" in aplikasi or "powershell" in aplikasi:
            subprocess.Popen(["wt"])
            return "Membuka Windows Terminal."
        return f"Aplikasi '{permintaan}' tidak dikenali. Coba: vscode, notepad, kalkulator, chrome, explorer, terminal."
    except Exception as e:
        return f"Gagal membuka aplikasi: {e}"


def kirim_ke_n8n(permintaan, url, token=None):
    """Mengirim payload JSON ke n8n webhook (aksi sensitif: butuh izin)."""
    try:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        response = requests.post(url, json={"prompt": permintaan}, headers=headers, timeout=10)
        response.raise_for_status()
        return "Berhasil mengirim data ke n8n."
    except Exception as e:
        return f"Gagal mengirim ke n8n: {e}"


def cari_file(nama_file, base_dir=None, max_results=20):
    """Mencari file/folder berdasarkan nama di folder user yang aman."""
    query = (nama_file or "").strip().lower()
    if not query:
        return "Nama file yang dicari kosong."

    roots = [base_dir] if base_dir else [d for d in SAFE_SEARCH_DIRS if os.path.isdir(d)]
    if not roots:
        roots = [DEFAULT_USER_DIR]

    # Validasi root aman
    safe_roots = []
    for root in roots:
        resolved = _resolve_path(root)
        if resolved and is_safe_path(resolved):
            safe_roots.append(resolved)
    if not safe_roots:
        return "Folder pencarian tidak valid atau tidak aman."

    results = []
    scanned = 0
    for root in safe_roots:
        for current_root, dirs, files in os.walk(root):
            # Batasi kedalaman/biaya scan ringan
            depth = current_root.replace(root, "").count(os.sep)
            if depth > 4:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"node_modules", "__pycache__", ".git", "AppData"}]
            for name in dirs + files:
                scanned += 1
                if query in name.lower():
                    full = os.path.join(current_root, name)
                    kind = "DIR" if os.path.isdir(full) else "FILE"
                    results.append(f"[{kind}] {full}")
                    if len(results) >= max_results:
                        return "Hasil pencarian (dibatasi):\n" + "\n".join(results)
                if scanned > 5000:
                    break
            if scanned > 5000:
                break
        if scanned > 5000:
            break

    if not results:
        return f"Tidak ditemukan file/folder yang mengandung '{nama_file}'."
    return "Hasil pencarian:\n" + "\n".join(results)


def _category_for_extension(ext):
    ext = (ext or "").lower()
    for category, exts in FILE_CATEGORIES.items():
        if ext in exts:
            return category
    return "Others"


def rapihin_file(folder, dry_run=True, max_moves=200):
    """
    Merapikan file dalam folder berdasarkan kategori ekstensi.
    dry_run=True: hanya tampilkan rencana (aman).
    dry_run=False: benar-benar memindahkan file (SENSITIF, butuh izin).
    """
    target = _resolve_path(folder)
    if not target or not os.path.isdir(target):
        return {"ok": False, "message": f"Folder tidak ditemukan: {folder}", "plan": [], "moved": 0}
    if not is_safe_path(target):
        return {"ok": False, "message": "Folder di luar area aman user. Operasi dibatalkan.", "plan": [], "moved": 0}

    plan = []
    moved = 0
    for name in os.listdir(target):
        src = os.path.join(target, name)
        if not os.path.isfile(src):
            continue
        ext = os.path.splitext(name)[1].lower()
        category = _category_for_extension(ext)
        dest_dir = os.path.join(target, category)
        dest = os.path.join(dest_dir, name)
        if os.path.abspath(os.path.dirname(src)) == os.path.abspath(dest_dir):
            continue
        plan.append({"src": src, "dest": dest, "category": category})
        if len(plan) >= max_moves:
            break

    if dry_run:
        if not plan:
            return {"ok": True, "message": f"Tidak ada file yang perlu dirapikan di {target}.", "plan": [], "moved": 0}
        preview = "\n".join([f"- {os.path.basename(p['src'])} -> {p['category']}/" for p in plan[:20]])
        more = f"\n... dan {len(plan) - 20} file lagi." if len(plan) > 20 else ""
        return {
            "ok": True,
            "message": f"Rencana rapihin {len(plan)} file di {target}:\n{preview}{more}",
            "plan": plan,
            "moved": 0,
        }

    # Eksekusi nyata (sensitif)
    for item in plan:
        os.makedirs(os.path.dirname(item["dest"]), exist_ok=True)
        dest = item["dest"]
        # Hindari overwrite: tambah suffix jika nama sudah ada
        if os.path.exists(dest):
            base, ext = os.path.splitext(os.path.basename(dest))
            stamp = datetime.now().strftime("%H%M%S")
            dest = os.path.join(os.path.dirname(dest), f"{base}_{stamp}{ext}")
        shutil.move(item["src"], dest)
        moved += 1

    return {
        "ok": True,
        "message": f"Selesai merapikan {moved} file di {target}.",
        "plan": plan,
        "moved": moved,
    }


def info_file(path):
    """Mengambil info file/folder (aman, read-only)."""
    target = _resolve_path(path)
    if not target or not os.path.exists(target):
        return f"Path tidak ditemukan: {path}"
    if not is_safe_path(target):
        return "Path di luar area aman user."
    st = os.stat(target)
    kind = "Folder" if os.path.isdir(target) else "File"
    size = st.st_size
    mtime = datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    return f"{kind}: {target}\nUkuran: {size} bytes\nDiubah: {mtime}"
