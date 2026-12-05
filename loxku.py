"""VM bytecode Lox (clox) dalam Python murni.

Implementasi ulang keadaan akhir Bagian III buku
*Crafting Interpreters* (Robert Nystrom): scanner,
compiler satu-lintasan Pratt yang menghasilkan bytecode,
VM tumpukan dengan frame, closure + upvalue, kelas +
method + inheritance + super, dan GC mark-sweep
sungguhan. Perilaku (pesan error, kode keluar, format
cetak %g) meniru clox C persis — itu yang dinilai suite
uji resmi buku. Bab 30 (NaN boxing) sengaja tidak
diterapkan: optimasi representasi internal, perilaku
bahasa identik.

Nilai Lox: nil -> None, bool -> bool Python, number ->
float Python (double, sama seperti C), string -> str
Python, objek -> kelas-kelas Lox* di bawah.
"""
import math
import os
import sys
import time

# ----------------------------------------------------------------
# Scanner
# ----------------------------------------------------------------

TOKEN = {
    "LEFT_PAREN": 0, "RIGHT_PAREN": 1, "LEFT_BRACE": 2,
    "RIGHT_BRACE": 3, "COMMA": 4, "DOT": 5, "MINUS": 6,
    "PLUS": 7, "SEMICOLON": 8, "SLASH": 9, "STAR": 10,
    "BANG": 11, "BANG_EQUAL": 12, "EQUAL": 13,
    "EQUAL_EQUAL": 14, "GREATER": 15, "GREATER_EQUAL": 16,
    "LESS": 17, "LESS_EQUAL": 18, "IDENTIFIER": 19,
    "STRING": 20, "NUMBER": 21, "AND": 22, "CLASS": 23,
    "ELSE": 24, "FALSE": 25, "FOR": 26, "FUN": 27,
    "IF": 28, "NIL": 29, "OR": 30, "PRINT": 31,
    "RETURN": 32, "SUPER": 33, "THIS": 34, "TRUE": 35,
    "VAR": 36, "WHILE": 37, "ERROR": 38, "EOF": 39,
}
for _nama, _kode in list(TOKEN.items()):
    globals()["T_" + _nama] = _kode

KATA_KUNCI = {
    "and": T_AND, "class": T_CLASS, "else": T_ELSE,
    "false": T_FALSE, "for": T_FOR, "fun": T_FUN,
    "if": T_IF, "nil": T_NIL, "or": T_OR,
    "print": T_PRINT, "return": T_RETURN, "super": T_SUPER,
    "this": T_THIS, "true": T_TRUE, "var": T_VAR,
    "while": T_WHILE,
}


class Token:
    __slots__ = ("tipe", "teks", "baris")

    def __init__(self, tipe, teks, baris):
        self.tipe = tipe
        self.teks = teks
        self.baris = baris


class Pemindai:
    def __init__(self, sumber):
        self.sumber = sumber
        self.awal = 0
        self.kini = 0
        self.baris = 1

    def _di_akhir(self):
        return self.kini >= len(self.sumber)

    def _maju(self):
        c = self.sumber[self.kini]
        self.kini += 1
        return c

    def _intip(self):
        return "\0" if self._di_akhir() else self.sumber[self.kini]

    def _intip_berikut(self):
        if self.kini + 1 >= len(self.sumber):
            return "\0"
        return self.sumber[self.kini + 1]

    def _cocok(self, harap):
        if self._di_akhir() or self.sumber[self.kini] != harap:
            return False
        self.kini += 1
        return True

    def _token(self, tipe):
        return Token(tipe, self.sumber[self.awal:self.kini],
                     self.baris)

    def _token_error(self, pesan):
        return Token(T_ERROR, pesan, self.baris)

    def _lewati_spasi(self):
        while True:
            c = self._intip()
            if c in " \r\t":
                self._maju()
            elif c == "\n":
                self.baris += 1
                self._maju()
            elif c == "/":
                if self._intip_berikut() == "/":
                    while self._intip() != "\n" \
                            and not self._di_akhir():
                        self._maju()
                else:
                    return
            else:
                return

    def _cek_kata(self, mulai, sisa, teks, tipe):
        potong = self.sumber[self.awal:self.kini]
        return tipe if potong == teks else T_IDENTIFIER

    def _identifikasi(self):
        while True:
            c = self._intip()
            if c.isalnum() or c == "_":
                self._maju()
            else:
                break
        teks = self.sumber[self.awal:self.kini]
        return self._token(KATA_KUNCI.get(teks, T_IDENTIFIER))

    def _angka(self):
        while self._intip().isdigit():
            self._maju()
        if self._intip() == "." and self._intip_berikut().isdigit():
            self._maju()
            while self._intip().isdigit():
                self._maju()
        return self._token(T_NUMBER)

    def _string(self):
        while self._intip() != '"' and not self._di_akhir():
            if self._intip() == "\n":
                self.baris += 1
            self._maju()
        if self._di_akhir():
            return self._token_error("Unterminated string.")
        self._maju()  # petik penutup
        return self._token(T_STRING)

    def pindai_token(self):
        self._lewati_spasi()
        self.awal = self.kini
        if self._di_akhir():
            return self._token(T_EOF)
        c = self._maju()
        if c.isalpha() or c == "_":
            return self._identifikasi()
        if c.isdigit():
            return self._angka()
        tunggal = {
            "(": T_LEFT_PAREN, ")": T_RIGHT_PAREN,
            "{": T_LEFT_BRACE, "}": T_RIGHT_BRACE,
            ";": T_SEMICOLON, ",": T_COMMA, ".": T_DOT,
            "-": T_MINUS, "+": T_PLUS, "/": T_SLASH,
            "*": T_STAR,
        }
        if c in tunggal:
            return self._token(tunggal[c])
        if c == "!":
            return self._token(
                T_BANG_EQUAL if self._cocok("=") else T_BANG)
        if c == "=":
            return self._token(
                T_EQUAL_EQUAL if self._cocok("=") else T_EQUAL)
        if c == "<":
            return self._token(
                T_LESS_EQUAL if self._cocok("=") else T_LESS)
        if c == ">":
            return self._token(
                T_GREATER_EQUAL if self._cocok("=") else T_GREATER)
        if c == '"':
            return self._string()
        return self._token_error("Unexpected character.")


# ----------------------------------------------------------------
# Nilai & objek
# ----------------------------------------------------------------

def format_angka(x):
    """Semantik %g C persis (yang dipakai clox printf)."""
    return "%g" % x


def adalah_angka(v):
    return isinstance(v, float)


def salahi(v):
    """isFalsey clox: hanya nil dan false."""
    return v is None or v is False


