# Hit DMS-Cardsys langsung dengan curl

Panduan memanggil API DMS-Cardsys **tanpa** service `microsite_ocr`: cari dokumen berdasarkan nomor tiket, unduh file-nya, dan (opsional) upload. Berguna untuk mengecek apakah masalah ada di DMS atau di service ini.

Sumber: `Dokumentasi API DMS-Cardsys (UAT).pdf` dan perilaku `microsite_ocr/dms_client.py`. Yang belum diketahui (response error, nilai `mode` selain `any`, isi `download/history`) ditandai di bagian [Belum diketahui](#belum-diketahui).

> **Data pribadi.** Dokumen hasil unduh berisi foto KTP dan wajah nasabah. Simpan di folder sementara, jangan di-commit atau dibagikan di luar tim, dan hapus bila sudah tidak dipakai (UU PDP).

## Persiapan

```bash
export DMS=http://10.191.22.16:8688     # UAT; sama dengan DMS_BASE_URL di .env
```

- DMS UAT memakai **HTTP biasa tanpa autentikasi** (tanpa header API key atau token).
- Bila server punya `http_proxy` di environment dan request ke IP internal ditolak (halaman error Squid `ERR_ACCESS_DENIED`), tambahkan `--noproxy '*'` ke setiap curl, atau `export NO_PROXY=10.191.22.16`.
- Tambahkan `-m 30` supaya tidak menggantung (sama dengan `DMS_TIMEOUT` default 30 detik).

## 1. Cek DMS bisa dijangkau

DMS tidak punya endpoint health. Respons HTTP apa pun, termasuk 404 atau 405, berarti host hidup. `000` berarti tidak terjangkau.

```bash
curl -s -m 10 -o /dev/null -w '%{http_code}\n' "$DMS/api/v2/search"
```

## 2. Search dokumen berdasarkan nomor tiket

```bash
curl -s -m 30 -X POST "$DMS/api/v2/search" \
  -H "Content-Type: application/json" \
  -d '{"metadata":{"NomorDokumen":"081156CqJu"},"mode":"any"}'
```

Response sukses (`code` `"00"`):

```json
{
  "code": "00",
  "message": "Success.",
  "data": {
    "found": 2,
    "documents": [
      {
        "nodeId": "d70e1b19-a316-4e08-9b36-1d9c127e18ae",
        "createDate": "2026-10-21 11:08:02",
        "metadata": {"NomorDokumen": "081156CqJu", "filename": "SELFIE_3172XXXXXXXX0012"}
      },
      {
        "nodeId": "71698764-05ff-45f5-9301-537faec89d96",
        "createDate": "2026-10-21 11:07:53",
        "metadata": {"NomorDokumen": "081156CqJu", "filename": "KTP_3172XXXXXXXX0012"}
      }
    ]
  }
}
```

| Field | Keterangan |
|---|---|
| `code` | `"00"` = sukses. Selain itu dianggap gagal oleh service (`DmsError`). |
| `data.found` | Jumlah dokumen yang cocok. Tiket yang tidak ada: `documents` kosong (`[]`) dan service menganggapnya bukan error. |
| `data.documents[].nodeId` | UUID dokumen, dipakai sebagai `id` di download. |
| `data.documents[].metadata.filename` | Menentukan jenis: segmen `KTP`, `NPWP`, atau `SELFIE` di antara pemisah `_` (`KTP_<NIK>` atau `<prefix>_KTP_<NIK>`). |
| `data.documents[].createDate` | `yyyy-MM-dd HH:mm:ss`, waktu lokal DMS. |

Catatan:
- **Nomor tiket peka huruf besar/kecil**: `081156cqju` tidak ditemukan, `081156CqJu` ditemukan.
- Satu tiket bisa berisi beberapa dokumen (KTP + SELFIE), atau dua KTP dengan NIK sama (mis. `101245vNrq`).

Ringkas hasilnya dengan `python3` (server ini tidak punya `jq`):

```bash
curl -s -m 30 -X POST "$DMS/api/v2/search" -H "Content-Type: application/json" \
  -d '{"metadata":{"NomorDokumen":"081156CqJu"},"mode":"any"}' \
  | python3 -c 'import sys,json; b=json.load(sys.stdin); print("code", b["code"]); [print(d["nodeId"], d["metadata"]["filename"]) for d in b.get("data",{}).get("documents",[])]'
```

Bila `jq` terpasang: `... | jq -r '.code, (.data.documents[] | "\(.nodeId)  \(.metadata.filename)")'`.

## 3. Download dokumen

Satu panggilan per `nodeId`. Tanpa body.

```bash
curl -s -m 30 -o KTP.bin -D - "$DMS/api/v2/download?id=71698764-05ff-45f5-9301-537faec89d96"
```

- `-D -` mencetak header response; lihat `content-type` dan status.
- **Jangan percaya ekstensi/`content-type`**: file bisa PNG walau diberi `.jpg`. Cek isi file:

```bash
file KTP.bin        # JPEG / PNG / WebP yang didukung OCR API
```

- Status bukan 2xx (mis. 404 untuk `id` salah) dianggap gagal oleh service.

## 4. Search lalu download semua dokumen satu tiket

Memakai `python3` untuk membaca JSON. File disimpan di folder sementara dengan nama `<tiket>_<nodeId>.bin`:

```bash
TICKET=081156CqJu
OUT=$(mktemp -d)                       # hapus setelah selesai: rm -rf "$OUT"

curl -s -m 30 -X POST "$DMS/api/v2/search" -H "Content-Type: application/json" \
  -d "{\"metadata\":{\"NomorDokumen\":\"$TICKET\"},\"mode\":\"any\"}" \
  | python3 -c 'import sys,json; [print(d["nodeId"], d["metadata"]["filename"]) for d in json.load(sys.stdin).get("data",{}).get("documents",[])]' \
  | while read -r NODE NAME; do
      curl -s -m 30 -f -o "$OUT/${TICKET}_${NODE}.bin" "$DMS/api/v2/download?id=$NODE" \
        && echo "OK    $NAME -> $OUT/${TICKET}_${NODE}.bin" \
        || echo "GAGAL $NAME ($NODE)"
    done
```

Untuk hasil bernama rapi (`KTP_<tiket>.jpg`) dan deteksi format otomatis, pakai CLI repo ini: `python3 -m microsite_ocr.download <tiket>`.

## 5. Riwayat dokumen

```bash
curl -s -m 30 "$DMS/api/v2/download/history?id=71698764-05ff-45f5-9301-537faec89d96"
```

Isi response belum terdokumentasi. Jangan kirim body: di koleksi Insomnia request ini masih membawa body sisa dari search, dan server umumnya mengabaikannya.

## 6. Upload (hati-hati: menulis data ke DMS)

Endpoint upload **membuat data baru** di DMS. Di UAT pakai data dummy, dan jangan jalankan terhadap production tanpa izin tim DMS.

**Base64 (JSON).** `base64string` tanpa prefix `data:`:

```bash
B64=$(base64 -w0 contoh.png)
curl -s -m 60 -X POST "$DMS/api/v2/upload" \
  -H "Content-Type: application/json" \
  -d "{\"nama_file\":\"KTP_3202281311960003\",\"extension\":\"png\",
       \"base64string\":\"$B64\",
       \"metadata\":{\"NIK\":\"3202281311960003\",\"NomorDokumen\":\"TEST000001\",\"Channel\":\"SUPPL-SYRH\"}}"
```

`nama_file` tanpa ekstensi; ekstensi di field `extension`. Untuk file besar, pakai `-d @body.json` supaya tidak melewati batas panjang argumen shell.

**Multipart.** Jangan set `Content-Type` manual agar boundary dibuat otomatis. Metadata dikirim sebagai field form terpisah (`NIK`, `Channel`), bukan objek `metadata`:

```bash
curl -s -m 60 -X POST "$DMS/api/v2/upload/multipart" \
  -F "nama_file=KTP_1" \
  -F "NIK=3202281311960003" \
  -F "Channel=SUPPL-SYRH" \
  -F "file=@./ktp.jpg"
```

Kolom wajib/tidak wajib di endpoint upload disimpulkan dari contoh koleksi, belum dari spesifikasi backend.

## Tiket uji UAT

Sudah diuji pada 21 Oktober 2026 dan semuanya mengembalikan `code: "00"`:

| NomorDokumen | Isi |
|---|---|
| `081156CqJu` | 1 KTP, 1 SELFIE |
| `020803XGC9` | 1 KTP (file PNG; hasil OCR kualitas rendah) |
| `071247bL4i` | 1 KTP, 1 SELFIE |
| `020313wa3H` | 1 KTP, 1 SELFIE |
| `0102253on9` | 1 KTP |
| `101245vNrq` | 2 KTP (NIK sama) |
| `0203106ktH` | 1 KTP |

Belum ada tiket uji yang berisi NPWP.

## Troubleshooting

| Gejala | Kemungkinan penyebab |
|---|---|
| `000` atau `curl: (28) Operation timed out` | Host tidak terjangkau dari mesin ini (jaringan/firewall) atau `-m` terlalu pendek. |
| Halaman HTML Squid `ERR_ACCESS_DENIED` | Request lewat `http_proxy`. Pakai `--noproxy '*'` atau `NO_PROXY`. |
| Search jalan, download selalu `Read timed out` | MTU. NIC server ber-MTU 1400; di Docker pakai `DOCKER_MTU=1400` (lihat README). |
| `"data": {"documents": []}` | Tiket tidak ada, atau huruf besar/kecil nomor tiket berbeda. |
| `code` bukan `"00"` | Search gagal di sisi DMS; baca `message`. Struktur error lengkap belum terdokumentasi. |
| `file` mengenali `data` atau HTML, bukan gambar | Download gagal atau DMS mengembalikan halaman error; cek `-D -` untuk status dan `content-type`. |

## Belum diketahui

Dari dokumentasi DMS UAT, masih terbuka (perlu dikonfirmasi ke tim DMS): struktur response sukses/error tiap endpoint selain search, nilai `mode` selain `any`, isi `download/history`, batas ukuran dan ekstensi file upload, serta apakah production memakai TLS dan token (UAT: HTTP tanpa autentikasi).
