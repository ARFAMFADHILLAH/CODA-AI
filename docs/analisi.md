# Analysis — CODA

## 1. Analisis Kebutuhan
CODA butuh menjawab 2 kebutuhan utama:
1. **Akses cepat** ke aksi desktop lewat suara (low friction).
2. **Kontrol aman** saat aksi berpotensi mengubah data (file/webhook).

Artinya sistem harus memisahkan:
- **Aksi non-sensitif (read-only / low-risk)** → bisa langsung jalan.
- **Aksi sensitif (write / external side-effect)** → wajib plan + approval.

## 2. Analisis Arsitektur Saat Ini

### Komponen Utama
- `coda.py` — orchestrator utama (UI, hotkey, voice session, routing, Gemini/Groq, approval flow)
- `tools.py` — tool lokal (buka app, cari file, rapihin file, n8n)
- `.env` — konfigurasi secret lokal
- `assets/` — logo/banner README

### Flow Runtime
1. User trigger (hotkey/tombol)
2. Guard `is_busy` + lock + cooldown
3. Rekam audio (5 detik)
4. Validasi durasi + RMS
5. Transkripsi Groq Whisper
6. Filter halusinasi
7. Routing intent:
   - lokal non-sensitif → eksekusi langsung
   - lokal sensitif → buat plan, tunggu approval
   - pertanyaan umum → Gemini (retry+fallback)
8. TTS + kembali standby

## 3. Analisis Risiko Teknis

### A. Double Trigger Hotkey
**Penyebab umum:** hook key press/release, key repeat, spam trigger.  
**Mitigasi saat ini:**
- single listener (`keyboard.wait` loop)
- tunggu key release (`keyboard.is_pressed` loop)
- `is_busy` + lock
- cooldown 0.8 detik
- `is_busy` baru dilepas di `finally`

### B. Halusinasi Whisper Saat Hening
**Penyebab:** audio kosong/noise kecil tetap dikirim ke STT.  
**Mitigasi saat ini:**
- minimal durasi
- RMS threshold
- filter frasa halusinasi umum (termasuk "terima kasih")

### C. API Gemini Overload (503)
**Penyebab:** high demand / transient service issue.  
**Mitigasi saat ini:**
- retry exponential backoff
- fallback ke kandidat model Gemini lain
- klasifikasi transient vs non-transient error

### D. Aksi Sensitif Tanpa Izin
**Contoh:** pindah file massal, kirim webhook.  
**Mitigasi saat ini:**
- plan preview dulu
- status "MENUNGGU PERSETUJUAN"
- tombol SETUJUI/BATAL + konfirmasi suara

## 4. Analisis UX
### Kelebihan
- Visual state jelas (Jarvis-like)
- Satu tombol utama (simple)
- Log transparan untuk debugging user

### Potensi Peningkatan
- indikator level mic real-time
- riwayat command (session history)
- mode "dry-run only" global
- daftar plan yang lebih detail (scrollable panel)

## 5. Analisis Keamanan (Ringkas)
- Secret di `.env`, bukan di source code
- `.gitignore` mencegah `.env` dan artefak sensitif masuk repo
- Operasi file dibatasi ke root user yang aman
- Tidak ada eksekusi shell arbitrary dari input suara

## 6. Rekomendasi Lanjutan
1. Tambah `docs/` checklist rilis (test manual + security checklist).
2. Tambah mode konfigurasi sensitivitas (mis. folder yang boleh di-rapikan).
3. Tambah audit log lokal untuk aksi sensitif yang disetujui.
4. Pisahkan modul intent parser agar mudah dites.
5. Tambah unit test untuk parser intent dan guard approval.