def nilai_sama(a, b):
    """valuesEqual clox."""
    if type(a) is not type(b):
        # bool dan float beda tipe di Python maupun Lox;
        # None hanya sama dgn None (tertangani di bawah).
        if a is None or b is None:
            return a is b
        return False
    if isinstance(a, float):
        return a == b  # NaN != NaN, seperti double C
    if isinstance(a, (str, bool)) or a is None:
        return a == b
    return a is b


class LoxFungsi:
    __slots__ = ("arity", "jumlah_upvalue", "nama", "kode",
                 "konstanta", "garis", "termarka")

    def __init__(self, nama=None):
        self.arity = 0
        self.jumlah_upvalue = 0
        self.nama = nama
        self.kode = []        # list[int] bytecode
        self.konstanta = []   # list nilai
        self.garis = []       # nomor baris per byte
        self.termarka = False


class LoxNatif:
    __slots__ = ("arity", "fn", "termarka")

    def __init__(self, arity, fn):
        self.arity = arity
        self.fn = fn
        self.termarka = False


class LoxUpvalue:
    __slots__ = ("lokasi", "tertutup", "berikutnya", "termarka")

    def __init__(self, lokasi):
        self.lokasi = lokasi      # indeks tumpukan (terbuka)
        self.tertutup = None      # nilai sesudah ditutup
        self.berikutnya = None    # rantai upvalue terbuka
        self.termarka = False


class LoxClosure:
    __slots__ = ("fungsi", "upvalues", "termarka")

    def __init__(self, fungsi):
        self.fungsi = fungsi
        self.upvalues = [None] * fungsi.jumlah_upvalue
        self.termarka = False


class LoxKelas:
    __slots__ = ("nama", "methods", "termarka")

    def __init__(self, nama):
        self.nama = nama
        self.methods = {}         # nama -> LoxClosure
        self.termarka = False


class LoxInstance:
    __slots__ = ("kelas", "fields", "termarka")

    def __init__(self, kelas):
        self.kelas = kelas
        self.fields = {}
        self.termarka = False


class LoxBoundMethod:
    __slots__ = ("penerima", "method", "termarka")

    def __init__(self, penerima, method):
        self.penerima = penerima
        self.method = method
        self.termarka = False


def stringkan(v):
    """stringify ala clox (printObject/printValue)."""
    if v is None:
        return "nil"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, float):
        return format_angka(v)
    if isinstance(v, str):
        return v
    if isinstance(v, LoxFungsi):
        return "<fn %s>" % (v.nama or "")
    if isinstance(v, LoxNatif):
        return "<native fn>"
    if isinstance(v, LoxClosure):
        return "<fn %s>" % (v.fungsi.nama or "")
    if isinstance(v, LoxKelas):
        return v.nama
    if isinstance(v, LoxInstance):
        return "%s instance" % v.kelas.nama
    if isinstance(v, LoxBoundMethod):
        return "<fn %s>" % (v.method.fungsi.nama or "")
    raise AssertionError("nilai tak dikenal: %r" % (v,))


def bagi_lox(a, b):
    """Pembagian IEEE 754 (C): x/0 = +-inf, 0/0 = NaN."""
    if b == 0.0:
        if a == 0.0 or math.isnan(a):
            return math.nan
        tanda = math.copysign(1.0, a) * math.copysign(1.0, b)
        return math.inf * tanda
    return a / b


# ----------------------------------------------------------------
# Opcode (urutan buku bab 14 dst)
# ----------------------------------------------------------------

(OP_CONSTANT, OP_NIL, OP_TRUE, OP_FALSE, OP_POP, OP_GET_LOCAL,
 OP_SET_LOCAL, OP_GET_GLOBAL, OP_DEFINE_GLOBAL, OP_SET_GLOBAL,
 OP_GET_UPVALUE, OP_SET_UPVALUE, OP_GET_PROPERTY,
 OP_SET_PROPERTY, OP_GET_SUPER, OP_EQUAL, OP_GREATER,
 OP_LESS, OP_ADD, OP_SUBTRACT, OP_MULTIPLY, OP_DIVIDE,
 OP_NOT, OP_NEGATE, OP_PRINT, OP_JUMP, OP_JUMP_IF_FALSE,
 OP_LOOP, OP_CALL, OP_INVOKE, OP_SUPER_INVOKE, OP_CLOSURE,
 OP_CLOSE_UPVALUE, OP_RETURN, OP_CLASS, OP_INHERIT,
 OP_METHOD) = range(37)

# ----------------------------------------------------------------
# GC: registry objek hidup (akar ditelusur VM)
# ----------------------------------------------------------------

_VM_AKTIF = None


def _daftar(obj):
    if _VM_AKTIF is not None:
        _VM_AKTIF.daftar_objek(obj)


# Daftarkan tiap objek heap saat lahir.
for _kelas in (LoxFungsi, LoxNatif, LoxUpvalue, LoxClosure,
               LoxKelas, LoxInstance, LoxBoundMethod):
    _init_asli = _kelas.__init__

    def _buat_init(fn):
        def __init__(self, *a, **k):
            fn(self, *a, **k)
            _daftar(self)
        return __init__

    _kelas.__init__ = _buat_init(_init_asli)
del _kelas, _init_asli, _buat_init


# ----------------------------------------------------------------
# Compiler
# ----------------------------------------------------------------

class Lokal:
    __slots__ = ("nama", "kedalaman", "tertangkap")

    def __init__(self, nama, kedalaman):
        self.nama = nama            # teks token
        self.kedalaman = kedalaman  # -1 = belum diinisialisasi
        self.tertangkap = False


class InfoUpvalue:
    __slots__ = ("indeks", "lokal")

    def __init__(self, indeks, lokal):
        self.indeks = indeks
        self.lokal = lokal


class KompilatorFungsi:
    def __init__(self, vm, enclosing, tipe, nama=None):
        self.vm = vm
        self.enclosing = enclosing
        self.tipe = tipe            # 'skrip'|'fungsi'|'method'|'init'
        self.fungsi = LoxFungsi(nama)
        self.lokals = []
        self.upvalues = []
        self.kedalaman = 0
        # Slot 0 dicadangkan: '' utk fungsi, 'this' utk method.
        lokal0 = Lokal("this" if tipe in ("method", "init")
                       else "", 0)
        self.lokals.append(lokal0)


class KompilatorKelas:
    def __init__(self, enclosing):
        self.enclosing = enclosing
        self.punya_super = False


class Pengurai:
    def __init__(self, sumber):
        self.pemindai = Pemindai(sumber)
        self.kini = None
        self.dulu = None
        self.ada_error = False
        self.mode_panik = False


