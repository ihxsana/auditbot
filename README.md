# DB-Doctor: Autonomous Self-Healing Database Agent

> **Sistem Deteksi Anomali dan Pemulihan Mandiri Skema Basis Data Relasional Berbasis AI Multi-Agen**  
> *Hak Cipta (C) 2026 Universitas Negeri Surabaya (LPPM UNESA) & Tim Pengembang Capstone S1 Sistem Informasi*

---

## 🌟 Apa Itu DB-Doctor?

**DB-Doctor (DB-Doc)** adalah platform kecerdasan buatan multi-agen otonom yang dirancang untuk mengaudit, mendeteksi cacat struktural, dan melakukan pemulihan mandiri (*self-healing*) pada skema basis data relasional (RDBMS) seperti PostgreSQL.

DB-Doctor mengatasi akumulasi utang teknis (*schema technical debt*)—seperti ketiadaan foreign key, indeks yang hilang, tipe data tidak optimal, inkonsistensi penamaan, hingga data kotor (*dirty data*)—menggunakan pendekatan **analisis hibrida dual-layer** yang memadukan aturan simbolik deterministik dengan penalaran semantik model bahasa besar (*Large Language Models*).

Sistem ini menjamin **Zero Data Loss** dan stabilitas produksi 100% dengan mensimulasikan seluruh aksi perbaikan di dalam transaksi terisolasi menggunakan mekanisme `SAVEPOINT` rollback sebelum perubahan diizinkan untuk diterapkan.

---

## 🏗️ Arsitektur Sistem (6 Lapisan Operasional)

