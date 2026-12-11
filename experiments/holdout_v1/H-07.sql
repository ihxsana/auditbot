CREATE TABLE gudang (
    id_gudang BIGINT PRIMARY KEY,
    nama_gudang VARCHAR(100) NOT NULL,
    lokasi VARCHAR(150)
);

CREATE TABLE rak_penyimpanan (
    id_rak BIGINT PRIMARY KEY,
    gudang_id BIGINT REFERENCES gudang(id_gudang),
    kode_rak VARCHAR(30),
    kapasitas_maksimum INTEGER
);

CREATE INDEX idx_rak_gudang ON rak_penyimpanan (gudang_id);

CREATE TABLE barang (
    id_barang BIGINT PRIMARY KEY,
    rak_id BIGINT REFERENCES rak_penyimpanan(id_rak),
    nama_barang VARCHAR(150) NOT NULL,
    satuan VARCHAR(20),
    stok_saat_ini INTEGER
);

CREATE TABLE penerimaan_barang (
    barang_id BIGINT REFERENCES barang(id_barang),
    tanggal_terima DATE,
    jumlah_diterima INTEGER,
    nomor_surat_jalan VARCHAR(50)
);

CREATE TABLE pengiriman_barang (
    id_pengiriman BIGINT PRIMARY KEY,
    barang_id BIGINT REFERENCES barang(id_barang),
    tanggal_kirim DATE,
    jumlah_dikirim INTEGER,
    tujuan_pengiriman VARCHAR(150)
);
