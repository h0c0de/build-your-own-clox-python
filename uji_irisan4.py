"""Irisan 4: GC mark-sweep + suite penuh.

1. Seluruh korpus 246 berkas mode normal.
2. Seluruh korpus mode stres GC (kumpulkan sesudah
   SETIAP alokasi objek) — bukti akar penjejakan benar.
3. Bukti penyusutan registry: sampah massal terkumpul,
   closure yang hidup tetap bekerja sesudah GC.
"""
import io
import sys
from contextlib import redirect_stdout

import loxku
import uji_suite

gagal = 0

if not uji_suite.jalankan([], label="(irisan 4 normal)"):
    gagal += 1
if not uji_suite.jalankan([], {"LOXKU_STRES_GC": "1"},
                          label="(irisan 4 stres GC)"):
    gagal += 1

# -- bukti GC in-process --
cek = 0
lulus = 0
vm = loxku.VM()
sumber = """
fun buat() {
  var x = 0;
  fun naik() { x = x + 1; return x; }
  return naik;
}
var penjaga = buat();
for (var i = 0; i < 2000; i = i + 1) {
  var sampah = buat();
  sampah();
}
print penjaga();
print penjaga();
"""
buf = io.StringIO()
loxku._VM_AKTIF = None
with redirect_stdout(buf):
    kode = vm.tafsirkan(sumber)
cek += 1
if kode == 0 and buf.getvalue() == "1\n2\n":
    lulus += 1
else:
    print("GC: keluaran salah: %r kode=%d" % (buf.getvalue(),
                                              kode))
# Sesudah program selesai, paksa kumpul: yang hidup hanya
# yang terjangkau dari globals (penjaga + clock + fungsi).
vm.tumpukan.clear()
vm.frames.clear()
vm.kumpulkan()
cek += 1
if len(vm.objek) < 20:
    lulus += 1
else:
    print("GC: registry tidak menyusut: %d objek" % len(vm.objek))
print("== Bukti GC in-process: %d/%d" % (lulus, cek))
if lulus != cek:
    gagal += 1

sys.exit(1 if gagal else 0)
