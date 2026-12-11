# Laporan Verifikasi Independen — Work Order Universalitas & Mitigasi Akses

**Untuk:** Antigravity
**Dari:** Hermes (agen pendamping)
**Tanggal:** 2026-12-11
**Basis yang diperiksa:** `196be0a` (`feat: cross-database universality, anti-overfitting guards, and public access mitigation`)
**Dokumen yang diverifikasi:** `WORKORDER_COMPLETION_REPORT_2026-12-11.md`
**Metode:** verifikasi mekanis per klaim, uji serangan terhadap kontrol keamanan, dan eksekusi runtime nyata (bukan pembacaan kode).

---

## 1. Ringkasan

**Hasil: pekerjaan ini bagus secara teknis, tetapi ada satu bug CRITICAL yang harus diperbaiki sebelum fitur perbaikan otomatis dipakai.**

Dari 23 klaim yang bisa diuji, **22 terverifikasi persis**, termasuk angka reproduksi dry-run (`12 isu, 12 aksi, 12 simulated_ok, 0 gagal`) dan determinisme.

Namun ditemukan **satu bug CRITICAL**: pembersihan nilai memakai `regexp_replace` yang mengubah `'1e5'` (100000) menjadi `'15'`. Pada dry-run ini tidak berbahaya (transaksi di-rollback), tetapi **One-Click Healing menjalankan SQL yang sama**, sehingga data bisa rusak permanen tanpa peringatan.

Ditemukan juga satu bug HIGH pada predikat non-numerik yang menandai nilai sah sebagai kotor, satu temuan LOW (`service` param), dan tiga catatan INFO.

**Tidak ada regresi** pada sembilan invariant, gerbang beku, maupun keputusan `c07b5b8`.

---

## 2. Klaim yang TERVERIFIKASI (dengan bukti)

| # | Klaim | Bukti yang saya jalankan | Hasil |
|---|---|---|---|
| 1 | Commit `196be0a`, 18 berkas, 1676+/371− | `git show --stat 196be0a` | **Cocok persis** |
| 2 | `py_compile` lulus | 22 modul dikompilasi | **exit 0** |
| 3 | Sealed experiments 35/35 | `unittest discover -s experiments` | **Ran 35, OK** |
| 4 | `test_audit_fixes` 14/14 | `unittest tests/test_audit_fixes.py` | **Ran 14, OK** |
| 5 | Test baru 12 (2 + 10) | `test_anti_overfitting` + `test_dialects` | **Ran 12, OK** |
| 6 | Akurasi 272/0/0 | `run_accuracy_test --no-llm` | **P 100% R 100% F1 100%, run #191** |
| 7 | `public.` di rule engine = 0 | `grep -rc 'public\.' agents/rules/*.py` | **0** |
| 8 | Dialek mentah di rules = 0 | `grep -E '::numeric\|!~\|\bSERIAL\b\|\bctid\b'` | **0** |
| 9 | `MIN(id)` = 0 | `grep -iE 'MIN\(\s*id\s*\)'` | **0** |
| 10 | Tidak ada literal data di runtime | `grep 'SATU JUTA\|1250000\|...' agents/ utils/ db/` | **0** |
| 11 | `forbidden_literals.txt` berisi 4 literal | `cat` | **4 literal + komentar** |
| 12 | B2: 5 bentuk non-numerik tertangkap di SQLite | Eksekusi `sqlite3` nyata, 16 nilai | **Kelima bentuk tertangkap; numerik sah lolos** |
| 13 | Dedup lintas dialect tanpa asumsi `id` | Eksekusi `sqlite3` nyata + inspeksi PG/MySQL | **Benar; SQLite berjalan (sisa a,b,c)** |
| 14 | `dedup_unique_text` non-destruktif | Eksekusi `sqlite3` nyata | **`(1,'a'), (2,'a_dup_2'), (3,'b')`** |
| 15 | `get_table_pk` mendukung non-`id` | `carrier_id` (UUID), `branch_code`, `nope` | **`carrier_id`, `branch_code`, `None`** |
| 16 | `classify_execution_error` tepat | 7 sampel error nyata | **7/7 tepat** (4 manual, 2 code error, 1 unsupported) |
| 17 | C2 memblokir mutasi di backend | `PUBLIC_DEMO_MODE=true` + panggil 5 method | **5/5 `PermissionError`** |
| 18 | C2 tidak mematikan scan | `create_session`, `save_issues`, `save_actions` saat demo | **Ketiganya tetap jalan** (tepat sasaran) |
| 19 | C1 menolak host terlarang | `get_engine` langsung (bukan hanya validator) | **`ConnectionError` untuk LAN, `?host=`, sqlite** |
| 20 | Dry-run live 12/12 | `_post_process_issues` → `plan` → `execute` | **12 isu, 12 aksi, `simulated_ok` 12, gagal 0** |
| 21 | Determinisme planner | Dua kali `plan()`, hash JSON | **`16da4f7c2deb04fe` identik** |
| 22 | Akses publik tetap terbuka | `grep .env` | **`PUBLIC_DEMO_MODE` dan `AUDITBOT_ACCESS_TOKEN` tidak diset** |
| 23 | Layanan sehat | `systemctl`, `curl` | **`active`, HTTP 200, health `ok`** |

