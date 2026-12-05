"""Harness suite uji resmi Crafting Interpreters (suite
"clox"), port setia aturan tool/bin/test.dart repo resmi:
regex ekspektasi sama, kode keluar 65/70/0, validasi
baris jejak runtime error, benchmark/scanning/expressions
di-skip sesuai definisi suite clox.

Pakai: python3 uji_suite.py [awalan-folder ...]
Tanpa argumen = seluruh korpus 246 berkas.
"""
import os
import re
import subprocess
import sys

DI_SINI = os.path.dirname(os.path.abspath(__file__))
DIR_UJI = os.path.join(DI_SINI, "..", "clox-ref", "repo", "test")
LOXKU = os.path.join(DI_SINI, "loxku.py")

RE_OUTPUT = re.compile(r"// expect: ?(.*)")
RE_ERROR = re.compile(r"// (Error.*)")
RE_ERROR_LINE = re.compile(r"// \[((java|c) )?line (\d+)\] (Error.*)")
RE_RUNTIME = re.compile(r"// expect runtime error: (.+)")
RE_SYNTAX = re.compile(r"\[.*line (\d+)\] (Error.+)")
RE_STACK = re.compile(r"\[line (\d+)\]")
RE_NONTEST = re.compile(r"// nontest")

SKIP_AWALAN = ("benchmark/", "scanning/", "expressions/")


class Hasil:
    def __init__(self):
        self.lulus = 0
        self.gagal = 0
        self.dilewati = 0
        self.ekspektasi = 0
        self.rincian_gagal = []


def urai_ekspektasi(path):
    """-> (outputs, errors:set, runtime:(baris, pesan)|None,
    kode_keluar, nontest)"""
    outputs = []
    errors = set()
    runtime = None
    kode = 0
    ekspektasi = 0
    with open(path, encoding="utf-8") as f:
        baris_baris = f.read().splitlines()
    for i, baris in enumerate(baris_baris, 1):
        if RE_NONTEST.search(baris):
            return None
        m = RE_OUTPUT.search(baris)
        if m:
            outputs.append(m.group(1))
            ekspektasi += 1
            continue
        m = RE_ERROR.search(baris)
        if m:
            errors.add("[%d] %s" % (i, m.group(1)))
            kode = 65
            ekspektasi += 1
            continue
        m = RE_ERROR_LINE.search(baris)
        if m:
            bahasa = m.group(2)
            if bahasa is None or bahasa == "c":
                errors.add("[%s] %s" % (m.group(3), m.group(4)))
                kode = 65
                ekspektasi += 1
            continue
        m = RE_RUNTIME.search(baris)
        if m:
            runtime = (i, m.group(1))
            kode = 70
            ekspektasi += 1
    return outputs, errors, runtime, kode, ekspektasi


def uji_berkas(path_rel, env_tambahan=None):
    """-> (status, pesan-pesan, jumlah ekspektasi)"""
    path = os.path.join(DIR_UJI, path_rel)
    hasil_urai = urai_ekspektasi(path)
    if hasil_urai is None:
        return "skip", [], 0
    outputs, errors, runtime, kode_harap, n_eksp = hasil_urai
    env = dict(os.environ)
    if env_tambahan:
        env.update(env_tambahan)
    r = subprocess.run([sys.executable, LOXKU, path],
                       capture_output=True, text=True, env=env,
                       timeout=120)
    gagal = []
    out_lines = r.stdout.splitlines()
    err_lines = r.stderr.splitlines()
    if runtime is not None:
        baris_harap, pesan_harap = runtime
        if len(err_lines) < 2:
            gagal.append("Expected runtime error '%s' and got "
                         "none." % pesan_harap)
        else:
            if err_lines[0] != pesan_harap:
                gagal.append("Expected runtime error '%s' and "
                             "got: %s" % (pesan_harap, err_lines[0]))
            ketemu = None
            for baris in err_lines[1:]:
                m = RE_STACK.search(baris)
                if m:
                    ketemu = int(m.group(1))
                    break
            if ketemu is None:
                gagal.append("Expected stack trace and got: %s"
                             % (err_lines[1:],))
            elif ketemu != baris_harap:
                gagal.append("Expected runtime error on line %d "
                             "but was on line %d."
                             % (baris_harap, ketemu))
    else:
        ditemukan = set()
        tak_terduga = 0
        for baris in err_lines:
            m = RE_SYNTAX.search(baris)
            if m:
                err = "[%s] %s" % (m.group(1), m.group(2))
                if err in errors:
                    ditemukan.add(err)
                else:
                    if tak_terduga < 10:
                        gagal.append("Unexpected error: %s" % baris)
                    tak_terduga += 1
            elif baris != "":
                if tak_terduga < 10:
                    gagal.append("Unexpected output on stderr: %s"
                                 % baris)
                tak_terduga += 1
        for err in errors - ditemukan:
            gagal.append("Missing expected error: %s" % err)
    if r.returncode != kode_harap:
        gagal.append("Expected return code %d and got %d. "
                     "Stderr: %s"
                     % (kode_harap, r.returncode, err_lines[:10]))
    for i, baris in enumerate(out_lines):
        if i >= len(outputs):
            gagal.append("Got output '%s' when none was expected."
                         % baris)
        elif outputs[i] != baris:
            gagal.append("Expected output '%s' and got '%s'."
                         % (outputs[i], baris))
    for j in range(len(out_lines), len(outputs)):
        gagal.append("Missing expected output '%s'." % outputs[j])
    return ("fail" if gagal else "pass"), gagal, n_eksp


def kumpulkan(awalan_awalan):
    berkas = []
    for akar, _dirs, files in os.walk(DIR_UJI):
        for nama in files:
            if not nama.endswith(".lox"):
                continue
            rel = os.path.relpath(os.path.join(akar, nama),
                                  DIR_UJI).replace(os.sep, "/")
            if rel.startswith(SKIP_AWALAN):
                continue
            if awalan_awalan and not any(
                    rel == a or rel.startswith(a.rstrip("/") + "/")
                    or rel.startswith(a) for a in awalan_awalan):
                continue
            berkas.append(rel)
    return sorted(berkas)


def jalankan(awalan_awalan, env_tambahan=None, label=""):
    berkas = kumpulkan(awalan_awalan)
    h = Hasil()
    for rel in berkas:
        status, pesan, n_eksp = uji_berkas(rel, env_tambahan)
        h.ekspektasi += n_eksp
        if status == "pass":
            h.lulus += 1
        elif status == "skip":
            h.dilewati += 1
        else:
            h.gagal += 1
            h.rincian_gagal.append((rel, pesan))
    print("== Suite clox %s: %d lulus, %d gagal, %d dilewati "
          "(%d berkas, %d ekspektasi)"
          % (label, h.lulus, h.gagal, h.dilewati, len(berkas),
             h.ekspektasi))
    for rel, pesan in h.rincian_gagal:
        print("FAIL %s" % rel)
        for p in pesan:
            print("     %s" % p)
    return h.gagal == 0


if __name__ == "__main__":
    ok = jalankan(sys.argv[1:])
    sys.exit(0 if ok else 1)
