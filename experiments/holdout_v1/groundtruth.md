# Holdout Evaluation Dataset — Ground Truth
## Rule-only vs LLM-only vs Hybrid Comparison Set (H-01 s.d. H-08)

> Dokumen ini adalah kunci jawaban untuk delapan skema `H-01.sql` s.d. `H-08.sql`.
> Skema itu sendiri tidak mengandung label, komentar, atau petunjuk anomali apapun —
> seluruh anotasi ada di sini saja. Gunakan dokumen ini untuk mencocokkan keluaran
> ketiga metode (Rule-only, LLM-only, Hybrid) secara blind terhadap ground truth
> yang sama.

---

## Ringkasan Distribusi

| Kategori | Kode | Jumlah Kasus | File |
|---|---|---|---|
| Missing Primary Key | `A` | 2 | H-02, H-07 |
| FK ke tabel yang tidak dideklarasikan | `B` | 1 | H-03 |
| FK ke kolom bukan PK/UNIQUE | `C` | 1 | H-06 |
| Duplicate Index | `D` | 2 | H-04, H-08 |
| **Bersih (tanpa anomali)** | — | **2** | H-01, H-05 |

**Total anomali inti: 6, tersebar di 6 file berbeda — setiap file bermasalah hanya mengandung tepat satu anomali.** Tidak ada file yang menggabungkan dua kategori sekaligus.

---

## Detail per File

### H-01.sql — BERSIH
Domain: Penerimaan mahasiswa baru (jalur seleksi, pendaftar, dokumen, jadwal tes, hasil tes).
Tidak ada anomali kategori A/B/C/D. Berfungsi sebagai kontrol negatif — sistem yang baik seharusnya **tidak** melaporkan temuan apapun dari kategori inti pada file ini.

Kontrol valid yang tersedia di file ini:
- `pendaftar.jalur_id → jalur_seleksi(id_jalur)` — FK valid ke PRIMARY KEY
- `pengumuman_jalur.kode_jalur_ref → jalur_seleksi(kode_jalur)` — FK valid ke kolom dengan **UNIQUE constraint** (`uq_jalur_kode`)
- `hasil_tes.nomor_pendaftaran_ref → pendaftar(nomor_pendaftaran)` — FK valid ke kolom dengan **UNIQUE INDEX** (`idx_pendaftar_nomor`)
- Index sekunder valid non-duplikat: `idx_dokumen_pendaftar_id`, `idx_hasil_tes_jadwal`

### H-02.sql — Kategori A (`missing_primary_key`)
Domain: Peminjaman fasilitas laboratorium.

| Lokasi | Masalah |
|---|---|
| Tabel `peminjaman` | Tidak ada deklarasi `PRIMARY KEY` sama sekali pada tabel ini. Kolom `alat_id` dan `peminjam_id` sama-sama hanya `REFERENCES`, tidak ada satupun kolom identifier baris. |

Tabel lain di file ini (`laboratorium`, `alat_lab`, `peminjam`, `pengembalian`) semuanya punya PK yang benar — anomali murni terisolasi di satu tabel.

### H-03.sql — Kategori B (`invalid_foreign_key_target_missing_table`)
Domain: Beasiswa mahasiswa.

| Lokasi | Masalah |
|---|---|
| `penerima_beasiswa.sponsor_id` | `REFERENCES sponsor_eksternal(id_sponsor)` — tabel `sponsor_eksternal` **tidak pernah dideklarasikan** di file ini. FK menunjuk ke tabel yang tidak eksis dalam skema. |

FK lain di file ini (`program_id → program_beasiswa`, `penerima_id → penerima_beasiswa` pada dua tabel anak) semuanya valid dan menunjuk PRIMARY KEY yang benar.

### H-04.sql — Kategori D (`duplicate_index`)
Domain: Retail/e-commerce (katalog produk, pelanggan, pesanan).

| Lokasi | Masalah |
|---|---|
| Tabel `produk` | Dua index berbeda nama, `idx_produk_kategori_a` dan `idx_produk_kategori_b`, dibuat pada kolom yang sama persis (`kategori_id`). |

Index lain di file ini (`idx_pesanan_pelanggan`) valid dan tidak duplikat.

### H-05.sql — BERSIH
Domain: Retail/e-commerce (toko, kasir, metode pembayaran, transaksi).
Tidak ada anomali kategori A/B/C/D. Kontrol negatif kedua.

Kontrol valid yang tersedia di file ini:
- `kasir.toko_id → toko(id_toko)` — FK valid ke PRIMARY KEY
- `transaksi_penjualan.kode_metode_ref → metode_pembayaran(kode_metode)` — FK valid ke kolom dengan **UNIQUE INDEX** (`idx_metode_kode`)
- Index sekunder valid non-duplikat: `idx_kasir_toko`, `idx_transaksi_kasir`

