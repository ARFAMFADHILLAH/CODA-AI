import os
import re
import time
import math
import threading
import queue
import tkinter as tk

import numpy as np
import psutil
import sounddevice as sd
import scipy.io.wavfile as wavfile
import keyboard
import pyttsx3
from dotenv import load_dotenv
from groq import Groq
from google import genai
from google.genai import types

from tools import (
    buka_aplikasi,
    kirim_ke_n8n,
    cari_file,
    rapihin_file,
    info_file,
    DEFAULT_USER_DIR,
)

load_dotenv(override=True)

GROQ_API_KEY = (os.getenv("GROQ_API_KEY") or "").strip().strip('"').strip("'")
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
N8N_WEBHOOK_URL = (os.getenv("N8N_WEBHOOK_URL") or "").strip().strip('"').strip("'")
HOTKEY = (os.getenv("HOTKEY") or "ctrl+shift+space").strip().strip('"').strip("'")

# Guard hotkey: cooldown setelah sesi sebelumnya selesai
COOLDOWN_SEC = 0.8
MIN_AUDIO_DURATION_SEC = 0.5
SILENCE_RMS_THRESHOLD = 120.0

# Retry + fallback model saat Gemini/Groq sedang high demand (503/429)
API_MAX_RETRIES = 3
API_RETRY_BASE_DELAY = 1.0

# Visualizer Jarvis-style (Tkinter Canvas, ~30fps, ringan)
ANIMATION_INTERVAL_MS = 33
GEMINI_MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
]

if GROQ_API_KEY:
    masked_key = f"{GROQ_API_KEY[:7]}...{GROQ_API_KEY[-4:]}" if len(GROQ_API_KEY) > 11 else "INVALID_LENGTH"
    print(f"[DIAGNOSTIC] GROQ_API_KEY length: {len(GROQ_API_KEY)}, preview: {masked_key}")
else:
    print("[DIAGNOSTIC] GROQ_API_KEY is EMPTY or not found!")


