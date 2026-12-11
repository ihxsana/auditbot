CREATE TABLE laboratorium (
    id_lab BIGINT PRIMARY KEY,
    nama_lab VARCHAR(100) NOT NULL,
    gedung VARCHAR(50),
    kapasitas INTEGER
);

CREATE TABLE alat_lab (
    id_alat BIGINT PRIMARY KEY,
    lab_id BIGINT REFERENCES laboratorium(id_lab),
    nama_alat VARCHAR(150) NOT NULL,
    kode_inventaris VARCHAR(30),
    kondisi VARCHAR(30)
);

CREATE INDEX idx_alat_lab_lab_id ON alat_lab (lab_id);

CREATE TABLE peminjam (
    id_peminjam BIGINT PRIMARY KEY,
    nama_peminjam VARCHAR(150) NOT NULL,
    unit_kerja VARCHAR(100),
    nomor_kontak VARCHAR(30)
);

CREATE TABLE peminjaman (
    alat_id BIGINT REFERENCES alat_lab(id_alat),
    peminjam_id BIGINT REFERENCES peminjam(id_peminjam),
    tanggal_pinjam DATE,
    tanggal_rencana_kembali DATE,
    status_pinjam VARCHAR(30)
);

CREATE TABLE pengembalian (
    id_pengembalian BIGINT PRIMARY KEY,
    alat_id BIGINT REFERENCES alat_lab(id_alat),
    tanggal_kembali DATE,
    kondisi_saat_kembali VARCHAR(50),
    catatan_petugas TEXT
);
