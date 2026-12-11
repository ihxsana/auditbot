CREATE TABLE dokter (
    id_dokter BIGINT PRIMARY KEY,
    nama_dokter VARCHAR(150) NOT NULL,
    spesialisasi VARCHAR(100)
);

CREATE TABLE pasien (
    id_pasien BIGINT PRIMARY KEY,
    nama_pasien VARCHAR(150) NOT NULL,
    tanggal_lahir DATE,
    nomor_rekam_medis VARCHAR(30)
);

CREATE TABLE jadwal_praktik (
    id_jadwal BIGINT PRIMARY KEY,
    dokter_id BIGINT REFERENCES dokter(id_dokter),
    hari_praktik VARCHAR(20),
    jam_mulai TIMESTAMP,
    jam_selesai TIMESTAMP
);

CREATE INDEX idx_jadwal_dokter ON jadwal_praktik (dokter_id);

CREATE TABLE kunjungan (
    id_kunjungan BIGINT PRIMARY KEY,
    pasien_id BIGINT REFERENCES pasien(id_pasien),
    dokter_nama_ref VARCHAR(150) REFERENCES dokter(nama_dokter),
    tanggal_kunjungan DATE,
    keluhan TEXT
);

CREATE TABLE resep_obat (
    id_resep BIGINT PRIMARY KEY,
    kunjungan_id BIGINT REFERENCES kunjungan(id_kunjungan),
    nama_obat VARCHAR(150),
    dosis VARCHAR(50),
    jumlah INTEGER
);
