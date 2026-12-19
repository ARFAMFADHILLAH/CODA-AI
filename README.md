<div align="center">

<img src="assets/coda-banner.svg" alt="CODA Banner" width="100%" />

<br/>

<img src="assets/coda-logo.svg" alt="CODA Logo" width="180" />

# CODA

### Jarvis-Style Voice Desktop Assistant untuk Windows

<p>
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows-0ea5e9?style=for-the-badge&logo=windows&logoColor=white" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-22c55e?style=for-the-badge&logo=python&logoColor=white" />
  <img alt="UI" src="https://img.shields.io/badge/UI-Tkinter_Native-38bdf8?style=for-the-badge" />
  <img alt="Mode" src="https://img.shields.io/badge/Safety-Plan_%2B_Approval-f59e0b?style=for-the-badge" />
</p>

<p>
  <b>Voice command • Jarvis visualizer • File tools • Gemini fallback • Aman untuk aksi sensitif</b>
</p>

</div>

---

## ✨ Preview

<div align="center">
  <img src="assets/coda-logo.svg" alt="Coda Animated Logo" width="220" />
  <p><i>Logo animasi CODA (SVG) — gaya reactor / command center.</i></p>
</div>

> Tampilan utama aplikasi menggunakan **Tkinter Canvas** (native) dengan animasi lingkaran konsentris + gelombang suara real-time sesuai state (`STANDBY`, `MENDENGARKAN`, `MEMPROSES`, `BERBICARA`).

---

## 🧩 Fitur Utama (Cards)

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🎙️ Voice Assistant</h3>
      <ul>
        <li>Push-to-talk via tombol <b>TAP TO SPEAK</b> atau hotkey.</li>
        <li>STT pakai <b>Groq Whisper</b> (<code>whisper-large-v3-turbo</code>, Bahasa Indonesia).</li>
        <li>Respons AI pakai <b>Gemini</b> dengan retry + fallback otomatis saat 503/high demand.</li>
        <li>TTS lokal dengan <code>pyttsx3</code>.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🛡️ Plan Mode + Approval</h3>
      <ul>
        <li>Aksi sensitif <b>tidak langsung dieksekusi</b>.</li>
        <li>Coda menampilkan rencana aksi di log sebelum jalan.</li>
        <li>Konfirmasi lewat tombol <b>SETUJUI / BATAL</b> atau suara (“lanjutkan / batal”).</li>
        <li>Cocok untuk operasi file & pengiriman webhook.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🗂️ File & Desktop Tools</h3>
      <ul>
        <li><b>Cari file/folder</b> (read-only, area user aman).</li>
        <li><b>Rapikan folder</b> berdasarkan kategori (dry-run dulu, eksekusi butuh izin).</li>
        <li><b>Info file/folder</b> (ukuran, waktu modifikasi).</li>
        <li><b>Buka aplikasi</b>: VS Code, Notepad, Calculator, Chrome, Explorer, Terminal.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>🛰️ Jarvis Visualizer</h3>
      <ul>
        <li>Animasi lingkaran konsentris (pulse/glow).</li>
        <li>Gelombang bar saat mendengar/berbicara.</li>
        <li>Arc berputar saat memproses.</li>
        <li>Ringan, native, tanpa WebView2.</li>
      </ul>
    </td>
  </tr>
</table>

---

## 🚀 Quick Start

### 1) Install dependensi
```powershell
cd C:\Users\<nama-user>\Documents\Projek\coda
python -m pip install -r requirements.txt
```

### 2) Siapkan `.env`
```powershell
copy .env.example .env
```

Isi nilai berikut:

```env
GROQ_API_KEY=isi_key_groq_kamu
GEMINI_API_KEY=isi_key_gemini_kamu
N8N_WEBHOOK_URL=
HOTKEY=ctrl+shift+space
VOICE=id-ID-ArdiNeural
```

### 3) Jalankan Coda
```powershell
python coda.py
```

> Untuk mode background Windows: double-click `start_coda.vbs`.

---

## 🎮 Cara Pakai

1. Jalankan aplikasi.
2. Klik **`TAP TO SPEAK`** atau tekan hotkey (`Ctrl + Shift + Space`).
3. Bicara ±5 detik.
4. Coda akan mendengar → memproses → menjawab (teks + suara).

### Contoh Perintah