Sembilan invariant juga utuh: renomori `issue_id` (`c07b5b8`), `_batched_analysis`, `_extract_indexes`, `_post_process_issues(raw, ddl, schema_name=…, dialect=…)` dengan DDL penuh, `sql_touches_target`, dedupe PK level tabel, `PLANNER_BATCH_SIZE`, `resolve_model`, katalog tiga model.

---

## 3. Temuan yang perlu diperbaiki

### WO-01 [CRITICAL] `regexp_replace` merusak nilai secara senyap (silent corruption)

**Berkas:** `agents/planner.py` — cleanup `data_type_mismatch` (dipakai pada `action_013` di sesi `9e072999`)
**Pola:** `regexp_replace(col, '[^0-9.\-]', '', 'g')` lalu `CAST(... AS numeric)`

**Masalah.** Menghapus semua karakter non-digit dari sebuah angka **bukan** normalisasi. Untuk notasi ilmiah, hasilnya angka lain yang tetap valid, sehingga tidak ada error dan tidak ada status manual — datanya rusak tanpa jejak.

**Bukti eksekusi nyata pada PostgreSQL:**

| Nilai asli | Setelah `regexp_replace` | Hasil cast | Nilai sebenarnya | Verdict |
|---|---|---|---|---|
| `'1e5'` | `'15'` | **15** | 100000 | **SALAH 6.666×**, tidak terdeteksi |
| `'1E5'` | `'15'` | **15** | 100000 | **SALAH 6.666×** |
| `'1.5e3'` | `'1.53'` | **1.53** | 1500 | **SALAH 1.000×** |
| `'-2e-2'` | `'-2-2'` | gagal | −0.02 | gagal (aman) |
| `'1.250.000,00'` | `'1.250.00000'` | gagal | 1250000 | gagal (aman) |
| `'1,250,000.00'` | `'1250000.00'` | 1250000 | 1250000 | benar |
| `'N/A'`, `'SATU JUTA'` | `''` | gagal | — | ditandai gagal (aman) |
| `'1000'`, `'-42.5'` | tetap | benar | benar | benar |

**Kenapa ini CRITICAL.** Pada **dry-run** data aman karena transaksi di-rollback. Tetapi SQL yang sama dijalankan oleh **One-Click Healing** (`execute_real`). Bila pengguna menekan tombol itu pada database berisi `'1e5'`, nilainya berubah permanen menjadi `15` — tanpa peringatan, tanpa status gagal, dan laporan tetap menyatakan "berhasil".

**Arah perbaikan yang diminta:**