class CodaCommandCenter:
    def __init__(self, root):
        self.root = root
        self.root.title("CODA - Command Center")
        self.root.geometry("760x560")
        self.root.configure(bg="#050a14")
        self.root.attributes("-topmost", True)

        self.groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None
        self.genai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

        self.ui_queue = queue.Queue()

        # SATU lock untuk state hotkey/sesi; flag global is_busy menggantikan is_listening
        self.is_busy = False
        self._busy_lock = threading.Lock()
        self._last_finished_at = 0.0
        self._listener_started = False

        # Plan/approval untuk aksi sensitif
        self.pending_action = None  # {type,label,detail,execute}
        self._pending_lock = threading.Lock()

        self._build_ui()
        self._start_background_tasks()
        self._poll_ui_queue()
        self._animate_visualizer()

        # Listener hotkey dipasang tepat SATU KALI saat startup
        self._start_hotkey_listener()

        self.log("[System] Coda Command Center online.")
        if not self.groq_client:
            self.log("[Warning] GROQ_API_KEY belum diisi di .env")
        if not self.genai_client:
            self.log("[Warning] GEMINI_API_KEY belum diisi di .env")

    # ---------- Hotkey listener (single instance) ----------
    def _start_hotkey_listener(self):
        with self._busy_lock:
            if self._listener_started:
                return
            self._listener_started = True
        threading.Thread(
            target=self._hotkey_listener_loop,
            daemon=True,
            name="CodaHotkeyListener",
        ).start()
        self.log(f"[System] Hotkey listener aktif: {HOTKEY}")

    def _hotkey_listener_loop(self):
        while True:
            try:
                # Satu listener blocking; tidak ada add_hotkey tambahan
                keyboard.wait(HOTKEY)
            except Exception as e:
                self.log(f"[System] Hotkey wait error: {e}")
                time.sleep(0.5)
                continue

            # Cegah key-repeat Windows: tunggu sampai tombol benar-benar dilepas
            while keyboard.is_pressed(HOTKEY):
                time.sleep(0.05)

            self.on_hotkey()

    def on_hotkey(self):
        with self._busy_lock:
            now = time.monotonic()
            if self.is_busy:
                return
            if now - self._last_finished_at < COOLDOWN_SEC:
                return
            self.is_busy = True

        threading.Thread(
            target=self.voice_session,
            daemon=True,
            name="CodaVoiceSession",
        ).start()

    def on_tap(self):
        # Tombol UI memakai guard yang sama dengan hotkey
        self.on_hotkey()

    # ---------- UI ----------
    def _build_ui(self):
        header = tk.Frame(self.root, bg="#0b1220", height=54)
        header.pack(fill=tk.X, padx=10, pady=(10, 6))
        header.pack_propagate(False)

        tk.Label(
            header, text="CODA // COMMAND CENTER",
            fg="#67e8f9", bg="#0b1220",
            font=("Segoe UI", 14, "bold")
        ).pack(side=tk.LEFT, padx=12)

        self.lbl_clock = tk.Label(
            header, text="00:00:00",
            fg="#22d3ee", bg="#0b1220",
            font=("Consolas", 12, "bold")
        )
        self.lbl_clock.pack(side=tk.RIGHT, padx=12)

        main = tk.Frame(self.root, bg="#050a14")
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        left_panel = tk.Frame(main, bg="#07111e", bd=1, relief=tk.SOLID)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # Visualizer: lingkaran konsentris + gelombang ala Jarvis
        self.vis_canvas = tk.Canvas(
            left_panel,
            height=180,
            bg="#030712",
            highlightthickness=0,
            bd=0,
        )
        self.vis_canvas.pack(fill=tk.X, padx=10, pady=(10, 4))
        self._vis_state = "standby"
        self._vis_phase = 0.0

        tk.Label(left_panel, text="SYSTEM METRICS", fg="#94a3b8", bg="#07111e",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(10, 6))

        self.lbl_cpu = tk.Label(left_panel, text="CPU Usage: 0%", fg="#f8fafc", bg="#07111e",
                                font=("Consolas", 10), anchor="w")
        self.lbl_cpu.pack(fill=tk.X, padx=15, pady=5)

        self.lbl_ram = tk.Label(left_panel, text="RAM Usage: 0%", fg="#f8fafc", bg="#07111e",
                                font=("Consolas", 10), anchor="w")
        self.lbl_ram.pack(fill=tk.X, padx=15, pady=5)

        self.lbl_disk = tk.Label(left_panel, text="Disk Usage: 0%", fg="#f8fafc", bg="#07111e",
                                 font=("Consolas", 10), anchor="w")
        self.lbl_disk.pack(fill=tk.X, padx=15, pady=5)

        tk.Label(left_panel, text="CARA PAKAI", fg="#94a3b8", bg="#07111e",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(20, 4))
        tk.Label(left_panel, text=f"Tekan {HOTKEY.upper()}\natau klik TAP TO SPEAK.",
                 fg="#38bdf8", bg="#07111e", font=("Consolas", 10),
                 justify="left").pack(anchor="w", padx=16)

        right_panel = tk.Frame(main, bg="#07111e", bd=1, relief=tk.SOLID)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))

        tk.Label(right_panel, text="LIVE INTELLIGENCE FEED", fg="#94a3b8", bg="#07111e",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=10, pady=(10, 6))

        self.log_box = tk.Text(
            right_panel,
            bg="#030712",
            fg="#67e8f9",
            font=("Consolas", 9),
            bd=0,
            highlightthickness=0,
            wrap="word",
            state=tk.DISABLED
        )
        self.log_box.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        bottom = tk.Frame(self.root, bg="#07111e", height=140)
        bottom.pack(fill=tk.X, padx=10, pady=(6, 12))
        bottom.pack_propagate(False)

        self.lbl_state = tk.Label(
            bottom, text="● STANDBY", fg="#22d3ee", bg="#07111e",
            font=("Segoe UI", 12, "bold")
        )
        self.lbl_state.pack(pady=(12, 6))

        btn_row = tk.Frame(bottom, bg="#07111e")
        btn_row.pack(pady=(0, 8))

        self.btn_talk = tk.Button(
            btn_row,
            text="TAP TO SPEAK",
            bg="#0ea5e9",
            fg="#050a14",
            activebackground="#38bdf8",
            activeforeground="#050a14",
            font=("Segoe UI", 10, "bold"),
            bd=0,
            padx=20,
            pady=8,
            command=self.on_tap
        )
        self.btn_talk.pack(side=tk.LEFT, padx=6)

        self.btn_approve = tk.Button(
            btn_row,
            text="SETUJUI",
            bg="#10b981",
            fg="#052e16",
            activebackground="#34d399",
            activeforeground="#052e16",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=14,
            pady=8,
            state=tk.DISABLED,
            command=self.approve_pending_action
        )
        self.btn_approve.pack(side=tk.LEFT, padx=6)

        self.btn_cancel = tk.Button(
            btn_row,
            text="BATAL",
            bg="#ef4444",
            fg="#450a0a",
            activebackground="#f87171",
            activeforeground="#450a0a",
            font=("Segoe UI", 9, "bold"),
            bd=0,
            padx=14,
            pady=8,
            state=tk.DISABLED,
            command=self.cancel_pending_action
        )
        self.btn_cancel.pack(side=tk.LEFT, padx=6)

        self.lbl_plan = tk.Label(
            bottom,
            text="Plan: tidak ada aksi sensitif menunggu.",
            fg="#94a3b8",
            bg="#07111e",
            font=("Consolas", 8),
            wraplength=700,
            justify="center",
        )
        self.lbl_plan.pack(pady=(0, 6))

    def _start_background_tasks(self):
        threading.Thread(target=self._clock_loop, daemon=True).start()
        threading.Thread(target=self._stats_loop, daemon=True).start()

    def _clock_loop(self):
        while True:
            now = time.strftime("%H:%M:%S")
            self.ui_queue.put(("clock", now))
            time.sleep(1)

    def _stats_loop(self):
        while True:
            try:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                disk = psutil.disk_usage(os.path.abspath(os.sep)).percent
                self.ui_queue.put(("stats", (cpu, ram, disk)))
            except Exception:
                pass
            time.sleep(2)

    def _poll_ui_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == "clock":
                    self.lbl_clock.config(text=payload)
                elif kind == "stats":
                    cpu, ram, disk = payload
                    self.lbl_cpu.config(text=f"CPU Usage: {cpu}%")
                    self.lbl_ram.config(text=f"RAM Usage: {ram}%")
                    self.lbl_disk.config(text=f"Disk Usage: {disk}%")
                elif kind == "log":
                    self.log_box.config(state=tk.NORMAL)
                    self.log_box.insert(tk.END, payload + "\n")
                    self.log_box.see(tk.END)
                    self.log_box.config(state=tk.DISABLED)
                elif kind == "state":
                    text, color = payload
                    self.lbl_state.config(text=text, fg=color)
                    self._vis_state = self._state_to_vis(text)
                elif kind == "button":
                    enabled, label = payload
                    self.btn_talk.config(state=tk.NORMAL if enabled else tk.DISABLED, text=label)
                elif kind == "plan":
                    text, approve_enabled = payload
                    self.lbl_plan.config(text=text)
                    state = tk.NORMAL if approve_enabled else tk.DISABLED
                    self.btn_approve.config(state=state)
                    self.btn_cancel.config(state=state)
        except queue.Empty:
            pass
        finally:
            self.root.after(200, self._poll_ui_queue)

    # ---------- Jarvis-style visualizer ----------
    @staticmethod
    def _state_to_vis(text):
        t = (text or "").upper()
        if "MENDENGARKAN" in t:
            return "listening"
        if "MEMPROSES" in t or "MENUNGGU PERSETUJUAN" in t or "MENJALANKAN PLAN" in t:
            return "thinking"
        if "BERBICARA" in t:
            return "speaking"
        if "ERROR" in t:
            return "error"
        return "standby"

    @staticmethod
    def _vis_palette(state):
        palettes = {
            "standby": ("#164e63", "#22d3ee", "#67e8f9"),
            "listening": ("#065f46", "#34d399", "#a7f3d0"),
            "thinking": ("#1e3a8a", "#60a5fa", "#c7d2fe"),
            "speaking": ("#075985", "#38bdf8", "#bae6fd"),
            "error": ("#7f1d1d", "#f87171", "#fecdd3"),
        }
        return palettes.get(state, palettes["standby"])

    def _animate_visualizer(self):
        c = self.vis_canvas
        try:
            c.delete("all")
            w = c.winfo_width() or 330
            h = c.winfo_height() or 180
            cx, cy = w / 2, h / 2
            state = self._vis_state
            outer, mid, inner = self._vis_palette(state)

            self._vis_phase = (self._vis_phase + 0.09) % (2 * math.pi)
            phase = self._vis_phase

            # Glow tipis di belakang lingkaran
            c.create_oval(cx - 78, cy - 78, cx + 78, cy + 78,
                          outline=outer, width=6)
            c.create_oval(cx - 72, cy - 72, cx + 72, cy + 72,
                          outline=outer, width=2)

            if state == "thinking":
                # Busur berputar saat memproses
                for i in range(3):
                    start = (math.degrees(phase) * (1 + i * 0.6) + i * 120) % 360
                    radius = 34 + i * 16
                    c.create_arc(
                        cx - radius, cy - radius, cx + radius, cy + radius,
                        start=start, extent=65,
                        style="arc", outline=(outer, mid, inner)[i], width=3,
                    )
            else:
                amp = {
                    "standby": 2.0,
                    "listening": 9.0,
                    "speaking": 12.0,
                    "error": 1.5,
                }.get(state, 2.0)
                colors = (outer, mid, inner)
                for i, base_r in enumerate((30, 46, 62)):
                    r = base_r + amp * math.sin(phase + i * 0.8)
                    c.create_oval(
                        cx - r, cy - r, cx + r, cy + r,
                        outline=colors[i], width=2 if i == 0 else 1,
                    )

            if state in ("listening", "speaking"):
                self._draw_wave(c, cx, cy + 62, w * 0.72, state, mid, inner)

            c.create_text(
                cx, cy, text="CODA",
                fill=inner, font=("Consolas", 10, "bold"),
            )
        except tk.TclError:
            pass
        finally:
            try:
                self.root.after(ANIMATION_INTERVAL_MS, self._animate_visualizer)
            except tk.TclError:
                pass

    def _draw_wave(self, canvas, cx, base_y, width, state, color_a, color_b):
        bars = 26
        spacing = width / bars
        speed = 2.0 if state == "speaking" else 1.3
        peak = 16 if state == "speaking" else 11
        for i in range(bars):
            x = cx - width / 2 + i * spacing + spacing / 2
            t = self._vis_phase * speed + i * 0.55
            level = abs(math.sin(t)) * peak + 2
            color = color_a if i % 2 == 0 else color_b
            canvas.create_line(
                x, base_y - level, x, base_y + level,
                fill=color, width=2,
            )

    def log(self, message):
        self.ui_queue.put(("log", message))

    def set_state(self, state_text, color="#22d3ee"):
        self.ui_queue.put(("state", (state_text, color)))

    def set_button(self, enabled, label):
        self.ui_queue.put(("button", (enabled, label)))

    def speak(self, text):
        try:
            engine = pyttsx3.init()
            engine.say(text)
            engine.runAndWait()
            try:
                engine.stop()
            except Exception:
                pass
        except Exception as e:
            self.log(f"[TTS Error] {e}")

    # ---------- Plan / approval (aksi sensitif) ----------
    def set_plan_status(self, text, approve_enabled=False):
        self.ui_queue.put(("plan", (text, approve_enabled)))

    def _set_pending_action(self, action):
        with self._pending_lock:
            self.pending_action = action
        if action:
            self.set_plan_status(f"PLAN (butuh izin): {action['label']}", True)
            self.log(f"[Plan] {action['label']}")
            detail = action.get("detail")
            if detail:
                for line in str(detail).splitlines()[:8]:
                    self.log(f"[Plan] {line}")
            self.log("[Plan] Klik SETUJUI untuk eksekusi, atau BATAL.")
        else:
            self.set_plan_status("Plan: tidak ada aksi sensitif menunggu.", False)

    def _get_pending_action(self):
        with self._pending_lock:
            return self.pending_action

    def approve_pending_action(self):
        action = self._get_pending_action()
        if not action:
            self.log("[Plan] Tidak ada aksi yang menunggu persetujuan.")
            return

        def _run():
            with self._busy_lock:
                if self.is_busy:
                    self.log("[Plan] Sistem sedang sibuk, coba lagi setelah selesai.")
                    return
                self.is_busy = True
            try:
                self.set_button(False, "MENJALANKAN...")
                self.set_state("● MENJALANKAN PLAN...", "#f59e0b")
                result = action["execute"]()
                self.log(f"[Action] {result}")
                self.speak(str(result))
                self._set_pending_action(None)
                self.set_state("● STANDBY", "#22d3ee")
            except Exception as e:
                self.log(f"[Action Error] {e}")
                self.set_state("● ERROR", "#f87171")
            finally:
                with self._busy_lock:
                    self.is_busy = False
                    self._last_finished_at = time.monotonic()
                self.set_button(True, "TAP TO SPEAK")

        threading.Thread(target=_run, daemon=True, name="CodaApprovedAction").start()

    def cancel_pending_action(self):
        action = self._get_pending_action()
        if not action:
            self.log("[Plan] Tidak ada aksi untuk dibatalkan.")
            return
        self._set_pending_action(None)
        self.log("[Plan] Aksi dibatalkan.")
        self.speak("Baik, aksi dibatalkan.")
        self.set_state("● STANDBY", "#22d3ee")

    # ---------- Intent / command routing ----------
    def _extract_path_hint(self, text):
        m = re.search(r"([A-Za-z]:\\[^\n\r\"']+)", text)
        if m:
            return m.group(1).strip().rstrip(".!?")
        lowered = text.lower()
        for key in [" di folder ", " di ", " folder "]:
            if key in lowered:
                candidate = text.lower().split(key, 1)[1].strip().strip('"').strip("'")
                mapping = {
                    "downloads": os.path.join(DEFAULT_USER_DIR, "Downloads"),
                    "download": os.path.join(DEFAULT_USER_DIR, "Downloads"),
                    "documents": os.path.join(DEFAULT_USER_DIR, "Documents"),
                    "dokumen": os.path.join(DEFAULT_USER_DIR, "Documents"),
                    "desktop": os.path.join(DEFAULT_USER_DIR, "Desktop"),
                    "pictures": os.path.join(DEFAULT_USER_DIR, "Pictures"),
                    "gambar": os.path.join(DEFAULT_USER_DIR, "Pictures"),
                    "videos": os.path.join(DEFAULT_USER_DIR, "Videos"),
                    "video": os.path.join(DEFAULT_USER_DIR, "Videos"),
                    "music": os.path.join(DEFAULT_USER_DIR, "Music"),
                    "musik": os.path.join(DEFAULT_USER_DIR, "Music"),
                }
                for k, v in mapping.items():
                    if candidate == k or candidate.startswith(k + " ") or candidate.startswith(k + "."):
                        return v
                if candidate:
                    return candidate
        return None

    def _handle_local_command(self, user_text):
        # Returns: {handled, reply, pending, speak}
        lower = user_text.lower().strip()
        pending = self._get_pending_action()

        # Konfirmasi suara untuk aksi pending
        if pending:
            if any(w in lower for w in ["setuju", "lanjut", "jalankan", "ya eksekusi", "oke jalankan", "ya lanjut", "gas", "oke lanjut"]):
                self.log("[Voice] Konfirmasi suara: setuju.")
                try:
                    self.set_state("● MENJALANKAN PLAN...", "#f59e0b")
                    result = pending["execute"]()
                    self._set_pending_action(None)
                    return {"handled": True, "reply": str(result), "pending": None, "speak": True}
                except Exception as e:
                    self._set_pending_action(None)
                    return {"handled": True, "reply": f"Gagal menjalankan aksi: {e}", "pending": None, "speak": True}
            if any(w in lower for w in ["batal", "jangan", "tidak", "nggak", "ga jadi", "gak jadi", "cancel", "stop"]):
                self._set_pending_action(None)
                return {"handled": True, "reply": "Baik, aksi dibatalkan.", "pending": None, "speak": True}

        # Cari file (read-only, aman)
        if lower.startswith("cari file") or lower.startswith("carikan file") or "cari file" in lower:
            query = lower
            for prefix in ["tolong carikan file", "tolong cari file", "carikan file", "cari file"]:
                if prefix in query:
                    query = query.split(prefix, 1)[1].strip()
                    break
            query = query.replace("bernama", "").replace("nama", "").strip(" :")
            if not query:
                return {"handled": True, "reply": "Sebutkan nama file yang mau dicari.", "pending": None, "speak": True}
            base = self._extract_path_hint(user_text) or None
            result = cari_file(query, base_dir=base)
            return {"handled": True, "reply": result, "pending": None, "speak": False}

        # Info file/folder (read-only)
        if lower.startswith("info file") or lower.startswith("info folder"):
            path_hint = self._extract_path_hint(user_text)
            if not path_hint:
                return {"handled": True, "reply": "Sebutkan path file/folder yang ingin dicek.", "pending": None, "speak": True}
            return {"handled": True, "reply": info_file(path_hint), "pending": None, "speak": False}

        # Rapihin file (sensitif saat eksekusi) -> PLAN dulu
        if "rapihin" in lower or "rapikan" in lower or "bereskan file" in lower:
            folder = self._extract_path_hint(user_text) or os.path.join(DEFAULT_USER_DIR, "Downloads")
            plan = rapihin_file(folder, dry_run=True)
            if not plan.get("ok"):
                return {"handled": True, "reply": plan.get("message", "Gagal membuat rencana."), "pending": None, "speak": True}
            if not plan.get("plan"):
                return {"handled": True, "reply": plan.get("message", "Tidak ada yang perlu dirapikan."), "pending": None, "speak": True}
            action = {
                "type": "rapihin_file_execute",
                "label": f"Rapikan {len(plan['plan'])} file di {folder} (pindah ke subfolder kategori).",
                "detail": plan.get("message"),
                "execute": lambda f=folder: rapihin_file(f, dry_run=False).get("message", "Selesai."),
            }
            return {"handled": True, "reply": plan.get("message") + "\n\nIni aksi sensitif. Klik SETUJUI atau bilang 'lanjutkan'.", "pending": action, "speak": True}

        # Kirim ke n8n (sensitif) -> PLAN dulu
        if "n8n" in lower:
            if not N8N_WEBHOOK_URL:
                return {"handled": True, "reply": "N8N_WEBHOOK_URL belum diisi di .env.", "pending": None, "speak": True}
            action = {
                "type": "kirim_ke_n8n",
                "label": "Kirim prompt ke webhook n8n.",
                "detail": f"Payload akan dikirim ke: {N8N_WEBHOOK_URL[:40]}...",
                "execute": lambda t=user_text, u=N8N_WEBHOOK_URL: kirim_ke_n8n(t, u),
            }
            return {"handled": True, "reply": "Rencana siap: kirim data ke n8n. Ini aksi sensitif, butuh persetujuan.", "pending": action, "speak": True}

        # Buka aplikasi (langsung, non-sensitif)
        if lower.startswith("buka ") or lower.startswith("bukain ") or lower == "buka":
            result = buka_aplikasi(user_text)
            return {"handled": True, "reply": result, "pending": None, "speak": True}

        return {"handled": False, "reply": None, "pending": None, "speak": False}

    # ---------- API retry helpers ----------
    @staticmethod
    def _short_error(e):
        return str(e).replace("\n", " ")[:180]

    @staticmethod
    def _is_transient_error(e):
        raw = (
            getattr(e, "status_code", None)
            or getattr(e, "code", None)
            or getattr(e, "status", None)
            or ""
        )
        code = str(raw).upper()
        # Kode numerik lebih dipercaya daripada kata kunci di pesan
        if code.isdigit():
            return code in {"429", "500", "502", "503", "504"}
        if code in {"UNAVAILABLE", "RESOURCE_EXHAUSTED", "INTERNAL", "DEADLINE_EXCEEDED"}:
            return True
        text = str(e).lower()
        markers = (
            "503", "429", "unavailable", "high demand", "resource_exhausted",
            "rate limit", "too many requests", "timeout", "timed out",
            "temporarily", "connection", "overloaded", "try again later",
            "500", "502", "504", "internal error",
        )
        return any(m in text for m in markers)

    def _transcribe_with_groq(self, wav_path):
        last_error = None
        for attempt in range(1, API_MAX_RETRIES + 1):
            try:
                with open(wav_path, "rb") as f:
                    return self.groq_client.audio.transcriptions.create(
                        file=(wav_path, f.read()),
                        model="whisper-large-v3-turbo",
                        language="id",
                    )
            except Exception as e:
                last_error = e
                self.log(f"[Groq] Percobaan {attempt}/{API_MAX_RETRIES} gagal: {self._short_error(e)}")
                if not self._is_transient_error(e) or attempt == API_MAX_RETRIES:
                    break
                time.sleep(API_RETRY_BASE_DELAY * (2 ** (attempt - 1)))
        raise last_error

    def _generate_with_gemini(self, prompt, system_instruction):
        config = types.GenerateContentConfig(system_instruction=system_instruction)
        last_error = None

        for model in GEMINI_MODEL_CANDIDATES:
            for attempt in range(1, API_MAX_RETRIES + 1):
                try:
                    response = self.genai_client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=config,
                    )
                    answer = (getattr(response, "text", "") or "").strip()
                    if not answer:
                        raise RuntimeError("Respons Gemini kosong")
                    if model != GEMINI_MODEL_CANDIDATES[0]:
                        self.log(f"[Gemini] Fallback aktif: {model}")
                    return answer
                except Exception as e:
                    last_error = e
                    self.log(
                        f"[Gemini] {model} percobaan {attempt}/{API_MAX_RETRIES} gagal: "
                        f"{self._short_error(e)}"
                    )
                    if not self._is_transient_error(e):
                        raise
                    if attempt == API_MAX_RETRIES:
                        break
                    time.sleep(API_RETRY_BASE_DELAY * (2 ** (attempt - 1)))

        raise RuntimeError(f"Semua model Gemini gagal. Terakhir: {self._short_error(last_error)}")

    # ---------- Voice session ----------
    def voice_session(self):
        temp_wav = "temp_audio.wav"
        try:
            self.set_button(False, "MENDENGARKAN...")
            self.set_state("● MENDENGARKAN...", "#34d399")
            self.log("[Voice] Mendengarkan...")

            if not self.groq_client or not self.genai_client:
                self.log("[Error] API Key belum lengkap di .env")
                self.set_state("● ERROR", "#f87171")
                return

            sample_rate = 16000
            duration_sec = 5
            channels = 1

            recording = sd.rec(
                int(sample_rate * duration_sec),
                samplerate=sample_rate,
                channels=channels,
                dtype="int16",
            )
            sd.wait()
            wavfile.write(temp_wav, sample_rate, recording)

            # Filter durasi minimal + ambang RMS sebelum kirim ke Whisper
            audio = recording.astype(np.float32).flatten()
            actual_duration = float(len(audio) / sample_rate) if sample_rate > 0 else 0.0
            rms = float(np.sqrt(np.mean(audio ** 2))) if len(audio) > 0 else 0.0

            if actual_duration < MIN_AUDIO_DURATION_SEC:
                self.log(f"[Voice] Audio terlalu pendek ({actual_duration:.2f}s), diabaikan.")
                self.set_state("● STANDBY", "#22d3ee")
                return

            if rms < SILENCE_RMS_THRESHOLD:
                self.log(f"[Voice] Tidak ada suara terdeteksi (RMS {rms:.1f} terlalu rendah).")
                self.set_state("● STANDBY", "#22d3ee")
                return

            transcription = self._transcribe_with_groq(temp_wav)

            user_text = (getattr(transcription, "text", "") or "").strip()
            if not user_text:
                self.set_state("● STANDBY", "#22d3ee")
                self.log("[Voice] Tidak ada suara terdeteksi.")
                return

            # Filter halusinasi Whisper saat hening
            normalized = user_text.lower().strip(" .!?,\"'`")
            hallucinations = {
                "terima kasih",
                "terima kasih banyak",
                "thank you",
                "subtitle",
                "selamat tinggal",
                "thanks for watching",
                "terima kasih telah menonton",
                "subtitles",
                "silakan like dan subscribe",
            }
            if normalized in hallucinations and (actual_duration < 1.2 or rms < 300.0):
                self.log(f"[Voice] Diabaikan (kemungkinan halusinasi): {user_text} "
                         f"(dur={actual_duration:.2f}s, rms={rms:.1f})")
                self.set_state("● STANDBY", "#22d3ee")
                return

            self.log(f"[User] {user_text}")
            self.set_state("● MEMPROSES...", "#60a5fa")

            # 1) Coba command lokal (file/app/plan sensitif)
            local = self._handle_local_command(user_text)
            if local.get("handled"):
                reply = local.get("reply") or "Selesai."
                self.log(f"[Coda] {reply}")
                if local.get("pending"):
                    self._set_pending_action(local["pending"])
                if local.get("speak", True):
                    self.set_state("● BERBICARA...", "#38bdf8")
                    self.speak(reply)
                if self._get_pending_action():
                    self.set_state("● MENUNGGU PERSETUJUAN...", "#f59e0b")
                else:
                    self.set_state("● STANDBY", "#22d3ee")
                return

            # 2) Pertanyaan umum/pengetahuan -> Gemini
            prompt = (
                f"Pertanyaan/perintah user: {user_text}\n"
                "Jika ini pertanyaan pengetahuan, jawab jelas dan ringkas dalam Bahasa Indonesia. "
                "Jika user minta aksi sistem yang berisiko, sarankan mode plan/konfirmasi dulu."
            )
            answer = self._generate_with_gemini(
                prompt,
                system_instruction=(
                    "Kamu adalah Coda, asisten desktop Jarvis-style berbahasa Indonesia. "
                    "Jawab singkat, jelas, natural. Bisa menjawab pengetahuan umum, memberi saran, "
                    "dan menjelaskan langkah. Maksimal 4 kalimat kecuali user minta detail."
                ),
            )
            self.log(f"[Coda] {answer}")
            self.set_state("● BERBICARA...", "#38bdf8")
            self.speak(answer)
            self.set_state("● STANDBY", "#22d3ee")

        except Exception as e:
            self.log(f"[Error] {e}")
            self.set_state("● ERROR", "#f87171")
            self.root.after(1500, lambda: self.set_state("● STANDBY", "#22d3ee"))
        finally:
            if os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except OSError:
                    pass

            # is_busy baru dilepas SETELAH transkripsi + Gemini + TTS selesai
            with self._busy_lock:
                self.is_busy = False
                self._last_finished_at = time.monotonic()
            self.set_button(True, "TAP TO SPEAK")


if __name__ == "__main__":
    root = tk.Tk()
    app = CodaCommandCenter(root)
    root.mainloop()