| Kategori | Contoh Perintah | Mode |
|---|---|---|
| 📂 Cari file | `Cari file laporan di folder Documents` | Langsung (aman/read-only) |
| 🧹 Rapikan folder | `Rapihin folder Downloads` | **Plan + Approval** |
| 📄 Info file | `Info file C:\Users\...\file.txt` | Langsung (aman/read-only) |
| 🖥️ Buka aplikasi | `Buka VS Code` / `Buka kalkulator` | Langsung |
| 🔗 Kirim n8n | `Kirim catatan ini ke n8n` | **Plan + Approval** |
| 🧠 Pengetahuan | `Jelaskan apa itu black hole singkat` | Langsung (Gemini) |

### Konfirmasi Aksi Sensitif
Saat ada aksi sensitif, Coda akan masuk status **`MENUNGGU PERSETUJUAN`**.

- ✅ Klik **SETUJUI** untuk menjalankan rencana
- ❌ Klik **BATAL** untuk membatalkan
- 🎙️ Atau lewat suara: **"lanjutkan / setuju"** / **"batal / jangan"**

---

## 🗺️ Struktur Folder

```text
coda/
├─ assets/
│  ├─ coda-banner.svg       # Banner animasi (README)
│  └─ coda-logo.svg         # Logo animasi (README/app identity)
├─ docs/
│  ├─ prd.md                # Product Requirement Document
│  ├─ analisi.md            # Analisis sistem & teknis
│  └─ security.md           # Kebijakan keamanan & privasi
├─ legacy/
│  ├─ web/                  # UI web legacy (tidak dipakai coda.py saat ini)
│  │  ├─ index.html
│  │  ├─ style.css
│  │  └─ app.js
│  ├─ ui.py                 # UI legacy
│  ├─ voice_engine.py       # Engine suara alternatif (legacy/opsional)
│  └─ psutil_monitor.py    # Utility monitor sistem (legacy/opsional)
├─ scripts/
│  └─ test_groq.py          # Tes koneksi Groq
├─ .env                     # Konfigurasi lokal (RAHASIA, jangan commit)
├─ .env.example             # Template env
├─ .gitignore               # Proteksi file sensitif/temp
├─ coda.py                  # Entry point utama (Tkinter + voice + plan mode)
├─ tools.py                 # Tools: buka app, cari file, rapihin file, n8n
├─ requirements.txt         # Dependensi Python
├─ start_coda.vbs           # Launcher background Windows
└─ README.md                # Dokumentasi
```

---

## 🔐 Keamanan & Privasi

- API key dibaca dari `.env` (tidak hardcode di source code).
- Diagnostic key hanya menampilkan **panjang + masked preview**, bukan key penuh.
- Operasi file dibatasi ke area user yang aman (default: Desktop/Documents/Downloads/Pictures/Videos/Music).
- Aksi sensitif (pindah file / kirim webhook) memakai **Plan + Approval**.
- File audio sementara (`temp_audio.wav`) dihapus setelah sesi selesai.

---

## 🛠️ Troubleshooting

<details>
<summary><b>401 invalid_api_key (Groq)</b></summary>

- Pastikan `GROQ_API_KEY` di `.env` valid.
- Jalankan ulang `python coda.py` (app pakai `load_dotenv(override=True)`).
- Cek log diagnostic: panjang key & preview harus sesuai.

</details>

<details>
<summary><b>503 model high demand (Gemini)</b></summary>

- Coda otomatis retry + fallback ke model Gemini lain yang tersedia.
- Coba lagi beberapa saat jika semua model sedang sibuk.

</details>

<details>
<summary><b>Hotkey dobel / dobel rekam</b></summary>

- Pastikan hanya 1 instance Coda yang berjalan.
- Versi saat ini memakai guard `is_busy` + lock + cooldown + tunggu tombol dilepas.

</details>

<details>
<summary><b>Whisper muncul "Terima kasih." padahal diam</b></summary>

- Sudah ada filter durasi minimum, RMS silence threshold, dan filter halusinasi.

</details>

---

## 📦 Tech Stack

<div align="center">

| Layer | Tech |
|---|---|
| UI | Tkinter (native), Canvas animation |
| STT | Groq Whisper (`whisper-large-v3-turbo`) |
| LLM | Google Gemini (retry + model fallback) |
| TTS | pyttsx3 (offline/local) |
| Audio | sounddevice + scipy |
| Hotkey | keyboard (global hotkey listener) |

</div>

---

## 📄 License & Copyright

<div align="center">

**Copyright © 2026 Coda Project**  
All rights reserved.

<sub>Gunakan untuk kebutuhan pribadi/internal sesuai ketentuan pemilik proyek.</sub>

<br/><br/>

**Made by Arfa with ❤️**

</div>