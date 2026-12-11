CREATE TABLE kategori_produk (
    id_kategori BIGINT PRIMARY KEY,
    nama_kategori VARCHAR(100) NOT NULL,
    deskripsi TEXT
);

CREATE TABLE produk (
    id_produk BIGINT PRIMARY KEY,
    kategori_id BIGINT REFERENCES kategori_produk(id_kategori),
    nama_produk VARCHAR(150) NOT NULL,
    harga NUMERIC(12,2),
    stok INTEGER
);

CREATE INDEX idx_produk_kategori_a ON produk (kategori_id);
CREATE INDEX idx_produk_kategori_b ON produk (kategori_id);

CREATE TABLE pelanggan (
    id_pelanggan BIGINT PRIMARY KEY,
    nama_pelanggan VARCHAR(150) NOT NULL,
    email VARCHAR(150),
    nomor_telepon VARCHAR(30),
    alamat TEXT
);

CREATE TABLE pesanan (
    id_pesanan BIGINT PRIMARY KEY,
    pelanggan_id BIGINT REFERENCES pelanggan(id_pelanggan),
    tanggal_pesanan TIMESTAMP,
    status_pesanan VARCHAR(30),
    total_bayar NUMERIC(12,2)
);

CREATE INDEX idx_pesanan_pelanggan ON pesanan (pelanggan_id);

CREATE TABLE item_pesanan (
    id_item BIGINT PRIMARY KEY,
    pesanan_id BIGINT REFERENCES pesanan(id_pesanan),
    produk_id BIGINT REFERENCES produk(id_produk),
    jumlah INTEGER,
    subtotal NUMERIC(12,2)
);
