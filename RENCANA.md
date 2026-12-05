# Rencana Build 63 — VM Bytecode Lox (clox)

Panduan: buku *Crafting Interpreters* (Robert Nystrom),
Bagian III "A Bytecode Virtual Machine" (bab 14–30) —
teks penuh gratis di craftinginterpreters.com; repo
resmi munificent/craftinginterpreters dibekukan di
../clox-ref/repo (dibaca sebagai rujukan teks; tidak
ada kodenya yang dijalankan).

Wasit: suite uji resmi buku yang sama (folder test/
repo itu) untuk suite "clox" menurut tool/bin/test.dart:
**246 berkas uji** (265 total − 11 benchmark − 6
scanning − 2 expressions yang di-skip suite clox).
Harness uji = port setia aturan test.dart (regex
ekspektasi yang sama: `// expect:`, `// Error...`,
`// [line N] Error...`, `// expect runtime error:`;
kode keluar 65/70/0; baris jejak tumpukan runtime
error dicocokkan ke baris komentarnya).

Lingkup: keadaan akhir clox buku — scanner, compiler
satu-lintasan Pratt → bytecode, VM tumpukan dengan
frame, closure + upvalue, kelas + instance + method +
init, inheritance + super, GC mark-sweep sungguhan
(registry objek + penjejakan akar, mode stres per
alokasi untuk pembuktian). Bab 30 (NaN boxing) adalah
optimasi representasi internal — TIDAK diterapkan dan
dinyatakan terbuka: perilaku bahasa identik, yang
diuji suite adalah perilaku. Angka dicetak dengan
semantik %g C persis seperti clox (itu yang diharapkan
suite). Pembagian lox oleh nol mengikuti IEEE
(±inf/NaN), bukan pengecualian Python.

## Irisan

1. **Inti VM** — scanner, compiler ekspresi &
   statement, VM: nilai, aritmetika, global, lokal,
   alur kontrol, fungsi & panggilan dasar.
2. **Closure** — upvalue terbuka/tertutup, penangkapan
   per-iterasi, fungsi bersarang penuh.
3. **Kelas** — deklarasi, method, this, init, field,
   inheritance, super (panggilan + terikat).
4. **GC + suite penuh** — mark-sweep + mode stres;
   seluruh 246 berkas hijau; pagar ditutup.

## Pagar selesai

- [x] Irisan 1 lulus uji
- [x] Irisan 2 lulus uji
- [x] Irisan 3 lulus uji
- [x] Irisan 4 lulus uji
- [x] README + CATATAN lengkap
- [x] Total 568 ekspektasi suite resmi (246 berkas)
      hijau di mode normal DAN stres GC, + 2 bukti GC
      in-process — semua lulus
