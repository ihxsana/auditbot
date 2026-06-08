# 🚀 DB-Doctor Strategic Roadmap

Dokumen ini merancang alur pengembangan fitur masa depan untuk **DB-Doctor: Autonomous Self-Healing Database Agent**. Fokus utama adalah meningkatkan akurasi (Intelligence), keandalan (Reliability), dan pengalaman pengguna (UX).

---

## 📅 Ringkasan Tahapan

| Fase       | Fitur Utama                  | Fokus                               |
| :--------- | :--------------------------- | :---------------------------------- |
| **Fase 1** | **SQLite Support**           | Pondasi & Aksesibilitas             |
| **Fase 2** | **Session Memory & History** | Kontinuitas & Pengenalan Masalah    |
| **Fase 3** | **Audit Trail**              | Keamanan & Transparansi             |
| **Fase 4** | **Custom Rule Engine**       | Personalisasi & Standard Perusahaan |

---

## 🛠 Detail Implementasi

### Fase 1: Foundation (SQLite Support)

Membangun sistem penyimpanan lokal untuk metadata aplikasi.

- **Tujuan:** Memungkinkan aplikasi berjalan tanpa dependency DB eksternal untuk menyimpan log/history.
- **Tugas:**
  - Tambahkan driver `sqlite3` ke `requirements.txt`.
  - Buat schema database internal (`db_doctor_meta.db`) untuk menyimpan issues, logs, dan settings.
  - Implementasikan Repository Pattern agar agent bisa menyimpan hasil scan ke SQLite.


### Fase 2: Persistence (Memory & History Tracker)

Memberikan "ingatan" jangka panjang kepada Agent.

- **Tujuan:** Menghindari scan berulang untuk masalah yang sama dan melacak progress perbaikan.
- **Fitur:**
  - **Issue Deduplication:** Jika issue yang sama ditemukan lagi, update "Last Seen" alih-alih membuat entri baru.
  - **Timeline View:** Tampilkan grafik/list kapan sebuah isu muncul dan kapan statusnya berubah menjadi "Fixed".

### Fase 3: Governance (Audit Trail)

Mencatat setiap tindakan yang dilakukan Agent demi keamanan.

- **Tujuan:** Memberikan transparansi penuh kepada DBA/Developer.
- **Log Detail:**
  - **Timestamp:** Kapan perubahan dilakukan.
  - **Actor:** Siapa yang menekan tombol fix (User ID/Session).
  - **SQL Executed:** Perintah SQL mentah yang dijalankan ke database target.
  - **Impact:** Snapshot status sebelum dan sesudah perbaikan.

### Fase 4: Extensibility (Custom Rule Engine)

Memberikan kendali penuh kepada user untuk menentukan aturan audit sendiri.

- **Tujuan:** Menyesuaikan Agent dengan standar internal perusahaan yang unik.
- **Contoh Aturan:**
  - _"Semua tabel harus memiliki kolom `created_at` dan `updated_at`."_
  - _"Dilarang menggunakan tipe data `TEXT` untuk kolom nama, gunakan `VARCHAR(255)`."_
- **Implementasi:** User menginput rule via UI, lalu rule tersebut disisipkan ke dalam System Prompt Agent saat proses analisa.

---

## 💡 Prinsip Pengembangan

1.  **Safety First:** Setiap tindakan "Auto-Fix" harus selalu melalui tahap validasi dan tercatat di Audit Trail.
2.  **Model Agnostic:** Struktur kode harus fleksibel sehingga provider LLM bisa diganti/ditambah di masa depan tanpa merombak logika bisnis.
3.  **Local-First Metadata:** Data meta (history/logs) sebaiknya tetap di SQLite lokal agar mudah di-backup dan tidak membebani database produksi yang sedang di-audit.

---

_Dibuat untuk pengembangan DB-Doctor._