DB-Doctor dibangun di atas arsitektur terdesentralisasi 6 lapisan modular:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. LAPISAN PRESENTASI (Presentation Layer - Streamlit UI)    │
│    Dashboard Interaktif, Live Schema Explorer, Custom Rules │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ 2. LAPISAN ORKESTRASI (Orchestration Layer)                  │
│    Orchestrator Agent & Evidence Ledger (SQLite Session Log)│
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ 3. LAPISAN ANALISIS HIBRIDA (Hybrid Analysis Layer)          │
│    11 Symbolic Rule Engines + 9Router (DeepSeek/GPT-6.2/Claude) │
│    + DDL-Aware Validator (Filter Anti-Halusinasi 0%)        │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ 4. LAPISAN PERENCANAAN AKSI (Action Planning Layer)         │
│    Dependency Sorter 10 Fase + Pra-Sanitasi Data Kotor      │
│    + Auto-Quoting Identifier + Emergency Rollback Generator │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ 5. LAPISAN EKSEKUSI AMAN (Safe Execution Layer)             │
│ Simulasi SAVEPOINT / shadow_schema + One-Click Safe Healing │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ 6. BASIS DATA TARGET (Target Relational Environment)        │
│    PostgreSQL 14–16 / MySQL / MariaDB / SQLite Schemas      │
└─────────────────────────────────────────────────────────────┘
```

---

## ⚙️ Cara Kerja Sistem (End-to-End Pipeline)

Siklus kerja otonom DB-Doctor berjalan melalui 5 tahapan berurutan:

1. **Ingesti & Ekstraksi Metadata (`db/extractor.py`)**
   Sistem mengekstrak DDL fisik secara dinamis, mengumpulkan definisi tabel, kolom, tipe data, batasan integritas (PK/FK/CHECK/UNIQUE), dan katalog indeks B-Tree tanpa membebani performa database produksi.

2. **Analisis Anomali Hibrida (`agents/analyst.py` & `agents/rules/`)**
   - **Layer 1 (Simbolik):** Memindai skema secara deterministik terhadap 11 kategori cacat arsitektur standar industri.
   - **Layer 2 (Semantik):** LLM menelaah relasi semantik antartabel, mendeteksi anomali penamaan, serta mengidentifikasi ketidaksesuaian tipe data bisnis (misal kolom nominal uang bertipe `VARCHAR`).
   - **Layer 3 (DDL-Aware Validator):** Menyaring rekomendasi LLM terhadap katalog fisik riil. Rekomendasi fiktif pada tabel/kolom yang tidak ada langsung dieliminasi (0% halusinasi).

3. **Perencanaan Aksi Berdependensi (`agents/planner.py`)**
   Menyusun rencana tindakan (*Action Plan*) terurut **10 fase** dependensi logis guna mencegah deadlock atau kegagalan relasi:
   - *Fase 1:* Pra-sanitasi data kotor (`dirty_data`: pembersihan teks non-angka, anomali, dan data yatim FK).
   - *Fase 2:* Standardisasi penamaan identifier (`naming_violation`).
   - *Fase 3:* Penyesuaian tipe data kolom (`data_type_mismatch`).
   - *Fase 4:* Penetapan nilai bawaan kolom (`missing_default`).
   - *Fase 5:* Penegakan batasan `NOT NULL` (`missing_not_null`).
   - *Fase 6:* Penegakan batasan keunikan `UNIQUE` (`missing_unique`).
   - *Fase 7:* Penegakan batasan domain `CHECK` (`missing_check`).
   - *Fase 8:* Penambahan batasan `PRIMARY KEY` (`missing_primary_key`).
   - *Fase 9:* Deklarasi relasi `FOREIGN KEY` antartabel (`missing_foreign_key`).
   - *Fase 10:* Pembuatan indeks penunjang & eliminasi indeks duplikat (`missing_index`, `duplicate_index`).
   Setiap aksi dilengkapi kode pemulihan darurat (*Rollback Command*).

4. **Simulasi Transaksional Terisolasi (`agents/executor.py`)**
   Setiap kueri DDL disimulasikan sebelum dieksekusi nyata menggunakan mekanisme sesuai dialek DBMS: loop `SAVEPOINT sp_action_N` + `ROLLBACK` mutlak pada PostgreSQL, klon sementara `shadow_schema` pada MySQL/MariaDB, atau `static_analysis` pada SQLite. Hasil uji dicatat sebagai `simulated_ok` atau `failed_requires_manual` sehingga data operasional 100% aman selama simulasi.

5. **Pemulihan Mandiri Aman (*One-Click Safe Healing*)**
   Database Administrator (DBA) dapat menerapkan perbaikan dengan satu klik. Sistem **hanya mengeksekusi aksi yang telah terbukti 100% lulus simulasi dry-run**, sementara aksi yang gagal dilewati secara otomatis untuk mencegah kegagalan sistem.

---

## 🎯 11 Kategori Cacat Skema yang Didukung

| No | Kategori Cacat Skema | Tingkat Risiko | Dampak Teknis |
|:--:|---|:---:|---|
| 1 | `missing_primary_key` | **HIGH** | Tabel tanpa identitas baris unik; melanggar kaidah relasional Codd. |
| 2 | `missing_foreign_key` | **HIGH** | Terjadinya baris data yatim (*orphaned records*) yang merusak integritas. |
| 3 | `missing_index` | **HIGH** | Kolom Foreign Key atau kolom lookup belum terindeks sehingga `JOIN`/filter melakukan *sequential scan* lambat. |
| 4 | `data_type_mismatch` | **HIGH** | Kolom numerik/finansial disimpan sebagai `VARCHAR`, mencegah kalkulasi natif. |
| 5 | `dirty_data` | **HIGH** | Anomali data string ('SATU JUTA') atau negatif yang menggagalkan DDL alter. |
| 6 | `missing_not_null` | **MEDIUM** | Nilai kosong tak terkontrol pada kolom data operasional penting. |
| 7 | `missing_unique` | **MEDIUM** | Duplikasi identitas unik bisnis (seperti NIM, NIK, atau email). |
| 8 | `missing_check` | **MEDIUM** | Nilai tidak logis (misal saldo negatif atau kapasitas ruang < 0). |
| 9 | `missing_default` | **LOW** | Ketiadaan nilai bawaan konsisten untuk status boolean/waktu. |
| 10 | `duplicate_index` | **LOW** | Pemborosan memori RAM dan disk I/O akibat indeks redundan. |
| 11 | `naming_violation` | **LOW** | Pelanggaran konvensi camelCase yang memicu case-sensitivity issue di PostgreSQL. |

---

## 📂 Struktur Repositori Inti (*Pure Source Code*)

```
auditbot/
├── agents/                     # Modul agen cerdas otonom
│   ├── analyst.py              # Agen analis hibrida (Dual-layer LLM & rules)
│   ├── planner.py              # Agen perencana aksi 10 fase & pra-sanitasi
│   ├── executor.py             # Agen eksekusi simulasi SAVEPOINT / shadow_schema
│   ├── orchestrator.py         # Pengendali alur kerja pusat & state machine
│   └── rules/                  # Mesin aturan simbolik deterministik lintas-dialek
│       ├── schema_rules.py     # Implementasi aturan deteksi cacat skema
│       ├── filters.py          # Validator DDL anti-halusinasi
│       ├── data_rules.py       # Aturan sanitasi dirty data
│       ├── parser.py           # DDL parser lintas-dialek
│       ├── sql_dialect.py      # Adaptor dialek PostgreSQL/MySQL/MariaDB/SQLite
│       └── constants.py        # Konstanta bobot risiko & toleransi
├── db/                         # Lapisan konektivitas & persistensi data
│   ├── connector.py            # Pool koneksi RDBMS (SQLAlchemy / psycopg2 / pymysql)
│   ├── extractor.py            # Inspektor & ekstraktor katalog fisik DDL
│   ├── meta_db.py              # Pengelola SQLite internal metadata sesi
│   └── repository.py           # Repositori Evidence Ledger & riwayat audit
├── ui/                         # Antarmuka pengguna berbasis Streamlit
│   ├── app.py                  # Aplikasi utama web dashboard (Port 8501)
│   ├── components.py           # Komponen kartu KPI, explorer, & viewer
│   └── styles.py               # Tema visual dark glassmorphism modern
├── utils/                      # Pustaka pembantu sistem
│   ├── llm_client.py           # Klien integrasi gateway LLM (9Router / OpenAI)
│   ├── model_catalog.py        # Katalog & resolver ID model LLM
│   ├── parser.py               # Parser JSON toleran & validator skema respons
│   ├── rate_limiter.py         # Pengatur kuota laju panggilan inferensi AI
│   └── security.py             # Validator URI allowlist & proteksi anti-SSRF
├── experiments/                # Protokol evaluasi komparatif, holdout, & katalog aturan
├── tests/                      # Suite unit test, anti-overfitting, dialek, & evaluasi akurasi
├── setup.py                    # Manifes instalasi paket Python resmi
├── requirements.txt            # Daftar dependensi modul Python
├── .env.example                # Templat konfigurasi lingkungan anonim
└── README.md                   # Dokumentasi arsitektur dan panduan teknis
```

---

## 🚀 Panduan Memulai Cepat (*Quick Start*)

### 1. Prasyarat Lingkungan
* Python versi 3.10 atau yang lebih baru.
* PostgreSQL versi 14+ (disarankan menggunakan Docker).
* Akses internet untuk gateway inferensi LLM (9Router / OpenAI compatible).

### 2. Instalasi Dependensi
```bash
git clone https://github.com/ihxsana/auditbot.git
cd auditbot

