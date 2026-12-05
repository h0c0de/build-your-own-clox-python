# Catatan Build 63 — VM Bytecode Lox (clox)

Satu berkas per irisan: konsep inti + temuan.

## Irisan 1 — Scanner, compiler, VM inti

Konsep: compiler satu-lintasan Pratt parser langsung
mengeluarkan bytecode (tanpa AST); VM mengeksekusi
dengan tumpukan nilai dan, sejak bab 24, CallFrame
(closure + ip + penunjuk slot). Semua pesan error
diambil verbatim dari sumber C referensi
(`error`/`consume`/`runtimeError` di compiler.c,
scanner.c, vm.c) — suite membandingkan teks DAN nomor
barisnya, jadi tebakan dari ingatan tidak cukup.

Temuan:
- `for` di buku memakai `match(TOKEN_RIGHT_PAREN)`
  untuk klausa inkremen — match MENGONSUMSI `)` bila
  ada. Versi awalku memakai cek-tanpa-konsumsi sehingga
  `)` bocor ke statement badan dan 10 berkas `for/`
  gagal dengan "Expect expression" di tempat yang
  salah. Satu kata berubah, 152/152 hijau.
- Setengah kegagalan awal ternyata bug HARNESS-ku
  sendiri: indeks grup regex `[line N]` bergeser satu
  (grup bahasa adalah grup 2, bukan 3), sehingga semua
  ekspektasi error berbentuk itu terbuang diam-diam.
  Pelajaran berulang seri ini: wasit pun harus diaudit.
- Angka dicetak dengan `"%g" % x` Python — CPython
  meneruskan semantik printf C untuk %g, persis yang
  diharapkan 339 ekspektasi irisan ini (termasuk
  `nan`/`inf` dan pemotongan 6 digit signifikan).

## Irisan 2 — Closure & upvalue

Konsep: upvalue menunjuk slot tumpukan selama terbuka
dan menangkap NILAINYA (menutup) saat lingkup berakhir
atau frame kembali. Daftar upvalue terbuka dijaga
terurut menurun berdasarkan lokasi tumpukan supaya
satu slot hanya punya satu upvalue (berbagi tangkapan
antar closure yang bersarang).

Temuan: 13/13 berkas folder closure hijau pada jalan
pertama — termasuk kasus klasik tiga closure dalam
satu iterasi loop yang masing-masing menangkap
variabel iterasi berbeda (kombinasi OP_CLOSE_UPVALUE
di akhir lingkup badan loop + slot terpisah per
iterasi dari deklarasi `var` di dalam badan).

## Irisan 3 — Kelas, method, inheritance, super

Konsep: method disimpan di tabel kelas; akses properti
memeriksa field dulu lalu mengikat method ke penerima
(bound method). Inheritance di clox BUKAN rantai
prototipe: OP_INHERIT MENYALIN semua method
superclass ke subclass saat deklarasi. `super` adalah
variabel lokal sintetis yang menahan superclass di
lingkup yang membungkus deklarasi method, sehingga
GET_SUPER/SUPER_INVOKE bekerja leksikal, bukan lewat
kelas si penerima.

Temuan:
- Tata letak tumpukan SUPER_INVOKE dikonfirmasi dari
  vm.c referensi sebelum menulis VM: superclass berada
  PALING ATAS tumpukan (di-pop lebih dulu), dan slot 0
  frame baru adalah `this` yang sudah ada di bawah
  argumen — bukan salinan baru.
- 81/81 berkas (class/method/this/constructor/field/
  inheritance/super) hijau pada jalan pertama.

## Irisan 4 — GC mark-sweep + suite penuh

Konsep: setiap objek heap (fungsi, closure, kelas,
instance, bound method, upvalue, natif) terdaftar di
registry VM saat lahir. Kolektor menandai dari akar —
tumpukan nilai, frame aktif, globals, rantai upvalue
terbuka — lalu menelusur (closure → fungsi + upvalue;
fungsi → konstanta objek; kelas → method; instance →
kelas + field; bound method → penerima + method) dan
menyapu yang tak tertandai. Ambang koleksi berlipat
dua dari jumlah yang hidup.

Hasil: seluruh korpus **246 berkas / 568 ekspektasi
hijau dua kali**: mode normal dan mode stres
(`LOXKU_STRES_GC=1`, koleksi sesudah SETIAP alokasi —
padanan DEBUG_STRESS_GC buku). Bukti in-process
tambahan: 2.000 closure sampah dalam loop terkumpul
sementara closure penjaga yang hidup tetap menghitung
benar sesudahnya, dan registry menyusut ke himpunan
yang terjangkau dari globals (< 20 objek).

Yang TIDAK dibangun, dinyatakan terbuka: NaN boxing
(bab 30) — optimasi representasi nilai internal;
perilaku bahasa identik dan suite tidak mengujinya.
