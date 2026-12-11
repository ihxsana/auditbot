CREATE TABLE jalur_seleksi (
    id_jalur BIGINT PRIMARY KEY,
    kode_jalur VARCHAR(20) NOT NULL,
    nama_jalur VARCHAR(100) NOT NULL,
    kuota INTEGER,
    CONSTRAINT uq_jalur_kode UNIQUE (kode_jalur)
);

CREATE TABLE pendaftar (
    id_pendaftar BIGINT PRIMARY KEY,
    nomor_pendaftaran VARCHAR(30) NOT NULL,
    nama_lengkap VARCHAR(150) NOT NULL,
    email VARCHAR(150),
    tanggal_daftar DATE,
    jalur_id BIGINT REFERENCES jalur_seleksi(id_jalur)
);

CREATE UNIQUE INDEX idx_pendaftar_nomor ON pendaftar (nomor_pendaftaran);

CREATE TABLE dokumen_pendaftar (
    id_dokumen BIGINT PRIMARY KEY,
    pendaftar_id BIGINT REFERENCES pendaftar(id_pendaftar),
    jenis_dokumen VARCHAR(50),
    status_verifikasi VARCHAR(30),
    tanggal_upload TIMESTAMP
);

CREATE INDEX idx_dokumen_pendaftar_id ON dokumen_pendaftar (pendaftar_id);

CREATE TABLE jadwal_tes (
    id_jadwal BIGINT PRIMARY KEY,
    jalur_id BIGINT REFERENCES jalur_seleksi(id_jalur),
    lokasi VARCHAR(100),
    tanggal_tes DATE,
    kapasitas_ruang INTEGER
);

CREATE TABLE hasil_tes (
    id_hasil BIGINT PRIMARY KEY,
    nomor_pendaftaran_ref VARCHAR(30) REFERENCES pendaftar(nomor_pendaftaran),
    jadwal_id BIGINT REFERENCES jadwal_tes(id_jadwal),
    skor_numerik NUMERIC(6,2),
    status_kelulusan VARCHAR(20)
);

CREATE INDEX idx_hasil_tes_jadwal ON hasil_tes (jadwal_id);

CREATE TABLE pengumuman_jalur (
    id_pengumuman BIGINT PRIMARY KEY,
    kode_jalur_ref VARCHAR(20) REFERENCES jalur_seleksi(kode_jalur),
    tanggal_umum DATE,
    keterangan TEXT
);