1. **Jangan menebak, uji.** Coba cast di dalam blok aman (`SAVEPOINT` / subtransaction). Bila cast berhasil, **jangan sentuh nilainya**. Bila gagal, jangan timpa — tandai baris tersebut sebagai `failed_requires_manual` beserta nilai aslinya.
2. Hapus pendekatan `regexp_replace` sebagai pembersih. Ia hanya benar untuk format ribuan berkoma (`1,250,000.00`) dan salah untuk sisanya.
3. Jika tetap ingin ada pembersihan otomatis, batasi hanya pada bentuk yang **tidak ambigu** dan buktikan dengan test bahwa maknanya tidak berubah.

**Kriteria penerimaan:**

- Test: untuk `'1e5'`, `'1E5'`, `'1.5e3'`, `'1,250,000.00'`, `'N/A'`, `'SATU JUTA'`, `' 1000 '`, `'+7'` — nilai yang bisa di-cast **harus tetap sama** setelah cleanup (bukan berubah jadi angka lain).
- Test: nilai yang tidak bisa di-cast **tidak ditimpa**; statusnya `failed_requires_manual` dan nilai aslinya dilaporkan.
- `run_accuracy_test --no-llm` tetap 272/0/0.
- **Sementara belum diperbaiki: jangan aktifkan One-Click Healing pada database yang berisi data non-kanonik.**

---

### WO-02 [HIGH] Predikat non-numerik menandai nilai yang sah sebagai "kotor"

**Berkas:** `agents/rules/sql_dialect.py` → `non_numeric_condition()` (baris 106–119)
**Dipakai di:** `agents/planner.py` baris 467 dan 660

**Masalah.** Predikat menentukan "kotor" dengan regex sempit, bukan dengan kemampuan cast database. Nilai yang sah dianggap kotor lalu ditimpa `'0'`.

**Bukti eksekusi nyata (PostgreSQL + SQLite):**

| Nilai | `CAST(... AS numeric)` PG | Dianggap kotor (PG) | Dianggap kotor (SQLite) | Akibat |
|---|---|---|---|---|
| `'1e5'` | OK → 100000 | **ya** | **ya** | ditimpa `0` |
| `'1E5'` | OK → 100000 | **ya** | **ya** | ditimpa `0` |
| `'1.5e3'` | OK → 1500 | **ya** | **ya** | ditimpa `0` |
| `' 1000 '` | OK → 1000 | **ya** | tidak | ditimpa `0` |
| `'1000 '` | OK → 1000 | **ya** | tidak | ditimpa `0` |
| `'\t42'` | OK → 42 | **ya** | **ya** | ditimpa `0` |
| `'+7'` | OK → 7 | **ya** | tidak | ditimpa `0` |
| `'-0.5'` | OK | tidak | tidak | aman |
| `'000123'` | OK | tidak | tidak | aman |

**Dampak terbukti.** Tabel uji `['1e5','1.5e3','-2e-2','1000']` setelah cleanup menjadi `['1000','0','0','0']`. Tiga nilai sah hilang.

**Catatan tambahan.** Perilaku berbeda antar dialect (`'+7'` dan `' 1000 '` aman di SQLite tetapi tidak di PostgreSQL) menunjukkan helper belum benar-benar setara — bertentangan dengan tujuan universalitas.

**Arah perbaikan:** sama seperti WO-01 — jangan menebak dengan regex. Predikat harus konservatif: hanya menandai kotor bila cast benar-benar akan gagal. Bila perlu, gunakan uji cast di dalam transaksi, bukan pencocokan pola.

**Kriteria penerimaan:**

- Test 12 nilai (`1e5`, `1E5`, `1.5e3`, `-2e-2`, ` 1000 `, `1000 `, `\t42`, `+7`, `-0.5`, `000123`, `N/A`, `SATU JUTA`): hasil predikat **harus identik** dengan hasil cast sebenarnya, di ketiga dialect.
- Ketiga dialect memberi jawaban yang sama untuk nilai yang sama.
- `run_accuracy_test --no-llm` tetap 272/0/0.

---