class Kompilator:
    def __init__(self, vm, sumber):
        self.vm = vm
        self.p = Pengurai(sumber)
        self.kompilator = None      # KompilatorFungsi aktif
        self.kelas_kini = None      # KompilatorKelas aktif

    # -- utilitas error (format persis clox) --
    def _error_di(self, token, pesan):
        p = self.p
        if p.mode_panik:
            return
        p.mode_panik = True
        if token.tipe == T_EOF:
            tempat = " at end"
        elif token.tipe == T_ERROR:
            tempat = ""
        else:
            tempat = " at '%s'" % token.teks
        sys.stderr.write("[line %d] Error%s: %s\n"
                         % (token.baris, tempat, pesan))
        p.ada_error = True

    def error(self, pesan):
        self._error_di(self.p.dulu, pesan)

    def error_kini(self, pesan):
        self._error_di(self.p.kini, pesan)

    # -- aliran token --
    def maju(self):
        p = self.p
        p.dulu = p.kini
        while True:
            p.kini = p.pemindai.pindai_token()
            if p.kini.tipe != T_ERROR:
                break
            self.error_kini(p.kini.teks)

    def konsumsi(self, tipe, pesan):
        if self.p.kini.tipe == tipe:
            self.maju()
            return
        self.error_kini(pesan)

    def cek(self, tipe):
        return self.p.kini.tipe == tipe

    def cocok(self, tipe):
        if not self.cek(tipe):
            return False
        self.maju()
        return True

    # -- emit --
    def _chunk(self):
        return self.kompilator.fungsi

    def emit(self, byte):
        f = self._chunk()
        f.kode.append(byte)
        f.garis.append(self.p.dulu.baris)

    def emit2(self, b1, b2):
        self.emit(b1)
        self.emit(b2)

    def buat_konstanta(self, nilai):
        f = self._chunk()
        f.konstanta.append(nilai)
        indeks = len(f.konstanta) - 1
        if indeks > 255:
            self.error("Too many constants in one chunk.")
            return 0
        return indeks

    def emit_konstanta(self, nilai):
        self.emit2(OP_CONSTANT, self.buat_konstanta(nilai))

    def emit_kembali(self):
        if self.kompilator.tipe == "init":
            self.emit2(OP_GET_LOCAL, 0)
        else:
            self.emit(OP_NIL)
        self.emit(OP_RETURN)

    def emit_lompat(self, instruksi):
        self.emit(instruksi)
        self.emit(0xFF)
        self.emit(0xFF)
        return len(self._chunk().kode) - 2

    def tambal_lompat(self, offset):
        f = self._chunk()
        lompatan = len(f.kode) - offset - 2
        if lompatan > 0xFFFF:
            self.error("Too much code to jump over.")
        f.kode[offset] = (lompatan >> 8) & 0xFF
        f.kode[offset + 1] = lompatan & 0xFF

    def emit_putar(self, awal_putaran):
        self.emit(OP_LOOP)
        offset = len(self._chunk().kode) - awal_putaran + 2
        if offset > 0xFFFF:
            self.error("Loop body too large.")
        self.emit((offset >> 8) & 0xFF)
        self.emit(offset & 0xFF)

    # -- variabel & lingkup --
    def konstanta_ident(self, nama):
        return self.buat_konstanta(nama)

    def _sama_ident(self, a, b):
        return a == b

    def selesaikan_lokal(self, komp, nama):
        for i in range(len(komp.lokals) - 1, -1, -1):
            lokal = komp.lokals[i]
            if lokal.nama == nama:
                if lokal.kedalaman == -1:
                    self.error("Can't read local variable in "
                               "its own initializer.")
                return i
        return -1

    def tambah_upvalue(self, komp, indeks, lokal):
        for uv in komp.upvalues:
            if uv.indeks == indeks and uv.lokal == lokal:
                return komp.upvalues.index(uv)
        if len(komp.upvalues) == 256:
            self.error("Too many closure variables in function.")
            return 0
        komp.upvalues.append(InfoUpvalue(indeks, lokal))
        komp.fungsi.jumlah_upvalue += 1
        return len(komp.upvalues) - 1

    def selesaikan_upvalue(self, komp, nama):
        if komp.enclosing is None:
            return -1
        slot = self.selesaikan_lokal(komp.enclosing, nama)
        if slot != -1:
            komp.enclosing.lokals[slot].tertangkap = True
            return self.tambah_upvalue(komp, slot, True)
        uv = self.selesaikan_upvalue(komp.enclosing, nama)
        if uv != -1:
            return self.tambah_upvalue(komp, uv, False)
        return -1

    def tambah_lokal(self, nama):
        komp = self.kompilator
        if len(komp.lokals) == 256:
            self.error("Too many local variables in function.")
            return
        komp.lokals.append(Lokal(nama, -1))

    def deklarasi_variabel(self):
        komp = self.kompilator
        if komp.kedalaman == 0:
            return
        nama = self.p.dulu.teks
        for i in range(len(komp.lokals) - 1, -1, -1):
            lokal = komp.lokals[i]
            if lokal.kedalaman != -1 \
                    and lokal.kedalaman < komp.kedalaman:
                break
            if lokal.nama == nama:
                self.error("Already a variable with this name "
                           "in this scope.")
        self.tambah_lokal(nama)

    def urai_variabel(self, pesan):
        self.konsumsi(T_IDENTIFIER, pesan)
        self.deklarasi_variabel()
        if self.kompilator.kedalaman > 0:
            return 0
        return self.konstanta_ident(self.p.dulu.teks)

    def tandai_inisialisasi(self):
        komp = self.kompilator
        if komp.kedalaman == 0:
            return
        komp.lokals[-1].kedalaman = komp.kedalaman

    def definisi_variabel(self, global_idx):
        if self.kompilator.kedalaman > 0:
            self.tandai_inisialisasi()
            return
        self.emit2(OP_DEFINE_GLOBAL, global_idx)

    def daftar_argumen(self):
        jumlah = 0
        if not self.cek(T_RIGHT_PAREN):
            while True:
                self.ekspresi()
                if jumlah == 255:
                    self.error("Can't have more than 255 "
                               "arguments.")
                jumlah += 1
                if not self.cocok(T_COMMA):
                    break
        self.konsumsi(T_RIGHT_PAREN, "Expect ')' after arguments.")
        return jumlah

    def mulai_lingkup(self):
        self.kompilator.kedalaman += 1

    def akhiri_lingkup(self):
        komp = self.kompilator
        komp.kedalaman -= 1
        while komp.lokals \
                and komp.lokals[-1].kedalaman > komp.kedalaman:
            if komp.lokals[-1].tertangkap:
                self.emit(OP_CLOSE_UPVALUE)
            else:
                self.emit(OP_POP)
            komp.lokals.pop()

    def variabel_bernama(self, token, bisa_beri):
        komp = self.kompilator
        slot = self.selesaikan_lokal(komp, token.teks)
        if slot != -1:
            get_op, set_op = OP_GET_LOCAL, OP_SET_LOCAL
            arg = slot
        else:
            uv = self.selesaikan_upvalue(komp, token.teks)
            if uv != -1:
                get_op, set_op = OP_GET_UPVALUE, OP_SET_UPVALUE
                arg = uv
            else:
                get_op, set_op = OP_GET_GLOBAL, OP_SET_GLOBAL
                arg = self.konstanta_ident(token.teks)
        if bisa_beri and self.cocok(T_EQUAL):
            self.ekspresi()
            self.emit2(set_op, arg)
        else:
            self.emit2(get_op, arg)


    # -- aturan Pratt --
    # presedens: NONE 0, ASSIGNMENT 1, OR 2, AND 3, EQUALITY 4,
    # COMPARISON 5, TERM 6, FACTOR 7, UNARY 8, CALL 9, PRIMARY 10
    def urai_presedens(self, presedens):
        self.maju()
        tipe = self.p.dulu.tipe
        aturan = self._aturan(tipe)
        if aturan[0] is None:
            self.error("Expect expression.")
            return
        bisa_beri = presedens <= 1
        aturan[0](bisa_beri)
        while presedens <= self._aturan(self.p.kini.tipe)[2]:
            self.maju()
            infix = self._aturan(self.p.dulu.tipe)[1]
            infix(bisa_beri)
        if bisa_beri and self.cocok(T_EQUAL):
            self.error("Invalid assignment target.")

    def ekspresi(self):
        self.urai_presedens(1)

    def _aturan(self, tipe):
        # (prefix, infix, presedens infix)
        T = TOKEN
        tabel = {
            T_LEFT_PAREN: (self.kurung, self.panggil, 9),
            T_DOT: (None, self.titik, 9),
            T_MINUS: (self.unary, self.biner, 6),
            T_PLUS: (None, self.biner, 6),
            T_SLASH: (None, self.biner, 7),
            T_STAR: (None, self.biner, 7),
            T_BANG: (self.unary, None, 0),
            T_BANG_EQUAL: (None, self.biner, 4),
            T_EQUAL_EQUAL: (None, self.biner, 4),
            T_GREATER: (None, self.biner, 5),
            T_GREATER_EQUAL: (None, self.biner, 5),
            T_LESS: (None, self.biner, 5),
            T_LESS_EQUAL: (None, self.biner, 5),
            T_IDENTIFIER: (self.variabel, None, 0),
            T_STRING: (self.string, None, 0),
            T_NUMBER: (self.angka, None, 0),
            T_AND: (None, self.dan_, 3),
            T_OR: (None, self.atau_, 2),
            T_FALSE: (self.literal, None, 0),
            T_NIL: (self.literal, None, 0),
            T_TRUE: (self.literal, None, 0),
            T_SUPER: (self.super_, None, 0),
            T_THIS: (self.ini_, None, 0),
        }
        return tabel.get(tipe, (None, None, 0))

    # -- aturan awalan/sisipan --
    def angka(self, bisa_beri):
        self.emit_konstanta(float(self.p.dulu.teks))

    def string(self, bisa_beri):
        self.emit_konstanta(self.p.dulu.teks[1:-1])

    def literal(self, bisa_beri):
        tipe = self.p.dulu.tipe
        if tipe == T_FALSE:
            self.emit(OP_FALSE)
        elif tipe == T_NIL:
            self.emit(OP_NIL)
        elif tipe == T_TRUE:
            self.emit(OP_TRUE)

    def kurung(self, bisa_beri):
        self.ekspresi()
        self.konsumsi(T_RIGHT_PAREN, "Expect ')' after expression.")

    def unary(self, bisa_beri):
        tipe = self.p.dulu.tipe
        self.urai_presedens(8)
        if tipe == T_BANG:
            self.emit(OP_NOT)
        elif tipe == T_MINUS:
            self.emit(OP_NEGATE)

    def biner(self, bisa_beri):
        tipe = self.p.dulu.tipe
        pres = self._aturan(tipe)[2]
        self.urai_presedens(pres + 1)
        if tipe == T_BANG_EQUAL:
            self.emit2(OP_EQUAL, OP_NOT)
        elif tipe == T_EQUAL_EQUAL:
            self.emit(OP_EQUAL)
        elif tipe == T_GREATER:
            self.emit(OP_GREATER)
        elif tipe == T_GREATER_EQUAL:
            self.emit2(OP_LESS, OP_NOT)
        elif tipe == T_LESS:
            self.emit(OP_LESS)
        elif tipe == T_LESS_EQUAL:
            self.emit2(OP_GREATER, OP_NOT)
        elif tipe == T_PLUS:
            self.emit(OP_ADD)
        elif tipe == T_MINUS:
            self.emit(OP_SUBTRACT)
        elif tipe == T_STAR:
            self.emit(OP_MULTIPLY)
        elif tipe == T_SLASH:
            self.emit(OP_DIVIDE)

    def variabel(self, bisa_beri):
        self.variabel_bernama(self.p.dulu, bisa_beri)

    def ini_(self, bisa_beri):
        if self.kelas_kini is None:
            self.error("Can't use 'this' outside of a class.")
            return
        self.variabel(False)

    def super_(self, bisa_beri):
        if self.kelas_kini is None:
            self.error("Can't use 'super' outside of a class.")
        elif not self.kelas_kini.punya_super:
            self.error("Can't use 'super' in a class with "
                       "no superclass.")
        self.konsumsi(T_DOT, "Expect '.' after 'super'.")
        self.konsumsi(T_IDENTIFIER,
                      "Expect superclass method name.")
        nama = self.konstanta_ident(self.p.dulu.teks)
        self.variabel_bernama(Token(T_IDENTIFIER, "this", 0), False)
        if self.cocok(T_LEFT_PAREN):
            jumlah = self.daftar_argumen()
            self.variabel_bernama(Token(T_IDENTIFIER, "super", 0),
                                  False)
            self.emit2(OP_SUPER_INVOKE, nama)
            self.emit(jumlah)
        else:
            self.variabel_bernama(Token(T_IDENTIFIER, "super", 0),
                                  False)
            self.emit2(OP_GET_SUPER, nama)

    def titik(self, bisa_beri):
        self.konsumsi(T_IDENTIFIER,
                      "Expect property name after '.'.")
        nama = self.konstanta_ident(self.p.dulu.teks)
        if bisa_beri and self.cocok(T_EQUAL):
            self.ekspresi()
            self.emit2(OP_SET_PROPERTY, nama)
        elif self.cocok(T_LEFT_PAREN):
            jumlah = self.daftar_argumen()
            self.emit2(OP_INVOKE, nama)
            self.emit(jumlah)
        else:
            self.emit2(OP_GET_PROPERTY, nama)

    def panggil(self, bisa_beri):
        jumlah = self.daftar_argumen()
        self.emit2(OP_CALL, jumlah)

    def dan_(self, bisa_beri):
        lompat = self.emit_lompat(OP_JUMP_IF_FALSE)
        self.emit(OP_POP)
        self.urai_presedens(3)
        self.tambal_lompat(lompat)

    def atau_(self, bisa_beri):
        lompat_lain = self.emit_lompat(OP_JUMP_IF_FALSE)
        lompat_akhir = self.emit_lompat(OP_JUMP)
        self.tambal_lompat(lompat_lain)
        self.emit(OP_POP)
        self.urai_presedens(2)
        self.tambal_lompat(lompat_akhir)

    # -- statement --
    def blok(self):
        while not self.cek(T_RIGHT_BRACE) \
                and not self.cek(T_EOF):
            self.deklarasi()
        self.konsumsi(T_RIGHT_BRACE, "Expect '}' after block.")

    def fungsi(self, tipe):
        komp = KompilatorFungsi(self.vm, self.kompilator, tipe,
                                self.p.dulu.teks)
        induk = self.kompilator
        self.kompilator = komp
        self.mulai_lingkup()
        self.konsumsi(T_LEFT_PAREN,
                      "Expect '(' after function name.")
        if not self.cek(T_RIGHT_PAREN):
            while True:
                komp.fungsi.arity += 1
                if komp.fungsi.arity > 255:
                    self.error_kini("Can't have more than 255 "
                                    "parameters.")
                konst = self.urai_variabel(
                    "Expect parameter name.")
                self.definisi_variabel(konst)
                if not self.cocok(T_COMMA):
                    break
        self.konsumsi(T_RIGHT_PAREN,
                      "Expect ')' after parameters.")
        self.konsumsi(T_LEFT_BRACE,
                      "Expect '{' before function body.")
        self.blok()
        # endCompiler ala buku: emitReturn (tanpa
        # akhiri_lingkup; OP_RETURN menutup upvalue frame).
        self.emit_kembali()
        fungsi_jadi = komp.fungsi
        self.kompilator = induk
        if self.p.ada_error:
            return
        self.emit2(OP_CLOSURE, self.buat_konstanta(fungsi_jadi))
        for uv in komp.upvalues:
            self.emit(1 if uv.lokal else 0)
            self.emit(uv.indeks)

    def method(self):
        self.konsumsi(T_IDENTIFIER, "Expect method name.")
        nama_teks = self.p.dulu.teks
        konst = self.konstanta_ident(nama_teks)
        tipe = "init" if nama_teks == "init" else "method"
        self.fungsi(tipe)
        self.emit2(OP_METHOD, konst)

    def deklarasi_kelas(self):
        self.konsumsi(T_IDENTIFIER, "Expect class name.")
        token_nama = self.p.dulu
        konst_nama = self.konstanta_ident(token_nama.teks)
        self.deklarasi_variabel()
        self.emit2(OP_CLASS, konst_nama)
        self.definisi_variabel(konst_nama)
        komp_kelas = KompilatorKelas(self.kelas_kini)
        self.kelas_kini = komp_kelas
        if self.cocok(T_LESS):
            self.konsumsi(T_IDENTIFIER, "Expect superclass name.")
            self.variabel(False)
            if self.p.dulu.teks == token_nama.teks:
                self.error("A class can't inherit from itself.")
            self.mulai_lingkup()
            self.tambah_lokal("super")
            self.definisi_variabel(0)
            self.variabel_bernama(token_nama, False)
            self.emit(OP_INHERIT)
            komp_kelas.punya_super = True
        self.variabel_bernama(token_nama, False)
        self.konsumsi(T_LEFT_BRACE,
                      "Expect '{' before class body.")
        while not self.cek(T_RIGHT_BRACE) \
                and not self.cek(T_EOF):
            self.method()
        self.konsumsi(T_RIGHT_BRACE,
                      "Expect '}' after class body.")
        self.emit(OP_POP)
        if komp_kelas.punya_super:
            self.akhiri_lingkup()
        self.kelas_kini = komp_kelas.enclosing

    def deklarasi_fungsi(self):
        global_idx = self.urai_variabel("Expect function name.")
        self.tandai_inisialisasi()
        self.fungsi("fungsi")
        self.definisi_variabel(global_idx)

    def deklarasi_var(self):
        global_idx = self.urai_variabel("Expect variable name.")
        if self.cocok(T_EQUAL):
            self.ekspresi()
        else:
            self.emit(OP_NIL)
        self.konsumsi(T_SEMICOLON,
                      "Expect ';' after variable declaration.")
        self.definisi_variabel(global_idx)

    def stmt_ekspresi(self):
        self.ekspresi()
        self.konsumsi(T_SEMICOLON, "Expect ';' after expression.")
        self.emit(OP_POP)

    def stmt_cetak(self):
        self.ekspresi()
        self.konsumsi(T_SEMICOLON, "Expect ';' after value.")
        self.emit(OP_PRINT)

    def stmt_kembali(self):
        if self.kompilator.tipe == "skrip":
            self.error("Can't return from top-level code.")
        if self.cocok(T_SEMICOLON):
            self.emit_kembali()
        else:
            if self.kompilator.tipe == "init":
                self.error("Can't return a value from an "
                           "initializer.")
            self.ekspresi()
            self.konsumsi(T_SEMICOLON,
                          "Expect ';' after return value.")
            self.emit(OP_RETURN)

    def stmt_jika(self):
        self.konsumsi(T_LEFT_PAREN, "Expect '(' after 'if'.")
        self.ekspresi()
        self.konsumsi(T_RIGHT_PAREN, "Expect ')' after condition.")
        lompat_then = self.emit_lompat(OP_JUMP_IF_FALSE)
        self.emit(OP_POP)
        self.statement()
        lompat_else = self.emit_lompat(OP_JUMP)
        self.tambal_lompat(lompat_then)
        self.emit(OP_POP)
        if self.cocok(T_ELSE):
            self.statement()
        self.tambal_lompat(lompat_else)

    def stmt_selama(self):
        awal = len(self._chunk().kode)
        self.konsumsi(T_LEFT_PAREN, "Expect '(' after 'while'.")
        self.ekspresi()
        self.konsumsi(T_RIGHT_PAREN, "Expect ')' after condition.")
        lompat_keluar = self.emit_lompat(OP_JUMP_IF_FALSE)
        self.emit(OP_POP)
        self.statement()
        self.emit_putar(awal)
        self.tambal_lompat(lompat_keluar)
        self.emit(OP_POP)

    def stmt_untuk(self):
        self.mulai_lingkup()
        self.konsumsi(T_LEFT_PAREN, "Expect '(' after 'for'.")
        if self.cocok(T_SEMICOLON):
            pass
        elif self.cocok(T_VAR):
            self.deklarasi_var()
        else:
            self.stmt_ekspresi()
        awal = len(self._chunk().kode)
        lompat_keluar = None
        if not self.cocok(T_SEMICOLON):
            self.ekspresi()
            self.konsumsi(T_SEMICOLON,
                          "Expect ';' after loop condition.")
            lompat_keluar = self.emit_lompat(OP_JUMP_IF_FALSE)
            self.emit(OP_POP)
        if not self.cocok(T_RIGHT_PAREN):
            lompat_badan = self.emit_lompat(OP_JUMP)
            awal_inkremen = len(self._chunk().kode)
            self.ekspresi()
            self.emit(OP_POP)
            self.konsumsi(T_RIGHT_PAREN,
                          "Expect ')' after for clauses.")
            self.emit_putar(awal)
            awal = awal_inkremen
            self.tambal_lompat(lompat_badan)
        self.statement()
        self.emit_putar(awal)
        if lompat_keluar is not None:
            self.tambal_lompat(lompat_keluar)
            self.emit(OP_POP)
        self.akhiri_lingkup()

    def statement(self):
        if self.cocok(T_PRINT):
            self.stmt_cetak()
        elif self.cocok(T_FOR):
            self.stmt_untuk()
        elif self.cocok(T_IF):
            self.stmt_jika()
        elif self.cocok(T_RETURN):
            self.stmt_kembali()
        elif self.cocok(T_WHILE):
            self.stmt_selama()
        elif self.cocok(T_LEFT_BRACE):
            self.mulai_lingkup()
            self.blok()
            self.akhiri_lingkup()
        else:
            self.stmt_ekspresi()

    def sinkronkan(self):
        p = self.p
        p.mode_panik = False
        while p.kini.tipe != T_EOF:
            if p.dulu is not None and p.dulu.tipe == T_SEMICOLON:
                return
            if p.kini.tipe in (T_CLASS, T_FUN, T_VAR, T_FOR,
                               T_IF, T_WHILE, T_PRINT, T_RETURN):
                return
            self.maju()

    def deklarasi(self):
        if self.cocok(T_CLASS):
            self.deklarasi_kelas()
        elif self.cocok(T_FUN):
            self.deklarasi_fungsi()
        elif self.cocok(T_VAR):
            self.deklarasi_var()
        else:
            self.statement()
        if self.p.mode_panik:
            self.sinkronkan()


