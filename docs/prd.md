# PRD — CODA (Desktop Voice Assistant)

## 1. Ringkasan Produk
**CODA** adalah asisten desktop suara untuk Windows dengan tampilan command-center ala Jarvis.  
Fokus produk: ringan, cepat dipakai, aman untuk aksi sensitif, dan membantu tugas harian di desktop.

## 2. Tujuan Produk
- Menyediakan asisten suara desktop yang bisa dipakai cepat via hotkey/tombol.
- Membantu perintah harian: buka aplikasi, cari file, rapikan folder, tanya pengetahuan umum.
- Mencegah aksi berisiko berjalan otomatis dengan **Plan + Approval**.

## 3. Target Pengguna
- Pengguna Windows yang ingin asisten desktop ringan.
- Pengguna yang butuh workflow cepat (voice + command center).
- Pengguna yang ingin automasi lokal dengan kontrol izin.

## 4. Masalah yang Diselesaikan
- Akses tugas desktop masih manual (cari file, buka app, rapikan folder).
- Asisten suara sering tidak aman jika langsung eksekusi aksi sensitif.
- UX asisten desktop sering berat/rumit.

## 5. Ruang Lingkup (MVP / Current)
### In Scope
- Push-to-talk (hotkey & tombol UI)
- STT Bahasa Indonesia (Groq Whisper)
- Respons AI (Gemini + fallback model)
- TTS lokal (pyttsx3)
- Visualizer Jarvis-style (Tkinter Canvas)
- Command lokal: buka aplikasi, cari file, info file/folder
- Plan + Approval untuk aksi sensitif:
  - rapikan folder (pindah file)
  - kirim webhook n8n

### Out of Scope (sementara)
- Eksekusi shell bebas tanpa batas
- Akses file di luar area user yang diizinkan
- Integrasi cloud multi-user
- Autonomi penuh tanpa konfirmasi

## 6. User Stories
- Sebagai user, saya ingin menekan hotkey lalu bicara agar Coda merespons cepat.
- Sebagai user, saya ingin mencari file tanpa membuka Explorer manual.
- Sebagai user, saya ingin merapikan folder, tapi melihat rencana dulu sebelum dieksekusi.
- Sebagai user, saya ingin menolak aksi sensitif dengan tombol atau suara.
- Sebagai user, saya ingin jawaban singkat untuk pertanyaan pengetahuan umum.

## 7. Functional Requirements
- FR-01: Sistem bisa merekam audio singkat dan mentranskrip suara.
- FR-02: Sistem bisa menampilkan status (`STANDBY`, `MENDENGARKAN`, `MEMPROSES`, `BERBICARA`, `ERROR`).
- FR-03: Sistem bisa menjalankan command lokal non-sensitif langsung.
- FR-04: Sistem wajib membuat plan untuk aksi sensitif sebelum eksekusi.
- FR-05: User bisa menyetujui/membatalkan plan via UI atau suara.
- FR-06: Sistem memfilter audio hening/terlalu pendek untuk mengurangi halusinasi STT.
- FR-07: Sistem melakukan retry/fallback saat API model overload (503/429).

## 8. Non-Functional Requirements
- **Keamanan:** API key tidak hardcode; aksi sensitif butuh approval.
- **Privasi:** tidak menyimpan audio sementara lebih lama dari sesi.
- **Reliability:** guard anti double-trigger hotkey.
- **Usability:** UI sederhana, status jelas, feedback log real-time.
- **Performa:** ringan untuk desktop Windows (tanpa WebView2).

## 9. Metrik Sukses
- >95% trigger hotkey menghasilkan 1 sesi saja (tanpa double trigger).
- 0 eksekusi aksi sensitif tanpa approval.
- Waktu respons terasa cepat untuk command lokal.
- Error 503 Gemini berkurang dampaknya karena fallback berhasil.

## 10. Risiko & Mitigasi
- **Risiko:** false positive command sensitif.  
  **Mitigasi:** whitelist intent + konfirmasi plan.
- **Risiko:** API unavailable/rate limit.  
  **Mitigasi:** retry + fallback model.
- **Risiko:** halusinasi STT saat hening.  
  **Mitigasi:** RMS threshold + filter durasi + filter frasa halusinasi.