# Buat virtual environment dan aktifkan
python3 -m venv .venv
source .venv/bin/activate

# Pasang pustaka yang dibutuhkan
pip install -r requirements.txt
pip install -e .
```

### 3. Konfigurasi Lingkungan (.env)
Salin berkas `.env.example` menjadi `.env` lalu sesuaikan kredensial Anda:
```bash
cp .env.example .env
```
Isi konfigurasi pada `.env`:
```ini
LLM_PROVIDER=9router
9Router_API_KEY=kunci_api_anda_di_sini
9Router_BASE_URL=http://localhost:20128/v1
# Supported model IDs (the UI dropdown exposes these exact values):
# GH/deepseek-v4.1-flash
# GH/gpt-6.2-sol
# GH/claude-opus-5.5
9Router_MODEL=GH/deepseek-v4.1-flash
# Dropdown options:
# 1. GH/deepseek-v4.1-flash
# 2. GH/gpt-6.2-sol
# 3. GH/claude-opus-5.5

DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/nama_database
DATABASE_SCHEMA=public
```

### 4. Menjalankan Aplikasi Web
```bash
streamlit run ui/app.py --server.port 8501
```
Akses antarmuka melalui peramban di `http://localhost:8501`.

### 5. Keamanan Akses Publik & Cloudflare WAF (Opsional / Deployment Publik)
AuditBot dirancang tetap mudah diakses untuk demo publik (tanpa login wajib bila `AUDITBOT_ACCESS_TOKEN` tidak disetel), dengan mitigasi berlapis terhadap penyalahgunaan:

