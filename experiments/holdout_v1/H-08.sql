CREATE TABLE departemen (
    id_departemen BIGINT PRIMARY KEY,
    nama_departemen VARCHAR(100) NOT NULL,
    kode_departemen VARCHAR(20)
);

CREATE TABLE jabatan (
    id_jabatan BIGINT PRIMARY KEY,
    nama_jabatan VARCHAR(100) NOT NULL,
    tingkat_jabatan INTEGER
);

CREATE TABLE karyawan (
    id_karyawan BIGINT PRIMARY KEY,
    departemen_id BIGINT REFERENCES departemen(id_departemen),
    jabatan_id BIGINT REFERENCES jabatan(id_jabatan),
    nama_karyawan VARCHAR(150) NOT NULL,
    tanggal_bergabung DATE
);

CREATE INDEX idx_karyawan_departemen_x ON karyawan (departemen_id);
CREATE INDEX idx_karyawan_departemen_y ON karyawan (departemen_id);
CREATE INDEX idx_karyawan_jabatan ON karyawan (jabatan_id);

CREATE TABLE slip_gaji (
    id_slip BIGINT PRIMARY KEY,
    karyawan_id BIGINT REFERENCES karyawan(id_karyawan),
    periode_bulan INTEGER,
    periode_tahun INTEGER,
    total_gaji NUMERIC(12,2)
);

CREATE TABLE komponen_gaji (
    id_komponen BIGINT PRIMARY KEY,
    slip_id BIGINT REFERENCES slip_gaji(id_slip),
    jenis_komponen VARCHAR(50),
    nominal NUMERIC(12,2)
);
