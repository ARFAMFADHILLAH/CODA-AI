import os
import threading
import time

import numpy as np
import sounddevice as sd
import scipy.io.wavfile as wavfile
import keyboard
import pyttsx3
from dotenv import load_dotenv
from groq import Groq
import google.genai as genai

from tools import buka_aplikasi, kirim_ke_n8n

load_dotenv(override=True)

GROQ_API_KEY = (os.getenv("GROQ_API_KEY") or "").strip().strip('"').strip("'")
GEMINI_API_KEY = (os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
N8N_WEBHOOK_URL = (os.getenv("N8N_WEBHOOK_URL") or "").strip().strip('"').strip("'")
HOTKEY = (os.getenv("HOTKEY") or "ctrl+shift+space").strip().strip('"').strip("'")
VOICE = (os.getenv("VOICE") or "id-ID-ArdiNeural").strip().strip('"').strip("'")

COOLDOWN_SEC = 0.8
MIN_AUDIO_DURATION_SEC = 0.5
SILENCE_RMS_THRESHOLD = 120.0

# Retry + fallback model saat Gemini/Groq sedang high demand (503/429)
API_MAX_RETRIES = 3
API_RETRY_BASE_DELAY = 1.0
GEMINI_MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
]


class VoiceEngine:
    def __init__(self, update_ui_callback=None):
        self.update_ui = update_ui_callback
        self.is_running = True
        self.groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None
        self.genai_client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
        self.engine = pyttsx3.init()

        # SATU lock + flag global is_busy (bukan is_recording)
        self.is_busy = False
        self._busy_lock = threading.Lock()
        self._last_finished_at = 0.0
        self._listener_started = False

        # Listener hotkey hanya dipasang SATU KALI saat startup
        self._start_hotkey_listener()

    # ---------- Hotkey listener (single instance) ----------
    def _start_hotkey_listener(self):
        with self._busy_lock:
            if self._listener_started:
                return
            self._listener_started = True
        threading.Thread(
            target=self._hotkey_listener_loop,
            daemon=True,
            name="CodaVoiceHotkeyListener",
        ).start()

    def _hotkey_listener_loop(self):
        while self.is_running:
            try:
                keyboard.wait(HOTKEY)
            except Exception as e:
                print(f"[System] Hotkey wait error: {e}")
                time.sleep(0.5)
                continue

            # Cegah key-repeat Windows: tunggu pelepasan tombol sebelum next wait()
            while keyboard.is_pressed(HOTKEY):
                time.sleep(0.05)

            self.trigger_listening()

    def trigger_listening(self):
        with self._busy_lock:
            now = time.monotonic()
            if self.is_busy:
                return
            if now - self._last_finished_at < COOLDOWN_SEC:
                return
            self.is_busy = True

        threading.Thread(
            target=self.process_voice_session,
            daemon=True,
            name="CodaVoiceSession",
        ).start()

    def notify_ui(self, state, text=""):
        if self.update_ui:
            self.update_ui(state, text)

    def play_audio_response(self, text):
        try:
            self.notify_ui("speaking", text)
            self.engine.say(text)
            self.engine.runAndWait()
        except Exception as e:
            print(f"[TTS Error] {e}")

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

    def _log(self, message):
        self.notify_ui("log", message)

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
                self._log(f"[Groq] Percobaan {attempt}/{API_MAX_RETRIES} gagal: {self._short_error(e)}")
                if not self._is_transient_error(e) or attempt == API_MAX_RETRIES:
                    break
                time.sleep(API_RETRY_BASE_DELAY * (2 ** (attempt - 1)))
        raise last_error

    def _generate_with_gemini(self, prompt, system_instruction):
        config = genai.GenerateContentConfig(system_instruction=system_instruction)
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
                        self._log(f"[Gemini] Fallback aktif: {model}")
                    return answer
                except Exception as e:
                    last_error = e
                    self._log(
                        f"[Gemini] {model} percobaan {attempt}/{API_MAX_RETRIES} gagal: "
                        f"{self._short_error(e)}"
                    )
                    if not self._is_transient_error(e):
                        raise
                    if attempt == API_MAX_RETRIES:
                        break
                    time.sleep(API_RETRY_BASE_DELAY * (2 ** (attempt - 1)))

        raise RuntimeError(f"Semua model Gemini gagal. Terakhir: {self._short_error(last_error)}")

    def process_voice_session(self):
        temp_wav = "temp_audio.wav"
        sample_rate = 16000
        duration_sec = 5

        try:
            if not self.groq_client or not self.genai_client:
                self.notify_ui("idle", "API Key belum diisi di .env")
                return

            self.notify_ui("listening", "Mendengarkan suara...")

            arr = sd.rec(
                int(sample_rate * duration_sec),
                samplerate=sample_rate,
                channels=1,
                dtype="int16",
                blocksize=1024,
            )
            sd.wait()
            wavfile.write(temp_wav, sample_rate, arr)

            # Filter durasi minimal + RMS sebelum Groq
            audio = arr.astype(np.float32).flatten()
            actual_duration = float(len(audio) / sample_rate) if sample_rate > 0 else 0.0
            rms = float(np.sqrt(np.mean(audio ** 2))) if len(audio) > 0 else 0.0

            if actual_duration < MIN_AUDIO_DURATION_SEC:
                self.notify_ui("idle", f"Audio terlalu pendek ({actual_duration:.2f}s), diabaikan.")
                return

            if rms < SILENCE_RMS_THRESHOLD:
                self.notify_ui("idle", f"Tidak ada suara terdeteksi (RMS {rms:.1f} terlalu rendah).")
                return

            transcription = self._transcribe_with_groq(temp_wav)

            user_text = (getattr(transcription, "text", "") or "").strip()
            if not user_text:
                self.notify_ui("idle", "Tidak ada suara terdeteksi.")
                return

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
                self.notify_ui("idle", f"Diabaikan (kemungkinan halusinasi): {user_text}")
                return

            self.notify_ui("thinking", f"User: {user_text}")

            tool_response = None
            text_lower = user_text.lower()
            if "buka" in text_lower:
                tool_response = buka_aplikasi(user_text)
            elif "n8n" in text_lower and N8N_WEBHOOK_URL:
                tool_response = kirim_ke_n8n(user_text, N8N_WEBHOOK_URL)

            prompt = f"User: {user_text}\nCatatan Tool: {tool_response if tool_response else 'Tidak ada'}"
            answer = self._generate_with_gemini(
                prompt,
                system_instruction=(
                    "Kamu adalah Coda, asisten pribadi command center futuristik "
                    "berbahasa Indonesia. Jawab singkat, natural, tegas, maksimal 2 kalimat."
                ),
            )
            self.play_audio_response(answer)
            self.notify_ui("idle", answer)

        except Exception as e:
            self.notify_ui("idle", f"Error: {e}")
        finally:
            if os.path.exists(temp_wav):
                try:
                    os.remove(temp_wav)
                except OSError:
                    pass

            # is_busy dilepas hanya setelah seluruh sesi (termasuk TTS) selesai
            with self._busy_lock:
                self.is_busy = False
                self._last_finished_at = time.monotonic()