1. **Host Allowlist (`DATABASE_URL_ALLOWED_HOSTS`):**
   Secara default hanya mengizinkan `localhost,127.0.0.1` dan menolak URI `sqlite://` (`ALLOW_SQLITE_URI=false`) agar konektor tidak dapat dimanfaatkan untuk SSRF menuju host LAN internal (`192.168.x.x`) atau cloud metadata (`169.254.169.254`). Tambahkan host secara eksplisit dipisahkan koma bila perlu.
2. **Mode Demo Read-Only (`PUBLIC_DEMO_MODE=true`):**
   Menonaktifkan mutasi sensitif pada UI maupun backend (`One-Click Healing`, hapus/rename riwayat sesi, serta tambah/ubah/hapus Custom Rules), sambil tetap memungkinkan pengguna menjalankan diagnosa & simulasi dry-run.
3. **Cloudflare WAF Rate Limiting (`your-domain.example.com`):**
   Untuk deployment di balik Cloudflare Tunnel tanpa mengunci halaman:
   - Buka **Cloudflare Dashboard → Security → WAF → Rate limiting rules**.
   - Buat rule untuk hostname `your-domain.example.com` (`http.host eq "your-domain.example.com"`), mengecualikan asset statis (`/_stcore/static/*`, `/favicon.ico`).
   - Tetapkan threshold **60 requests per 1 minute per IP** dengan aksi **Block** (atau *Managed Challenge*) selama **10 minutes** untuk mencegah spam LLM & exhaustion resource.
4. **Escape Hatch Allowlist (`DATABASE_URL_ALLOWED_HOSTS=*`):**
   Nilai `*` **bukan pelonggaran kecil** — ia mematikan **seluruh** pemeriksaan host, termasuk penolakan query `service`, `passfile`, `pgpassfile`, dan `options` yang menyebut host. Perlindungan SSRF ke LAN internal dan cloud metadata ikut mati. Gunakan **hanya** pada lingkungan lab/privat yang tidak terekspos internet. Untuk instance publik, tetap pakai daftar host eksplisit.
5. **Environment libpq (`PGSERVICE`, `PGSERVICEFILE`):**
   Jangan pernah menyetel kedua variabel ini pada unit systemd yang terekspos publik. libpq akan memakai berkas service tersebut untuk seluruh koneksi **tanpa melewati validator URI**, sehingga allowlist host tidak berlaku. Bila suatu saat service file memang dibutuhkan, tambahkan flag opt-in eksplisit dengan validasi tersendiri — bukan dengan menyalakan `PGSERVICE` global.

---

## 👥 Tim Pengembang (Para Pencipta Ciptaan)

Program Komputer ini dikembangkan oleh Tim Mahasiswa **Program Studi S1 Sistem Informasi, Fakultas Teknik, Universitas Negeri Surabaya (UNESA)**:

1. **Muhammad Ihsan Abdullah** (NIM: 23051214011) — *Project Lead & Core Architect*
2. **Nur Ramadhani Arifianto** (NIM: 23051214140) — *QA & Tester*
3. **Anung Anandhita Achmadi** (NIM: 23051214116) — *Rule Engine & Anti-Hallucination*
4. **Adam Mutaqien Hartopo** (NIM: 23051214117) — *Backend & Database Engineer*
5. **Alfadhil Saktia Tiswa** (NIM: 23051214115) — *Frontend & UI/UX Developer*

**Dosen Pembimbing:**
* Cendra Devayana Putra, S.Kom., M.IM., Ph.D.
* Erik Rahman, S.Kom., M.M.S.I.

---

## 📄 Lisensi & Hak Kekayaan Intelektual

Karya cipta perangkat lunak ini didaftarkan sebagai Ciptaan jenis **Program Komputer** pada Direktorat Jenderal Kekayaan Intelektual (DJKI) Kementerian Hukum dan HAM Republik Indonesia dengan pemegang hak cipta **Lembaga Penelitian dan Pengabdian Kepada Masyarakat (LPPM) Universitas Negeri Surabaya**.
