# Security & Privacy — CODA

Dokumen ini menjelaskan praktik keamanan dan privasi untuk proyek CODA.

## 1. Prinsip Keamanan

- **Least privilege:** aksi dibatasi ke area user yang aman.
- **No silent risky actions:** aksi sensitif wajib plan + approval.
- **Secrets off-source:** API key tidak disimpan di kode.
- **Transparency:** log menampilkan status aksi dan error penting.

## 2. Data Sensitif

### Yang dianggap sensitif
- API keys (`GROQ_API_KEY`, `GEMINI_API_KEY`)
- Webhook URL privat (`N8N_WEBHOOK_URL`)
- Isi file pribadi user
- Data hasil transkripsi suara

### Perlindungan
- Simpan secret di `.env` (local only)
- `.gitignore` memblokir `.env`, `.env.*`, key/cert, log, audio temp
- Jangan tampilkan API key penuh di log (hanya masked preview)

## 3. Kontrol Akses & Batasan Aksi

### Aksi non-sensitif (boleh langsung)
- Buka aplikasi umum (VS Code, Notepad, Calculator, dll.)
- Cari file/folder (read-only)
- Info file/folder (read-only)
- Tanya pengetahuan umum (jawaban AI)

### Aksi sensitif (wajib approval)
- Merapikan folder (memindahkan file)
- Mengirim data ke webhook n8n (side-effect eksternal)

### Mekanisme approval
- Sistem membuat **rencana aksi** dulu
- User harus konfirmasi via tombol **SETUJUI/BATAL** atau suara "lanjutkan/batal"
- Tanpa approval, aksi tidak dieksekusi

## 4. Batasan File System
- Pencarian/operasi file dibatasi ke direktori user yang aman (default):
  - Desktop, Documents, Downloads, Pictures, Videos, Music
- Path dicek agar tetap dalam area aman (mencegah keluar root yang diizinkan)
- Mode rapikan file default adalah **dry-run** (preview)

## 5. Penanganan Audio & Data Sementara
- Audio direkam sementara sebagai `temp_audio.wav` untuk transkripsi
- File audio sementara dihapus setelah sesi selesai (best effort)
- Tidak ada penyimpanan history suara permanen di aplikasi saat ini

## 6. Keamanan API
- Gunakan environment variable (`load_dotenv(override=True)`)
- Retry/fallback hanya untuk error transient (503/429/timeout/dll)
- Error non-transient (mis. 401/400) tidak di-retry berulang tanpa alasan

## 7. Praktik Aman Sebelum Push ke GitHub
1. Pastikan `.env` tidak ter-track:
   ```bash
   git status
   git ls-files | findstr ".env"
   ```
2. Pastikan `.env.example` tidak berisi key asli.
3. Jangan commit log/audio temp.
4. Jika key pernah bocor/ter-push, **rotate/revoke** key segera.

## 8. Rekomendasi Peningkatan Keamanan
- Tambah audit log lokal untuk aksi sensitif yang disetujui.
- Tambah allowlist folder custom via config (bukan hardcode saja).
- Tambah konfirmasi kedua untuk aksi batch besar (mis. >100 file).
- Tambah mode "read-only" global.
- Tambah unit test untuk guard sensitif & path validation.