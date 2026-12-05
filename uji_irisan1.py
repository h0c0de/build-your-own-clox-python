"""Irisan 1: scanner + compiler + VM inti melawan suite
resmi (folder fitur dasar: assignment..while)."""
import sys

import uji_suite

FOLDER = ["assignment", "block", "bool", "call", "comments",
          "empty_file.lox", "for", "function", "if", "limit",
          "logical_operator", "nil", "number", "operator",
          "precedence.lox", "print", "regression", "return",
          "string", "unexpected_character.lox", "variable",
          "while"]

if __name__ == "__main__":
    sys.exit(0 if uji_suite.jalankan(FOLDER,
             label="(irisan 1)") else 1)
