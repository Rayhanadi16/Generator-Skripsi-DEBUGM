"""
Riwayat pembaruan yang ditampilkan di jendela "Yang baru".

Menulis pengumuman baru: tambahkan satu entri di PALING ATAS daftar PEMBARUAN.
Poin ditulis dalam bahasa pengunjung: apa yang sekarang bisa mereka lakukan, bukan istilah teknis.
"""

from datetime import date

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
         "Oktober", "November", "Desember"]

PEMBARUAN = [
    {
        "versi": "1.15",
        "tanggal": date(2026, 12, 17),
        "judul": "Sampul selalu muat satu halaman",
        "poin": [
            "Sampul selalu muat satu halaman di Word, termasuk untuk judul yang panjang. Sebelumnya nama "
            "program studi dan universitas bisa terdorong ke halaman kedua, padahal di preview terlihat muat.",
            "Preview sampul sekarang memakai jarak yang sama dengan file Word, jadi yang terlihat di preview "
            "sama dengan hasil unduhan.",
        ],
    },
    {
        "versi": "1.14",
        "tanggal": date(2026, 12, 14),
        "judul": "Perbaikan daftar tabel, gambar, dan lampiran di Word",
        "poin": [
            "Daftar tabel, daftar gambar, dan daftar lampiran sekarang terisi di Word yang memakai "
            "pengaturan wilayah Indonesia. Sebelumnya daftar ini kosong.",
            "Nomor halaman di semua daftar tidak lagi berubah jadi 1. Word tidak lagi bertanya soal update "
            "fields saat file dibuka. Setelah file selesai dimuat, klik kanan di tulisan Daftar belum terisi "
            "lalu pilih Update Field, di setiap halaman daftar.",
            "File Word sekarang tersusun sesuai aturan format Word, jadi lebih aman dibuka di Word versi lain.",
        ],
    },
    {
        "versi": "1.13",
        "tanggal": date(2026, 12, 9),
        "judul": "Rumus Word asli dan daftar kata baku lebih lengkap",
        "poin": [
            "Rumus sekarang jadi Equation Word asli yang bisa diedit, lengkap dengan subskrip, pecahan, akar, "
            "sigma, dan huruf Yunani. Contoh: `[[RUMUS: Y_{it} = \\alpha + \\beta X_{it} + \\varepsilon_{it}]]`. "
            "Cara menulisnya ada di bagian Cara menulis isi dan penanda khusus.",
            "Impor draft sekarang membawa rumus Equation dari Word, subskrip dan superskrip (CO₂, m²), "
            "huruf miring di dalam tabel, dan teks yang berupa tautan. Sebelumnya bagian ini hilang.",
            "Subskrip dan superskrip juga bisa ditulis di tengah kalimat: `CO_{2}` dan `m^{2}`.",
            "Periksa tulisan sekarang mengenali sekitar 170 kata tidak baku tambahan sesuai KBBI, misalnya "
            "defenisi, hektar, marjinal, sinergitas, meminimalisir, menterapkan, memposisikan, tribulan, "
            "dan kenapa, lengkap dengan bentuk bakunya.",
            "Tabel tidak lagi melewati margin, baik di preview maupun di file Word. Lebar kolom diatur "
            "otomatis menurut isinya, jadi kolom berisi kalimat panjang dapat ruang lebih dan kata yang "
            "sering muncul tidak terpenggal.",
            "Di Format halaman ada dua pengaturan baru: jarak antarparagraf (bawaannya 0 pt, sesuai panduan) "
            "dan ukuran huruf tabel (9 sampai 12 pt) untuk tabel yang kolomnya banyak.",
            "Pecahan di preview tidak lagi terpotong menjadi beberapa baris.",
        ],
    },
    {
        "versi": "1.12",
        "tanggal": date(2026, 11, 17),
        "judul": "Buku panduan Cara Pakai",
        "poin": [
            "Tombol Cara Pakai di pojok kanan atas membuka buku panduan penggunaan (PDF).",
        ],
    },
    {
        "versi": "1.11",
        "tanggal": date(2026, 11, 17),
        "judul": "Gambar, sub-subbab, dan kerangka",
        "poin": [
            "Tambah gambar langsung dari subbab: pilih filenya, isi judul dan sumber, atur lebarnya, lalu pilih "
            "setelah paragraf mana gambar diletakkan. Tidak perlu mengetik penanda lagi.",
            "Atur susunan di setiap subbab: naikkan atau turunkan gambar, tabel, dan rumus dengan tombol, "
            "dan ubah judul, sumber, lebar, atau file gambar tanpa menyentuh penandanya.",
            "Tambah sub-subbab tanpa mengetik ###: isi judulnya, pilih letaknya, dan nomornya dihitung sendiri. "
            "Dari Atur susunan, sub-subbab bisa dipindah, diganti nama, atau dihapus.",
            "Panel Kerangka laporan di tab Bab: ganti nama, tambah, hapus, dan ubah urutan subbab serta "
            "sub-subbab dari satu tempat. Isinya ikut pindah, dan daftar isi selalu mengikuti.",
            "Singkatan dan istilah berkapital khusus di judul (ROA, e-Commerce) tidak lagi diubah hurufnya.",
            "Tab Gambar & logo sekarang menunjukkan setiap gambar dipakai di subbab mana.",
        ],
    },
    {
        "versi": "1.10",
        "tanggal": date(2026, 11, 16),
        "judul": "Kemungkinan typo dan istilah asing",
        "poin": [
            "Tab Periksa tulisan sekarang juga menandai kemungkinan typo, lengkap dengan saran ejaannya.",
            "Istilah asing yang belum ditulis miring ikut ditandai, dan bisa dimiringkan sekaligus dengan satu klik.",
            "Semua pemeriksaan berjalan di aplikasi ini saja, tanpa AI dan tanpa mengirim tulisanmu ke mana pun.",
        ],
    },
    {
        "versi": "1.9",
        "tanggal": date(2026, 11, 16),
        "judul": "Periksa kata tidak baku",
        "poin": [
            "Tab baru Periksa tulisan di tahap 3 mencari kata tidak baku seperti analisa, resiko, dan praktek, "
            "termasuk bentuk berimbuhannya, lalu menawarkan bentuk bakunya.",
            "Satu klik Ganti semua mengganti kata itu di seluruh laporan. Kata yang memang kamu sengaja bisa diabaikan.",
        ],
    },
    {
        "versi": "1.8",
        "tanggal": date(2026, 11, 16),
        "judul": "Menu dikelompokkan menjadi 4 tahap",
        "poin": [
            "Sembilan tab sekarang dikelompokkan menjadi empat tahap: Isi laporan, Bahan pendukung, Periksa, "
            "dan Buat file. Isianmu tetap ada saat berpindah tahap.",
            "Mengetik di tab Bab terasa lebih ringan, karena hanya tahap yang sedang dibuka yang diproses.",
        ],
    },
    {
        "versi": "1.7",
        "tanggal": date(2026, 11, 15),
        "judul": "PDF pratinjau",
        "poin": [
            "Setelah file Word dibuat, kamu bisa langsung membuat PDF pratinjau untuk dikirim ke pembimbing.",
            "Untuk pengumpulan resmi tetap simpan PDF dari Word, karena pemotongan halamannya bisa sedikit berbeda.",
        ],
    },
    {
        "versi": "1.6",
        "tanggal": date(2026, 11, 15),
        "judul": "Rujukan silang otomatis",
        "poin": [
            "Tulis [[REF: #label]] di kalimat, dan aplikasi menggantinya dengan nomor yang benar, misalnya Tabel 4.2.",
            "Nomornya ikut berubah sendiri kalau kamu menambah atau memindahkan tabel, gambar, atau rumus.",
        ],
    },
    {
        "versi": "1.5",
        "tanggal": date(2026, 11, 14),
        "judul": "Tabel dari Excel atau CSV",
        "poin": [
            "Tabel hasil olah data bisa langsung disisipkan dari file .xlsx atau .csv lewat tab Bab, tanpa mengetik ulang.",
            "Angka ditulis dengan format Indonesia (1.250.000 dan 3,14), dan tabelnya masih bisa disunting sesudahnya.",
        ],
    },
    {
        "versi": "1.4",
        "tanggal": date(2026, 11, 14),
        "judul": "Impor pustaka dari Zotero atau Mendeley",
        "poin": [
            "Daftar pustaka bisa diisi sekaligus dari file .bib atau .ris hasil ekspor Zotero atau Mendeley.",
            "Kamu memilih dulu referensi mana yang dipakai, dan yang sudah ada tidak ditambahkan dua kali.",
        ],
    },
    {
        "versi": "1.3",
        "tanggal": date(2026, 11, 14),
        "judul": "Cek sitasi",
        "poin": [
            "Kutipan di isi bab sekarang dicocokkan dengan daftar pustaka. Kutipan yang belum punya entri dan "
            "entri yang tidak pernah dikutip muncul di tab Preview dan tab Pustaka & lampiran.",
            "Sumber pada gambar dan tabel ikut diperiksa.",
        ],
    },
    {
        "versi": "1.2",
        "tanggal": date(2026, 11, 13),
        "judul": "Simpan otomatis di browser",
        "poin": [
            "Isian, gambar, dan logo sekarang tersimpan otomatis di perangkatmu sendiri, jadi bisa dilanjutkan "
            "saat aplikasi dibuka lagi di browser yang sama.",
            "Ada tombol Hapus simpanan di perangkat ini, untuk dipakai di komputer bersama.",
        ],
    },
    {
        "versi": "1.1",
        "tanggal": date(2026, 11, 13),
        "judul": "Tampilan baru",
        "poin": [
            "Tampilan lebih rapi di ponsel, dan ada mode gelap lewat tombol di pojok kanan atas.",
            "Preview halaman ikut menyesuaikan mode gelap.",
            "Pengambilan rincian referensi dari DOI atau PDF jurnal sudah diperbaiki.",
        ],
    },
    {
        "versi": "1.0",
        "tanggal": date(2026, 11, 11),
        "judul": "Versi web pertama",
        "poin": ["Generator laporan tugas akhir bisa dipakai langsung dari browser."],
    },
]

VERSI = PEMBARUAN[0]["versi"]


def tanggal_teks(tanggal):
    return f"{tanggal.day} {BULAN[tanggal.month - 1]} {tanggal.year}"