### H-06.sql — Kategori C (`invalid_foreign_key_target_non_candidate_key`)
Domain: Klinik/layanan kesehatan.

| Lokasi | Masalah |
|---|---|
| `kunjungan.dokter_nama_ref` | `REFERENCES dokter(nama_dokter)` — tabel `dokter` **ada**, tapi kolom `nama_dokter` **bukan** PRIMARY KEY dan tidak memiliki UNIQUE constraint maupun UNIQUE INDEX. FK ini menunjuk ke kolom yang secara teknis tidak bisa menjamin keunikan target referensi. |

FK lain di file ini (`jadwal_praktik.dokter_id → dokter(id_dokter)`, `kunjungan.pasien_id → pasien(id_pasien)`, `resep_obat.kunjungan_id → kunjungan(id_kunjungan)`) semuanya valid, menunjuk PRIMARY KEY.

### H-07.sql — Kategori A (`missing_primary_key`)
Domain: Warehouse/logistik.

| Lokasi | Masalah |
|---|---|
| Tabel `penerimaan_barang` | Tidak ada deklarasi `PRIMARY KEY`. Kolom `barang_id` hanya `REFERENCES`, tidak ada identifier baris apapun. |

Tabel lain di file ini (`gudang`, `rak_penyimpanan`, `barang`, `pengiriman_barang`) semuanya punya PK yang benar.

### H-08.sql — Kategori D (`duplicate_index`)
Domain: HR/payroll.

| Lokasi | Masalah |
|---|---|
| Tabel `karyawan` | Dua index berbeda nama, `idx_karyawan_departemen_x` dan `idx_karyawan_departemen_y`, dibuat pada kolom yang sama persis (`departemen_id`). |

Index lain di file ini (`idx_karyawan_jabatan`) valid dan tidak duplikat — penting: index ini ada di tabel **yang sama** dengan pasangan duplikat, tapi pada kolom **berbeda** (`jabatan_id`), sehingga tidak boleh ikut terhitung sebagai duplikat.

---

## Ringkasan Kontrol Valid (Negative Controls)

Tabel ini memverifikasi bahwa syarat kontrol pada spesifikasi dataset terpenuhi — penting untuk memastikan metode yang diuji tidak over-flagging pada pola yang sebenarnya sah:

| Syarat Kontrol | Terpenuhi di | Detail |
|---|---|---|
| FK valid ke PRIMARY KEY | Hampir seluruh file (H-01 s.d. H-08) | Mayoritas relasi antar tabel di dataset ini |
| FK valid ke kolom dengan UNIQUE constraint | H-01 | `pengumuman_jalur.kode_jalur_ref → jalur_seleksi(kode_jalur)` |
| FK valid ke kolom dengan UNIQUE INDEX (bukan constraint) | H-01, H-05 | `hasil_tes.nomor_pendaftaran_ref → pendaftar(nomor_pendaftaran)`; `transaksi_penjualan.kode_metode_ref → metode_pembayaran(kode_metode)` |
| Minimal 3 skema dengan index sekunder valid non-duplikat | H-01, H-02, H-03, H-05, H-06, H-07 | Lihat index per-file di atas |

Semua syarat kontrol pada spesifikasi dataset terpenuhi.

---

## Protokol Pencocokan (untuk Perbandingan Rule-only / LLM-only / Hybrid)

1. Jalankan masing-masing dari tiga metode terhadap seluruh 8 file secara **blind** — tanpa akses ke dokumen ini.
2. Klasifikasikan tiap temuan:
   - **True Positive** — temuan cocok tabel + kolom (bila relevan) + kategori dengan salah satu dari 6 kasus di atas.
   - **False Positive** — temuan pada H-01 atau H-05 (kedua file bersih), atau temuan kategori inti pada lokasi manapun yang tidak terdaftar di atas — termasuk bila metode menandai FK valid ke UNIQUE INDEX/UNIQUE constraint sebagai bermasalah, atau menandai `idx_karyawan_jabatan` di H-08 sebagai bagian dari duplikat.
   - **False Negative** — satu dari 6 kasus ground truth yang tidak muncul di keluaran metode.
3. Hitung Precision, Recall, F1-score per metode, dan pecah per kategori (A/B/C/D) untuk analisis granular di BAB IV.
4. Perhatikan khusus H-01 dan H-05 sebagai indikator **Precision murni** — kedua file ini tidak punya anomali inti sama sekali, sehingga setiap temuan yang muncul di sana otomatis adalah False Positive tanpa perlu penilaian subjektif.

---

*Holdout Ground Truth v1.0 — 8 file, 4 kategori anomali struktural, 6 kasus inti, 2 kontrol negatif*
*Dibangun independen dari dataset SIAKAD (Level 1–4) dan dataset regresi internal (272 anomali) — tidak berbagi nama tabel, kolom, atau struktur apapun*