def kompilasi(vm, sumber):
    """Kompilasi sumber -> LoxFungsi skrip, atau None bila error."""
    k = Kompilator(vm, sumber)
    k.kompilator = KompilatorFungsi(vm, None, "skrip")
    k.maju()
    while not k.cocok(T_EOF):
        k.deklarasi()
    k.emit_kembali()
    if k.p.ada_error:
        return None
    return k.kompilator.fungsi


# ----------------------------------------------------------------
# VM
# ----------------------------------------------------------------

class KesalahanRuntime(Exception):
    pass


class Frame:
    __slots__ = ("closure", "ip", "slot0", "baris_aktif")

    def __init__(self, closure, slot0):
        self.closure = closure
        self.ip = 0
        self.slot0 = slot0          # indeks tumpukan slot 0
        self.baris_aktif = 0


class VM:
    MAKS_FRAME = 64

    def __init__(self):
        self.tumpukan = []
        self.frames = []
        self.globals = {}
        self.upvalue_terbuka = None
        self.objek = set()          # registry GC
        self.gc_berikut = 1024
        self.stres_gc = bool(os.environ.get("LOXKU_STRES_GC"))
        self.nama_init = "init"

    # -- GC --
    def daftar_objek(self, obj):
        self.objek.add(obj)
        if self.stres_gc:
            self.kumpulkan()
        elif len(self.objek) > self.gc_berikut:
            self.kumpulkan()

    def _tandai_nilai(self, v, antre):
        if isinstance(v, (LoxFungsi, LoxNatif, LoxUpvalue,
                          LoxClosure, LoxKelas, LoxInstance,
                          LoxBoundMethod)) and not v.termarka:
            v.termarka = True
            antre.append(v)

    def kumpulkan(self):
        antre = []
        for v in self.tumpukan:
            self._tandai_nilai(v, antre)
        for fr in self.frames:
            self._tandai_nilai(fr.closure, antre)
        for v in self.globals.values():
            self._tandai_nilai(v, antre)
        uv = self.upvalue_terbuka
        while uv is not None:
            self._tandai_nilai(uv, antre)
            uv = uv.berikutnya
        while antre:
            obj = antre.pop()
            if isinstance(obj, LoxClosure):
                self._tandai_nilai(obj.fungsi, antre)
                for u in obj.upvalues:
                    self._tandai_nilai(u, antre)
            elif isinstance(obj, LoxFungsi):
                for k in obj.konstanta:
                    self._tandai_nilai(k, antre)
            elif isinstance(obj, LoxKelas):
                for m in obj.methods.values():
                    self._tandai_nilai(m, antre)
            elif isinstance(obj, LoxInstance):
                self._tandai_nilai(obj.kelas, antre)
                for v in obj.fields.values():
                    self._tandai_nilai(v, antre)
            elif isinstance(obj, LoxBoundMethod):
                self._tandai_nilai(obj.penerima, antre)
                self._tandai_nilai(obj.method, antre)
            elif isinstance(obj, LoxUpvalue):
                if obj.tertutup is not None:
                    self._tandai_nilai(obj.tertutup, antre)
        hidup = set()
        for obj in self.objek:
            if obj.termarka:
                obj.termarka = False
                hidup.add(obj)
        self.objek = hidup
        self.gc_berikut = max(1024, len(hidup) * 2)

    # -- utilitas tumpukan --
    def dorong(self, v):
        self.tumpukan.append(v)

    def ambil(self):
        return self.tumpukan.pop()

    def intip(self, jarak):
        return self.tumpukan[-1 - jarak]

    def _salah(self, pesan):
        raise KesalahanRuntime(pesan)

    # -- panggilan --
    def panggil_fungsi(self, closure, jumlah_arg):
        if jumlah_arg != closure.fungsi.arity:
            self._salah("Expected %d arguments but got %d."
                        % (closure.fungsi.arity, jumlah_arg))
        if len(self.frames) == self.MAKS_FRAME:
            self._salah("Stack overflow.")
        slot0 = len(self.tumpukan) - jumlah_arg - 1
        self.frames.append(Frame(closure, slot0))
        return True

    def panggil_nilai(self, callee, jumlah_arg):
        if isinstance(callee, LoxClosure):
            return self.panggil_fungsi(callee, jumlah_arg)
        if isinstance(callee, LoxBoundMethod):
            self.tumpukan[-jumlah_arg - 1] = callee.penerima
            return self.panggil_fungsi(callee.method, jumlah_arg)
        if isinstance(callee, LoxKelas):
            inst = LoxInstance(callee)
            self.tumpukan[-jumlah_arg - 1] = inst
            init = callee.methods.get(self.nama_init)
            if init is not None:
                return self.panggil_fungsi(init, jumlah_arg)
            if jumlah_arg != 0:
                self._salah("Expected 0 arguments but got %d."
                            % jumlah_arg)
            return True
        if isinstance(callee, LoxNatif):
            bawah = len(self.tumpukan) - jumlah_arg
            hasil = callee.fn(self.tumpukan[bawah:])
            del self.tumpukan[bawah - 1:]
            self.dorong(hasil)
            return True
        self._salah("Can only call functions and classes.")

    def panggil_dari_kelas(self, kelas, nama, jumlah_arg):
        method = kelas.methods.get(nama)
        if method is None:
            self._salah("Undefined property '%s'." % nama)
        return self.panggil_fungsi(method, jumlah_arg)

    def invoke(self, nama, jumlah_arg):
        penerima = self.intip(jumlah_arg)
        if not isinstance(penerima, LoxInstance):
            self._salah("Only instances have methods.")
        if nama in penerima.fields:
            return self.panggil_nilai(penerima.fields[nama],
                                      jumlah_arg)
        return self.panggil_dari_kelas(penerima.kelas, nama,
                                       jumlah_arg)

    def ikat_method(self, kelas, nama):
        method = kelas.methods.get(nama)
        if method is None:
            self._salah("Undefined property '%s'." % nama)
        terikat = LoxBoundMethod(self.intip(0), method)
        self.ambil()
        self.dorong(terikat)
        return True

    # -- upvalue --
    def tangkap_upvalue(self, lokasi):
        uv = self.upvalue_terbuka
        sebelumnya = None
        while uv is not None and uv.lokasi > lokasi:
            sebelumnya = uv
            uv = uv.berikutnya
        if uv is not None and uv.lokasi == lokasi:
            return uv
        baru = LoxUpvalue(lokasi)
        baru.berikutnya = uv
        if sebelumnya is None:
            self.upvalue_terbuka = baru
        else:
            sebelumnya.berikutnya = baru
        return baru

    def tutup_upvalues(self, lokasi_terakhir):
        uv = self.upvalue_terbuka
        while uv is not None and uv.lokasi >= lokasi_terakhir:
            uv.tertutup = self.tumpukan[uv.lokasi]
            uv.lokasi = -1  # tertutup: nilai di .tertutup
            uv = uv.berikutnya
        self.upvalue_terbuka = uv

    def _baca_upvalue(self, uv):
        if uv.lokasi >= 0:
            return self.tumpukan[uv.lokasi]
        return uv.tertutup

    def _tulis_upvalue(self, uv, nilai):
        if uv.lokasi >= 0:
            self.tumpukan[uv.lokasi] = nilai
        else:
            uv.tertutup = nilai

    # -- eksekusi --
    def jalankan(self):
        frame = self.frames[-1]
        keluar = sys.stdout
        while True:
            fungsi = frame.closure.fungsi
            kode = fungsi.kode
            if frame.ip >= len(kode):
                return  # tak tercapai pada program sah
            op = kode[frame.ip]
            frame.baris_aktif = fungsi.garis[frame.ip]
            frame.ip += 1
            if op == OP_CONSTANT:
                frame.ip += 1
                self.dorong(fungsi.konstanta[kode[frame.ip - 1]])
            elif op == OP_NIL:
                self.dorong(None)
            elif op == OP_TRUE:
                self.dorong(True)
            elif op == OP_FALSE:
                self.dorong(False)
            elif op == OP_POP:
                self.ambil()
            elif op == OP_GET_LOCAL:
                frame.ip += 1
                self.dorong(
                    self.tumpukan[frame.slot0 + kode[frame.ip - 1]])
            elif op == OP_SET_LOCAL:
                frame.ip += 1
                self.tumpukan[frame.slot0 + kode[frame.ip - 1]] = \
                    self.intip(0)
            elif op == OP_GET_GLOBAL:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                if nama not in self.globals:
                    self._salah("Undefined variable '%s'." % nama)
                self.dorong(self.globals[nama])
            elif op == OP_DEFINE_GLOBAL:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                self.globals[nama] = self.intip(0)
                self.ambil()
            elif op == OP_SET_GLOBAL:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                if nama not in self.globals:
                    self._salah("Undefined variable '%s'." % nama)
                self.globals[nama] = self.intip(0)
            elif op == OP_GET_UPVALUE:
                frame.ip += 1
                uv = frame.closure.upvalues[kode[frame.ip - 1]]
                self.dorong(self._baca_upvalue(uv))
            elif op == OP_SET_UPVALUE:
                frame.ip += 1
                uv = frame.closure.upvalues[kode[frame.ip - 1]]
                self._tulis_upvalue(uv, self.intip(0))
            elif op == OP_GET_PROPERTY:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                obj = self.intip(0)
                if not isinstance(obj, LoxInstance):
                    self._salah("Only instances have properties.")
                if nama in obj.fields:
                    nilai = obj.fields[nama]
                    self.ambil()
                    self.dorong(nilai)
                else:
                    self.ikat_method(obj.kelas, nama)
            elif op == OP_SET_PROPERTY:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                obj = self.intip(1)
                if not isinstance(obj, LoxInstance):
                    self._salah("Only instances have fields.")
                nilai = self.ambil()
                obj.fields[nama] = nilai
                self.ambil()
                self.dorong(nilai)
            elif op == OP_GET_SUPER:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                superkelas = self.ambil()
                self.ikat_method(superkelas, nama)
            elif op == OP_EQUAL:
                b = self.ambil()
                a = self.ambil()
                self.dorong(nilai_sama(a, b))
            elif op == OP_GREATER or op == OP_LESS:
                b = self.intip(0)
                a = self.intip(1)
                if not (isinstance(a, float)
                        and isinstance(b, float)):
                    self._salah("Operands must be numbers.")
                self.ambil()
                self.ambil()
                self.dorong(a > b if op == OP_GREATER else a < b)
            elif op == OP_ADD:
                b = self.intip(0)
                a = self.intip(1)
                if isinstance(a, float) and isinstance(b, float):
                    self.ambil()
                    self.ambil()
                    self.dorong(a + b)
                elif isinstance(a, str) and isinstance(b, str):
                    self.ambil()
                    self.ambil()
                    self.dorong(a + b)
                else:
                    self._salah("Operands must be two numbers "
                                "or two strings.")
            elif op in (OP_SUBTRACT, OP_MULTIPLY, OP_DIVIDE):
                b = self.intip(0)
                a = self.intip(1)
                if not (isinstance(a, float)
                        and isinstance(b, float)):
                    self._salah("Operands must be numbers.")
                self.ambil()
                self.ambil()
                if op == OP_SUBTRACT:
                    self.dorong(a - b)
                elif op == OP_MULTIPLY:
                    self.dorong(a * b)
                else:
                    self.dorong(bagi_lox(a, b))
            elif op == OP_NOT:
                self.dorong(salahi(self.ambil()))
            elif op == OP_NEGATE:
                v = self.intip(0)
                if not isinstance(v, float):
                    self._salah("Operand must be a number.")
                self.tumpukan[-1] = -v
            elif op == OP_PRINT:
                keluar.write(stringkan(self.ambil()) + "\n")
            elif op == OP_JUMP:
                offset = (kode[frame.ip] << 8) | kode[frame.ip + 1]
                frame.ip += 2 + offset
            elif op == OP_JUMP_IF_FALSE:
                offset = (kode[frame.ip] << 8) | kode[frame.ip + 1]
                frame.ip += 2
                if salahi(self.intip(0)):
                    frame.ip += offset
            elif op == OP_LOOP:
                offset = (kode[frame.ip] << 8) | kode[frame.ip + 1]
                frame.ip += 2 - offset
            elif op == OP_CALL:
                frame.ip += 1
                jumlah = kode[frame.ip - 1]
                callee = self.intip(jumlah)
                self.panggil_nilai(callee, jumlah)
                frame = self.frames[-1]
            elif op == OP_INVOKE:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                frame.ip += 1
                jumlah = kode[frame.ip - 1]
                self.invoke(nama, jumlah)
                frame = self.frames[-1]
            elif op == OP_SUPER_INVOKE:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                frame.ip += 1
                jumlah = kode[frame.ip - 1]
                superkelas = self.ambil()
                self.panggil_dari_kelas(superkelas, nama, jumlah)
                frame = self.frames[-1]
            elif op == OP_CLOSURE:
                frame.ip += 1
                fn = fungsi.konstanta[kode[frame.ip - 1]]
                closure = LoxClosure(fn)
                for i in range(fn.jumlah_upvalue):
                    lokal = kode[frame.ip]
                    indeks = kode[frame.ip + 1]
                    frame.ip += 2
                    if lokal:
                        closure.upvalues[i] = self.tangkap_upvalue(
                            frame.slot0 + indeks)
                    else:
                        closure.upvalues[i] = \
                            frame.closure.upvalues[indeks]
                self.dorong(closure)
            elif op == OP_CLOSE_UPVALUE:
                self.tutup_upvalues(len(self.tumpukan) - 1)
                self.ambil()
            elif op == OP_RETURN:
                hasil = self.ambil()
                self.tutup_upvalues(frame.slot0)
                self.frames.pop()
                if not self.frames:
                    self.ambil()
                    return
                del self.tumpukan[frame.slot0:]
                self.dorong(hasil)
                frame = self.frames[-1]
            elif op == OP_CLASS:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                self.dorong(LoxKelas(nama))
            elif op == OP_INHERIT:
                superkelas = self.intip(1)
                if not isinstance(superkelas, LoxKelas):
                    self._salah("Superclass must be a class.")
                subkelas = self.intip(0)
                for nama_m, m in superkelas.methods.items():
                    subkelas.methods[nama_m] = m
                self.ambil()  # buang subkelas; super tetap
            elif op == OP_METHOD:
                frame.ip += 1
                nama = fungsi.konstanta[kode[frame.ip - 1]]
                method = self.ambil()
                self.intip(0).methods[nama] = method
            else:
                raise AssertionError("opcode asing %d" % op)

    def laporkan_runtime(self, pesan):
        sys.stderr.write(pesan + "\n")
        for fr in reversed(self.frames):
            nama = fr.closure.fungsi.nama
            if nama is None:
                sys.stderr.write("[line %d] in script\n"
                                 % fr.baris_aktif)
            else:
                sys.stderr.write("[line %d] in %s()\n"
                                 % (fr.baris_aktif, nama))

    def tafsirkan(self, sumber):
        global _VM_AKTIF
        _VM_AKTIF = self
        self.globals["clock"] = LoxNatif(
            0, lambda args: float(time.process_time()))
        fungsi = kompilasi(self, sumber)
        if fungsi is None:
            return 65
        closure = LoxClosure(fungsi)
        self.dorong(closure)
        try:
            self.panggil_fungsi(closure, 0)
            self.jalankan()
        except KesalahanRuntime as e:
            self.laporkan_runtime(str(e))
            return 70
        return 0


def utama(argv):
    if len(argv) == 1:
        # REPL sederhana (di luar cakupan suite uji).
        vm = VM()
        global _VM_AKTIF
        _VM_AKTIF = vm
        vm.globals["clock"] = LoxNatif(
            0, lambda args: float(time.process_time()))
        while True:
            try:
                baris = input("> ")
            except EOFError:
                sys.stdout.write("\n")
                return 0
            fungsi = kompilasi(vm, baris)
            if fungsi is None:
                continue
            closure = LoxClosure(fungsi)
            vm.tumpukan.clear()
            vm.frames.clear()
            vm.dorong(closure)
            try:
                vm.panggil_fungsi(closure, 0)
                vm.jalankan()
            except KesalahanRuntime as e:
                vm.laporkan_runtime(str(e))
    elif len(argv) == 2:
        with open(argv[1], "r", encoding="utf-8") as f:
            sumber = f.read()
        vm = VM()
        return vm.tafsirkan(sumber)
    else:
        sys.stderr.write("Usage: loxku [path]\n")
        return 64
    return 0


if __name__ == "__main__":
    sys.exit(utama(sys.argv))