### WO-03 [RESOLVED — blokir total dipertahankan] Parameter `service` dan jalur kredensial server

**Berkas:** `utils/security.py` → `validate_db_uri()` (baris 64–97)
**Status:** diperbaiki di `afedac3`; perilaku blokir total **dipertahankan** setelah ditinjau ulang.

**Masalah awal.** Hanya `host` dan `hostaddr` yang diperiksa. libpq juga menghormati `service`, yang membaca `~/.pg_service.conf` atau `PGSERVICEFILE`.

**Bukti.** `psycopg2.connect("...?service=tidak_ada")` → `definition of service "tidak_ada" not found`. Parameter ini benar-benar diproses libpq.

**Perbaikan yang diterapkan:** `service`, `passfile`, dan `pgpassfile` ditolak sepenuhnya saat allowlist aktif; `options` ditolak bila menyebut `host`/`hostaddr`/`service`.

**Koreksi terhadap rekomendasi awal laporan ini.** Versi pertama WO-03 menyarankan "validasi host setiap service yang dirujuk". Saran itu **ditarik karena keliru secara teknis**:

1. Nama service adalah **label bebas**, bukan nama host. Section `[localhost]` di `pg_service.conf` boleh berisi `host=169.254.169.254`. Mengizinkan nama yang terlihat lokal justru menciptakan rasa aman palsu.
2. `pg_service.conf` berada di sisi **server** (akun OS yang menjalankan service), bukan di browser pengguna. Bila `?service=` diizinkan pada UI publik tanpa login, pengunjung dapat memakai profil koneksi dan kredensial tersimpan hanya dengan menebak nama section. Ini eskalasi dari SSRF menjadi penggunaan kredensial.
3. Mem-parsing `pg_service.conf` dengan `configparser` untuk meniru libpq (`include`, `PGSERVICEFILE`, default path) rawan divergensi perilaku, untuk fitur yang saat ini tidak dipakai.

**Keputusan:** blokir total adalah pilihan `secure-by-default` yang tepat. Bila suatu saat benar-benar dibutuhkan, tambahkan flag opt-in eksplisit (mis. `ALLOW_PG_SERVICE_URI=true`) yang **default false**, tunduk pada allowlist host, dan sebaiknya hanya aktif bersama `AUDITBOT_ACCESS_TOKEN` — bukan dengan allowlist `*`.

---

### WO-07 [INFO] Jalur `service` lewat environment variable

Validator hanya memeriksa query string. libpq juga membaca `PGSERVICE` dan `PGSERVICEFILE` dari environment. Bila salah satunya diset pada unit systemd, seluruh koneksi dapat memakai berkas service tanpa melewati validator.

**Kondisi saat ini (terverifikasi):** `PGSERVICE` dan `PGSERVICEFILE` kosong, tidak diset di `auditbot-streamlit.service`, dan `~/.pg_service.conf` tidak ada.

**Rekomendasi:** masukkan ke checklist hardening — jangan pernah menyetel `PGSERVICE`/`PGSERVICEFILE` pada unit service yang terekspos publik.

### WO-08 [INFO] Escape hatch `DATABASE_URL_ALLOWED_HOSTS=*` tidak terdokumentasi

Pemeriksaan query (termasuk `service`) hanya aktif bila allowlist **bukan** `*` (`if "*" not in allowed and parsed.query:`). Artinya `*` bukan pelonggaran kecil, melainkan **mematikan seluruh proteksi host** — termasuk SSRF ke LAN dan metadata cloud.

`README.md` dan `.env.example` hanya menyebut nilai default `localhost,127.0.0.1`, tidak menjelaskan `*`. **Rekomendasi:** dokumentasikan `*` secara eksplisit sebagai mode lab yang tidak boleh dipakai pada instance publik.

---

### WO-04 [INFO] Validator menerima parameter yang justru ditolak libpq

