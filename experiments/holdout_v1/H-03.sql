CREATE TABLE program_beasiswa (
    id_program BIGINT PRIMARY KEY,
    nama_program VARCHAR(150) NOT NULL,
    jenis_beasiswa VARCHAR(50),
    nominal_per_tahun NUMERIC(12,2)
);

CREATE TABLE penerima_beasiswa (
    id_penerima BIGINT PRIMARY KEY,
    program_id BIGINT REFERENCES program_beasiswa(id_program),
    sponsor_id BIGINT REFERENCES sponsor_eksternal(id_sponsor),
    nama_penerima VARCHAR(150) NOT NULL,
    tahun_angkatan INTEGER,
    status_aktif VARCHAR(20)
);

CREATE INDEX idx_penerima_program ON penerima_beasiswa (program_id);

CREATE TABLE pencairan_dana (
    id_pencairan BIGINT PRIMARY KEY,
    penerima_id BIGINT REFERENCES penerima_beasiswa(id_penerima),
    tanggal_pencairan DATE,
    jumlah_dicairkan NUMERIC(12,2),
    metode_pencairan VARCHAR(50)
);

CREATE TABLE evaluasi_penerima (
    id_evaluasi BIGINT PRIMARY KEY,
    penerima_id BIGINT REFERENCES penerima_beasiswa(id_penerima),
    semester_evaluasi VARCHAR(20),
    ipk_terkini NUMERIC(3,2),
    hasil_evaluasi VARCHAR(30)
);
