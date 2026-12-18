# Rencana Perbaikan SonarQube: microsite_ocr (Scan v1)

Total: **5 issue kode** dan **7 security hotspot**. Repo kecil. Semuanya bisa selesai dalam satu sesi.

## Aturan kerja untuk Claude Code

- **Jangan ubah perilaku.** Jangan ubah isi contoh OpenAPI/Postman yang dihasilkan, nama field, atau nilai default konfigurasi yang dipakai produksi.
- Jalankan `pytest` (atau jalankan CLI/service sekali) setelah perubahan, lalu satu commit.

## Fase 1: Issue kode (5)

| Rule | Lokasi | Tindakan |
|---|---|---|
| S1192 | `microsite_ocr/openapi_examples.py:171` | Ekstrak "Parameter tidak valid" (3×) ke konstanta modul, mis. `MSG_INVALID_PARAM`. |
| S1192 | `microsite_ocr/postman.py:31` | Ekstrak "application/json" (3×) ke konstanta, mis. `JSON_CONTENT_TYPE`. |
| S5806 | `microsite_ocr/download.py:67` | Variabel menimpa builtin (`id`, `type`, `file`, `input`, dll.). Ganti nama dan semua pemakaiannya di fungsi itu. |
| S5806 | `microsite_ocr/pipeline.py:143` | Sama seperti di atas. |
| S6353 | `microsite_ocr/config.py:28` | Ganti `[A-Za-z0-9_]` dengan `\w`. Catatan: di Python 3, `\w` pada `str` juga cocok dengan huruf Unicode. Kalau cuma ASCII yang boleh, tambahkan `re.ASCII` atau biarkan dan tandai `# NOSONAR`. |

## Fase 2: Security hotspot (7)

Semua berada di `config.py` dan logger.

| Rule | Lokasi | Tindakan |
|---|---|---|
| S1313 + S5332 | `config.py:56` (IP `10.191.22.16`), `config.py:57` (IP `10.168.105.11`) | Dua endpoint internal hardcoded dengan `http://`. Pindahkan ke env var (mis. `OCR_BACKEND_URL`) dengan nilai default dari `.env`. Nilai produksi sekarang tetap dipakai sebagai default sementara, jangan dihapus dulu supaya service tidak putus. |
| S5332 | `config.py:16` | URL `http://`. Ambil dari config/env. Kalau layanan internal memang http, dokumentasikan alasannya dan beri `# NOSONAR`. |
| S4792 | `microsite_ocr/cli.py:12`, `microsite_ocr/service.py:208` | Konfigurasi logger. Review: pastikan log tidak mencetak data sensitif (isi dokumen/gambar OCR, token, nomor identitas). Kalau aman, terima atau `# NOSONAR`. |

Catatan: ini IP ketiga dan keempat yang berbeda dari repo lain (`10.158.32.26`, `10.155.32.15`). Pola konfigurasi yang sama (daftar endpoint internal di file config) muncul di setiap repo. Kalau memungkinkan, satukan ke satu pola `settings` berbasis env di semua repo.

## Perlu keputusan manusia

- S5332 dan S1313: endpoint internal tetap `http://` atau dipindah ke env saja.
- S4792: logger dianggap aman atau perlu perubahan.
- S6353: apakah `\w` yang ikut mencocokkan Unicode bisa diterima di `config.py:28`.

## Urutan eksekusi

1. Fase 1 (5 item, risiko hampir nol)
2. Fase 2 (7 item)
3. Scan ulang dan bandingkan dengan Scan v1
