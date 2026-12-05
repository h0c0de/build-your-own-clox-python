# Build Your Own VM Bytecode Lox (clox) — Python

Implementasi ulang keadaan akhir Bagian III buku
*Crafting Interpreters* (Robert Nystrom) dalam Python
murni: scanner, compiler satu-lintasan Pratt yang
menghasilkan bytecode, dan VM tumpukan dengan frame,
closure + upvalue, kelas + method + inheritance +
super, dan garbage collector mark-sweep sungguhan.

## Menjalankan

```
python3 loxku.py program.lox   # jalankan berkas
python3 loxku.py               # REPL sederhana
```

Kode keluar meniru clox: 0 sukses, 65 error kompilasi,
70 error runtime, 64 salah pemakaian. Pesan error,
jejak tumpukan runtime error, dan format cetak angka
(semantik `%g` C) meniru clox persis.

## Verifikasi

Wasitnya adalah suite uji resmi buku itu sendiri
(repo munificent/craftinginterpreters, folder `test/`),
untuk suite "clox" sebagaimana didefinisikan
`tool/bin/test.dart`: **246 berkas uji, 568
ekspektasi**. Harness `uji_suite.py` adalah port setia
aturan runner resmi (regex ekspektasi yang sama:
`// expect:`, `// Error...`, `// [line N] Error...`,
`// expect runtime error:`; validasi kode keluar dan
baris jejak tumpukan). Berkas uji tidak disertakan di
repo ini; taruh clone repo resmi sebagai
`../clox-ref/repo` untuk menjalankannya.

```
python3 uji_irisan1.py   # 152 berkas fitur inti
python3 uji_irisan2.py   # 13 berkas closure
python3 uji_irisan3.py   # 81 berkas kelas
python3 uji_irisan4.py   # 246 berkas x2 mode + GC
```

Hasil: **semua hijau** — termasuk seluruh korpus
dijalankan ulang dengan GC dipaksa mengumpul sesudah
*setiap* alokasi objek (mode stres
`LOXKU_STRES_GC=1`, padanan `DEBUG_STRESS_GC` buku),
membuktikan akar penjejakan GC benar.

## Catatan desain

- Nilai: nil → `None`, bool → `bool`, number → `float`
  (double IEEE, sama seperti C), string → `str`,
  objek → kelas `Lox*`. Pembagian oleh nol mengikuti
  IEEE (±inf/NaN), bukan pengecualian Python.
- GC mark-sweep: registry objek hidup, akar = tumpukan
  nilai + frame + globals + upvalue terbuka; ambang
  berlipat dua. Objek yang tak terjangkau benar-benar
  disapu dari registry (dibuktikan di `uji_irisan4.py`).
- Bab 30 (NaN boxing) sengaja tidak diterapkan: itu
  optimasi representasi internal; perilaku bahasa —
  yang diuji suite — identik. Dinyatakan terbuka di
  RENCANA.md dan CATATAN.md.
- `clock()` native memakai waktu proses, seperti
  `clock()` C di buku.

Kode ditulis sebagai latihan belajar dengan atribusi;
semua pesan error dan perilaku mengikuti buku dan
suite resminya.