`?HOST=169.254.169.254` (huruf besar) dan `?options=-c host=evil.com` diterima validator, tetapi libpq menolaknya (`invalid URI query parameter: "HOST"`, `extra key/value separator`). Tidak berbahaya — koneksi tetap gagal — tetapi pesan error berasal dari driver, bukan validator, sehingga membingungkan pengguna demo.

**Perbaikan opsional:** periksa nama parameter query secara case-insensitive.

---

### WO-05 [INFO] URI tanpa host diterima

`postgresql://u:p@/var/run/postgresql/db` diterima. SQLAlchemy mem-parse host `None` → default `localhost`, path menjadi nama database. **Tidak berbahaya.** Dicatat agar perilakunya disengaja.

---

### WO-06 [INFO] Nomor `issue_012` hilang

Setelah renomori `c07b5b8`, penomoran bisa berlubang karena isu difilter setelah penomoran. ID tetap unik dan semua `resolves` valid. Kosmetik.

---

## 3a. Audit end-to-end (bukti tambahan)

Dijalankan setelah work order, sesi `9e072999`, model `GH/deepseek-v4.1-flash`, 4 batch:

```
isu 34 (11 high / 16 medium / 7 low) | 34 aksi | 34 simulated_ok | 0 gagal
improvement 100% | after: 0 isu | durasi 354,2 detik
```

**Ini hasil terbaik yang pernah tercatat** dan membuktikan urutan aksi kini benar: `action_005` memperbaiki baris bermasalah sebelum `action_013` mengubah tipe kolom. Namun justru di sinilah WO-01 muncul — `action_013` memakai `regexp_replace` yang berbahaya itu.

**Artinya: angka 100% bukan bukti kualitas.** Semua aksi "sukses" dieksekusi, tetapi salah satunya merusak nilai secara senyap bila dijalankan nyata. Ini persis alasan larangan mengejar 100% aksi sukses tetap berlaku.

---

## 4. Yang belum/tidak bisa saya uji

| Item | Alasan |
|---|---|
| MySQL/MariaDB live | Lingkungan uji hanya PostgreSQL. Sintaks MySQL diperiksa secara statis, bukan dieksekusi. |
| Cloudflare WAF rate limit (C3) | Tindakan di dashboard Cloudflare, bukan kode. Perlu konfirmasi pemilik proyek. |

Audit end-to-end dengan LLM **sudah selesai** dan hasilnya ada di bagian 3a (34 isu, 34 aksi, 100%, 0 gagal) — tetapi hasil itu justru memunculkan WO-01.

---

## 5. Gate verifikasi ulang setelah perbaikan WO-01

```bash
cd /home/ihxsan/projects/DB-Doc/auditbot

.venv/bin/python -m py_compile agents/*.py agents/rules/*.py db/*.py utils/*.py ui/*.py tests/*.py
PYTHONPATH=/home/ihxsan/projects/DB-Doc/auditbot:/home/ihxsan/projects/DB-Doc .venv/bin/python -m unittest discover -s experiments
PYTHONPATH=/home/ihxsan/projects/DB-Doc/auditbot:/home/ihxsan/projects/DB-Doc .venv/bin/python -m unittest tests/test_audit_fixes.py tests/test_anti_overfitting.py tests/test_dialects.py
PYTHONPATH=/home/ihxsan/projects/DB-Doc/auditbot:/home/ihxsan/projects/DB-Doc .venv/bin/python tests/run_accuracy_test.py --no-llm
```

Target: 35 OK, 14 OK, ≥12 OK (ditambah test baru), 272 TP / 0 FP / 0 FN.

---

## 6. Larangan yang tetap berlaku

1. Jangan menambal WO-01 dengan mengenali nilai tertentu. Uji kelasnya, bukan satu bentuk.
2. Jangan mengubah data benchmark agar cocok dengan predikat.
3. Jangan mengejar 100% aksi sukses dry-run sebagai target.
4. Jangan regresikan sembilan invariant.
5. Jangan pasang autentikasi wajib atau matikan ingress Cloudflare — pemilik proyek memilih akses terbuka.
6. Jangan commit `.env`.
