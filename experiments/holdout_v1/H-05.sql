CREATE TABLE toko (
    id_toko BIGINT PRIMARY KEY,
    nama_toko VARCHAR(100) NOT NULL,
    kode_toko VARCHAR(20) NOT NULL,
    kota VARCHAR(50),
    CONSTRAINT uq_toko_kode UNIQUE (kode_toko)
);

CREATE TABLE kasir (
    id_kasir BIGINT PRIMARY KEY,
    toko_id BIGINT REFERENCES toko(id_toko),
    nama_kasir VARCHAR(100) NOT NULL,
    shift VARCHAR(20)
);

CREATE INDEX idx_kasir_toko ON kasir (toko_id);

CREATE TABLE metode_pembayaran (
    id_metode BIGINT PRIMARY KEY,
    nama_metode VARCHAR(50) NOT NULL,
    kode_metode VARCHAR(20)
);

CREATE UNIQUE INDEX idx_metode_kode ON metode_pembayaran (kode_metode);

CREATE TABLE transaksi_penjualan (
    id_transaksi BIGINT PRIMARY KEY,
    kasir_id BIGINT REFERENCES kasir(id_kasir),
    kode_metode_ref VARCHAR(20) REFERENCES metode_pembayaran(kode_metode),
    tanggal_transaksi TIMESTAMP,
    total_transaksi NUMERIC(12,2)
);

CREATE INDEX idx_transaksi_kasir ON transaksi_penjualan (kasir_id);

CREATE TABLE detail_transaksi (
    id_detail BIGINT PRIMARY KEY,
    transaksi_id BIGINT REFERENCES transaksi_penjualan(id_transaksi),
    nama_barang VARCHAR(150),
    jumlah INTEGER,
    harga_satuan NUMERIC(12,2)
);
