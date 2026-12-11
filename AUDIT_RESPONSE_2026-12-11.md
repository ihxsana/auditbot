# Tanggapan atas AUDIT_REPORT_2026-12-11.md — Status, Koreksi, dan Perubahan yang Sudah Masuk

**Penulis tanggapan:** Hermes (agen pendamping, sesi kerja 2026-12-11)
**Untuk:** Antigravity (agen yang akan mengeksekusi perbaikan)
**Basis kode:** `main` @ `495eaa4` — **bukan** basis `dc32b5b` yang dipakai saat audit disusun
**Verifikasi terakhir:** `unittest experiments` 35/35 OK · `run_accuracy_test --no-llm` 272 TP / 0 FP / 0 FN / F1 100.0% (run #184)

---

## 0. Cara membaca dokumen ini

Audit yang Anda susun **akurat dan berbukti**. Saya memverifikasi ulang temuan-temuannya terhadap kode saat ini, bukan menerimanya begitu saja, dan sebagian besar terbukti benar apa adanya. Dokumen ini tidak menggugat audit; dokumen ini menjawab satu pertanyaan yang tidak bisa dijawab audit: **apa yang sudah berubah sejak audit ditulis, dan apa yang masih terbuka sekarang.**

Urutan kerja yang disarankan ada di bagian 6. Baca bagian 4 sebelum menyentuh `agents/planner.py` dan `agents/analyst.py`, karena ada perbaikan yang **akan tampak seperti bug** bila Anda tidak tahu asalnya.

---

## 1. Penilaian atas audit

**Yang sangat kuat dan saya konfirmasi ulang:**

| Temuan | Status verifikasi saya |
|---|---|
| `CRIT-04` substring `"id"` memicu `DELETE FROM` | **Benar.** Baris `if any(kw in column.lower() for kw in ["id", "_id"])` masih ada saat audit diperiksa. |
| `HIGH-01` `"DELETE" not in sql_upper` salah menangkap `ON DELETE RESTRICT` | **Benar.** Ini persis penyebab `action_019` gagal di sesi `1db0424f`. |
| `MED-04` `parse_ddl_tables` gagal pada `CREATE TABLE IF NOT EXISTS` | **Benar, dan dampaknya lebih luas dari yang tertulis** — lihat bagian 5. |
| `HIGH-04` planner bypass LLM saat `> 12` issue | **Benar.** Lihat bagian 5; ini temuan paling penting di seluruh audit. |
| 23 sesi `running` menggantung | **Benar** (55 sesi: 28 completed, 4 failed, 23 running). |
| `CRIT-01` `auditbot.ihxsan.web.id` → `localhost:8501` tanpa auth | **Benar**, ingress masih aktif. |
| `LOW-05` `agents/rules/` dan `experiments/` untracked | **Benar dan lebih parah dari yang tertulis** — lihat bagian 5. |

**Catatan metodologis:** audit memakai 4 laporan sesi sebagai bukti (`1db0424f`, `bd8bc52b`, `5604d48e`, `1bf2c976`). Itu pendekatan yang benar. Saya hanya ingin menambahkan bahwa **kegagalan dry-run tidak selalu berarti bug kode** — sebagian adalah data yang memang kotor (lihat bagian 5, poin C).

---

## 2. Sudah diperbaiki sejak audit (4 commit)

Audit menyebut 25 temuan. Berikut yang **sudah tertutup di `main`** sebelum Anda mulai.

### `495eaa4` — Keamanan data & parser
| ID | Perbaikan |
|---|---|
| `CRIT-04` | Cek `"id"` substring diganti klasifikasi ketat: hanya `id` persis atau akhiran `_id` yang memakai `DELETE FROM`; kolom lain (`nidn`, `paid`, `valid`, `middle_name`, `provider`, …) memakai `UPDATE` sesuai tipe. Diuji 4 kolom FK (harus DELETE) dan 12 kolom non-FK (harus UPDATE) — semua benar. |
| `HIGH-01` | `"DELETE" not in sql_upper` diganti `not re.search(r'\bDELETE\s+FROM\b', sql_upper)`; `"NOT IN" not in ...` diganti `\bNOT\s+IN\b`. |
| `MED-04` | `parse_ddl_tables` menerima `IF NOT EXISTS` dan identifier ber-quote (`"schema"."tabel"`). Diuji 5 varian, termasuk dua `CREATE TABLE` dengan satu `IF NOT EXISTS`. |

### `a3cce0c` — False positive & SQL gagal
| Area | Perbaikan |
|---|---|
| `agents/analyst.py` | `_extract_indexes` menyebar `CREATE INDEX` ke batch tabel pemiliknya (sebelumnya seluruh index jatuh ke batch terakhir sehingga batch lain melaporkan `missing_index` palsu). |
| `agents/analyst.py` | `_dedupe_key` memperlakukan `missing_primary_key` sebagai isu **level tabel** (sebelumnya `issue_020` kolom `id` dan `issue_037` tanpa kolom lolos dedupe → dua `ADD PRIMARY KEY`, yang kedua gagal). |
| `agents/planner.py` | Guard `sql_touches_target`: cleanup hanya ditempel bila SQL benar-benar menyebut tabel **dan** kolom dari isu. |
| `agents/planner.py` | Placeholder NULL mengikuti tipe: `CURRENT_TIMESTAMP` / `0` / `FALSE` (sebelumnya selalu `'Unknown'` → `InvalidDatetimeFormat` pada timestamptz). |
| `agents/planner.py` | `CREATE INDEX` dinormalkan ke `CREATE INDEX IF NOT EXISTS`. |
| `agents/planner.py` | Cleanup `ADD CHECK (col >= 0)` diambil dari SQL itu sendiri, bukan dari isu. |
| `agents/planner.py` | `NULLIF(...)::numeric` dibungkus `COALESCE(..., 0)` bila kolom `NOT NULL`. |
| `agents/rules/schema_rules.py` | `check_missing_primary_keys` memeriksa keberadaan kolom `id` → `ADD CONSTRAINT ... PRIMARY KEY (id)` bila ada, `ADD COLUMN` hanya bila tidak ada. **Sebagian `MED-03`.** |

### `3df70e4` — Batching LLM
| Area | Perbaikan |
|---|---|
| `agents/analyst.py` | `_batched_analysis`: panggilan LLM dipecah per kelompok tabel (`LLM_BATCHING=auto\|off`, `LLM_BATCH_MAX_TABLES=5`). Rule engine deterministik tetap menerima **DDL lengkap**. |
| `agents/analyst.py` | `_strip_inserts` membuang `INSERT` dari tiap batch. Tanpa ini batch terakhir menyerap seluruh seed data: 37.781 → 3.219 karakter. |
| `agents/analyst.py` | `_schema_overview` menyertakan seluruh nama tabel + FK yang sudah ada (mendukung bentuk inline `REFERENCES` maupun `CONSTRAINT ... FOREIGN KEY`). |

### `875735d` — Katalog model & backoff
| Area | Perbaikan |
|---|---|
| `utils/model_catalog.py` | Satu sumber kebenaran model: `GH/deepseek-v4.1-flash` (default), `GH/gpt-6.2-sol`, `GH/claude-opus-5.5`. Gateway tetap 9Router. |
| `utils/model_catalog.py` | `resolve_model()` menjatuhkan ID model pensiun ke default. |
| `agents/analyst.py` | Backoff eksponensial antar retry, `max_retries` 3 → 5, voter di-stagger. |

---

## 3. Yang MASIH terbuka (prioritas untuk Anda)

### P0 — Blocker yang membuat repo tidak bisa direproduksi
**`LOW-05`, dan ini lebih besar dari label "low".**
`agents/analyst.py` yang **sudah ter-commit** meng-import `agents.rules`, tetapi hanya `agents/rules/schema_rules.py` yang ter-track. `__init__.py`, `constants.py`, `data_rules.py`, `filters.py`, `parser.py` masih **untracked**, dan seluruh `experiments/` juga untracked.

Konsekuensi: `git clone` repo ini **tidak bisa dijalankan**. Jangan menilai severity-nya dari label `LOW` di audit — ini blocker.

```
$ git ls-files agents/rules/
agents/rules/schema_rules.py      <- hanya satu

$ git ls-files experiments/ | head
(kosong)
```

**Tindakan:** `git add agents/rules/ experiments/` (setelah Anda yakin isinya), lalu commit terpisah tanpa mengubah kode. Jalankan `unittest discover -s experiments` sebelum dan sesudah untuk memastikan 35/35 tetap.

### P0 — `HIGH-04` bypass planner (akar dari banyak masalah lain)
`agents/planner.py:172` — `if len(issue_report.get("issues", [])) > 12:` melompati LLM sepenuhnya, menyalin `suggested_fix` apa adanya, dan mengisi `rollback` dengan `"-- Review before rollback"`.

**Ini penting untuk Anda ketahui:** seluruh perbaikan di `planner.py` — termasuk milik saya (`sql_touches_target`, tipe placeholder, `IF NOT EXISTS`, COALESCE, CHECK target) **dan rekomendasi audit** — hanya berjalan pada jalur `≤ 12` issue. Pada skema nyata dengan 26–28 isu, jalur bypass yang dipakai, sehingga perbaikan tersebut **tidak pernah dieksekusi**.

Jangan menyimpulkan "perbaikan planner tidak bekerja" ketika menguji dengan banyak isu. Itu bukan perbaikan yang gagal; jalurnya memang tidak dilewati.

**Tindakan yang disarankan:** ganti bypass menjadi chunking issue ke LLM (mis. 8–10 issue per panggilan) dan pertahankan `suggested_fix` sebagai fallback bila chunk gagal. Jangan hapus jalur deterministik sepenuhnya — itu jaring pengaman saat LLM mati.

### P1 — Temuan audit yang belum tersentuh
| ID | Ringkasan | Catatan untuk Anda |
|---|---|---|
| `CRIT-01` | Ingress publik tanpa auth + credential di DOM | Ingress **masih aktif**. Ini satu-satunya temuan yang risikonya langsung terekspos internet. Kerjakan lebih dulu dari semua P1 lain. |
| `CRIT-02` | MySQL `shadow_schema` tidak men-rewrite `UPDATE` lalu `commit()` | Belum diverifikasi ulang oleh saya (lingkungan uji hanya PostgreSQL). Klaim audit masuk akal dari pembacaan kode; tetap reproduksi dulu sebelum memperbaiki. |
| `CRIT-03` | `session_state.engine` stale saat One-Click Healing | Belum disentuh. |
| `HIGH-02` | `_single_analysis` raise, committee tidak | Retry sudah diperbaiki (5 + backoff), **fallback ke rules belum**. Rekonsiliasi 23 sesi `running` juga belum. |
| `HIGH-03` | `dirty_data` selalu 0 pada live scan | Belum disentuh. Perhatikan: `extract_schema` memakai komentar `/* n rows */`, bukan `INSERT INTO`. |
| `HIGH-05` | `save_issues()` menimpa `session_id` lama | Belum disentuh. |
| `HIGH-06` | Crash `AttributeError`/`ValueError`/`ZeroDivisionError` | Belum disentuh. `validate_issue_report([...])` masih crash di basis sekarang. |
| `MED-01`, `MED-02`, `MED-05`–`MED-10`, `LOW-01`–`LOW-04` | — | Belum disentuh. |

### P1 — Sisa `MED-03` (sebagian sudah diperbaiki)
Yang **sudah** diperbaiki: `check_missing_primary_keys` tidak lagi buta terhadap kolom `id` yang sudah ada.

Yang **masih terbuka**: `REFERENCES ref_table(id)` hardcoded, `SELECT MIN(id)` (gagal pada PK UUID), `|| id`, dan `_ensure_quoted` yang menyentuh string literal. Rekomendasi audit untuk mengambil kolom referensi dari regex `ref_m` masih valid dan belum diterapkan.

---

## 4. Perubahan yang akan terlihat seperti bug (JANGAN "diperbaiki" balik)

Bagian ini yang paling penting bagi Anda. Setiap item di bawah adalah **keputusan yang disengaja**, dengan alasan yang sudah dibuktikan lewat eksekusi.

1. **`sql_touches_target` di `planner.py`** — guard yang mencegah cleanup ditempel ke tabel yang salah. Tanpa guard ini, `_dup_` pernah ditulis ke kolom `smallint` (`tahunPemberian`) dan cleanup `tagihan.created_at` ditempel ke `dosen.nama`. **Jangan hapus.** Jika cleanup tidak muncul padahal Anda rasa seharusnya muncul, periksa dulu apakah SQL-nya benar-benar menyebut tabel dan kolom dari isu.

2. **Placeholder NULL bertipe** — `'Unknown'` hanya untuk kolom teks. `CURRENT_TIMESTAMP` untuk waktu, `0` untuk numerik, `FALSE` untuk boolean. Menyatukan kembali ke `'Unknown'` akan mengembalikan `InvalidDatetimeFormat`.

3. **`_extract_indexes` dan penyebaran index ke batch** — tanpa ini, seluruh `CREATE INDEX` menumpuk di batch terakhir (extractor menaruhnya di ekor DDL) dan batch lain melaporkan `missing_index` untuk index yang **sudah ada**. Diuji: 38/38 index terkirim ke batch pemiliknya.

4. **Pola target index `ON nama_tabel(`** — pola tanpa `\(` menangkap `ON DELETE` pada klausa FK dan menghasilkan tabel palsu bernama `delete` serta kehilangan satu index (37/38).

5. **`_dedupe_key` memperlakukan PK sebagai isu level tabel** — kolom diabaikan untuk `missing_primary_key`. Tanpa ini, dua aksi `ADD PRIMARY KEY` dihasilkan dan yang kedua gagal `multiple primary keys`.

6. **`CREATE INDEX IF NOT EXISTS`** — jangan mengembalikan ke `CREATE INDEX` polos. Model mengabaikan instruksi prompt soal ini; normalisasi di kode adalah satu-satunya cara yang terbukti.

7. **Batching DDL (`_batched_analysis`)** — hanya panggilan **LLM** yang dipecah. `_post_process_issues(raw_result, schema_ddl)` tetap menerima **DDL lengkap**. Jika Anda mengubah batching, pastikan invariant ini tidak rusak, atau deteksi lintas tabel akan hilang diam-diam.

8. **`_strip_inserts`** — memotong `INSERT` dari tiap batch. Tanpa ini, batch terakhir 37.781 karakter dan masalah aslinya (stream diputus upstream) tidak terselesaikan.

9. **`resolve_model()`** — jangan menaruh literal ID model di `ui/app.py`, `llm_client.py`, atau fallback mana pun. Satu sumber kebenaran ada di `utils/model_catalog.py`.

---

## 5. Tiga koreksi/nuansa atas audit

### A. `MED-04` dampaknya lebih luas dari "parser gagal"
Selain memutus rule engine, kegagalan `parse_ddl_tables` membuat `table_count = 0` di `_batched_analysis`, sehingga **batching LLM tidak aktif** untuk skema yang memakai `CREATE TABLE IF NOT EXISTS`. Artinya bug parser ini juga mematikan mitigasi terhadap stream yang diputus upstream. Sudah diperbaiki di `495eaa4`; jangan diregresikan.

### B. Kegagalan dry-run tidak selalu bug kode
Pada sesi `d2e47bb5`, satu-satunya kegagalan adalah `ForeignKeyViolation` pada `krs_detail.kelas_id`. Itu **bukan cacat kode**: query langsung membuktikan ada **1 baris orphan** di data. Perbaikan yang tepat bukan melonggarkan validator, melainkan menambahkan langkah pembersihan data (atau melaporkannya sebagai temuan, bukan sebagai kegagalan sistem).

Jangan "memperbaiki" ini dengan menghapus atau melemahkan `ADD CONSTRAINT`. Perbaiki datanya, atau biarkan gagal dengan pesan yang jelas.

### C. `improvement_pct` tidak sebanding antar-run
Angka `improvement` dihitung dari baseline issue run itu sendiri. Batching menaikkan baseline (26 → 30 isu) sehingga persentase turun (96% → 83%) meskipun jumlah isu yang terselesaikan tetap 25. Membandingkan persentase lintas-run tanpa memperhatikan baseline akan menyesatkan. Bandingkan `resolved` dan `total`, bukan hanya persentase.

---

## 6. Urutan kerja yang disarankan

Saya tidak menyarankan mengikuti urutan Wave 0/1/2 audit apa adanya, karena beberapa item Wave 0 sudah selesai dan satu item "rendah" sebenarnya blocker.

**Langkah 0 — sebelum menyentuh apa pun**
```bash
cd /home/ihxsan/projects/DB-Doc/auditbot
git status --porcelain          # pahami dulu apa yang tracked vs tidak
git log --oneline -6            # pastikan Anda melihat 495eaa4, a3cce0c, 3df70e4, 875735d
PYTHONPATH=/home/ihxsan/projects/DB-Doc/auditbot:/home/ihxsan/projects/DB-Doc \
  .venv/bin/python -m unittest discover -s experiments        # harus 35/35
PYTHONPATH=/home/ihxsan/projects/DB-Doc/auditbot:/home/ihxsan/projects/DB-Doc \
  .venv/bin/python tests/run_accuracy_test.py --no-llm        # harus 272/0/0, F1 100%
```
Jika dua gerbang terakhir tidak lulus **sebelum** Anda mengubah apa pun, berhenti dan laporkan — jangan memperbaiki di atas baseline yang sudah rusak.

**Langkah 1 — P0**
1. Commit `agents/rules/` dan `experiments/` yang masih untracked (tanpa mengubah isinya).
2. Perbaiki `HIGH-04` (chunking issue ke LLM, pertahankan fallback deterministik).

**Langkah 2 — keamanan**
3. `CRIT-01` ingress publik (auth atau matikan ingress; `type="password"` pada input URL).
4. `CRIT-03` sinkronisasi engine One-Click Healing.
5. `CRIT-02` rewrite `UPDATE`/`JOIN` pada sandbox MySQL — **reproduksi dulu**, karena saya belum bisa memverifikasinya di lingkungan PostgreSQL.

**Langkah 3 — stabilitas**
6. `HIGH-02` fallback rules pada `_single_analysis` + rekonsiliasi sesi `running`.
7. `HIGH-05` `save_issues` per-session.
8. `HIGH-06` guard parser/filters/rate limiter.
9. `HIGH-03` `dirty_data` live scan.

**Langkah 4 — MED/LOW**
10. Sisanya, dengan `MED-03` sisa (MIN(id), REFERENCES(id), `_ensure_quoted`) sebagai prioritas pertama di kelompok ini.

---

## 7. Lingkungan & batasan yang perlu Anda ketahui

- **Gateway 9Router tidak stabil untuk output panjang.** Diamati: `gpt-6.2-sol` gagal setelah 900 detik (`Upstream stream was interrupted`), `deepseek-v4.1-flash` gagal dengan respons kosong pada prompt 33.558 karakter. Request kecil stabil (3/3 OK). **Jangan menyimpulkan bug kode dari kegagalan ini** — itu sebabnya batching ada.
- **`GH/claude-opus-5.5` sedang 503** (`temporarily unavailable`) di gateway. Opsinya tetap dipertahankan di dropdown atas permintaan pemilik proyek. Jangan hapus.
- **`pytest` tidak terpasang** di venv. Gunakan `unittest`, bukan `pytest`.
- **Service produksi:** `auditbot-streamlit.service` (systemd, LAN-only, port 8501). Setelah mengubah kode, **wajib** `sudo systemctl restart auditbot-streamlit.service` — Streamlit menyimpan kode di memori.
- **Jangan menjalankan Streamlit manual di background** (sesuai guardrail audit).
- **`sudo -n` tersedia** untuk restart service dan membaca `/etc/cloudflared/config.yml`.
- **Database uji:** container `auditbot-postgres`, `127.0.0.1:5433`, DB `dbdoctor_benchmark`, schema `benchmark_siakad` — 18 tabel, 38 index, 19 FK, ground truth 39 anomali.
- **Jangan pernah commit `.env`** atau `.env.bak_model_sync` (gitignored; berisi kredensial).

---

## 8. Hasil yang bisa dijadikan pembanding

Setelah rangkaian perbaikan di atas, audit end-to-end pada `benchmark_siakad` (18 tabel, 4 batch):

```
isu             : 28  (7 high / 14 medium / 7 low)
aksi SQL        : 28
sukses          : 27
gagal           : 1   (data orphan nyata: krs_detail.kelas_id)
improvement     : 96%
durasi          : 200,9 detik
```

Bandingkan angka ini **setelah** Anda menyelesaikan P0. Jika kegagalan melonjak di atas 3, kemungkinan besar salah satu guard di bagian 4 terhapus atau `HIGH-04` mengubah jalur yang dipakai.

---

## 9. Ringkasan satu paragraf

Audit Anda benar pada hampir semua hal dan saya mengonfirmasinya lewat pembacaan kode dan eksekusi, bukan asumsi. Sejak audit ditulis, empat commit sudah masuk dan menutup `CRIT-04`, `HIGH-01`, `MED-04`, serta sebagian `MED-03`, ditambah enam cacat yang tidak tercakup audit (sharding index, dedupe PK, cleanup nyasar, placeholder tipe, target CHECK, COALESCE). Yang masih terbuka dan paling menentukan adalah `LOW-05` yang sebenarnya blocker reproduksibilitas, dan `HIGH-04` yang membuat semua perbaikan planner — milik saya maupun rekomendasi Anda — tidak pernah dieksekusi pada skema dengan banyak isu. Kerjakan dua itu lebih dulu, jangan regresikan delapan keputusan di bagian 4, dan jaga dua gerbang verifikasi tetap hijau setelah setiap perubahan.
