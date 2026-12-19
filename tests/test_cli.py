import contextlib
import io
import os
import random
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from hin_check import cli


ALLOWED = bytes(i for i in range(0x21, 0x7f) if i not in (0x2d, 0x2f))
SERIAL = b"0123456789ABCDEFGHJKLMNPRSTUVWXYZ"
CLEAN = b"ZZZ00000A223"
HELP = "hin-check <path>\nCheck one saved 12-character hull identification number from 33 CFR 181.25.\n"
USAGE = "usage: hin-check <path>\n"


class Tests(unittest.TestCase):
    def invoke(self, args, data=CLEAN, mode=0o100644, lstat_error=None, open_error=None, read_error=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["hin-check"] + args), \
                patch.object(cli.os, "lstat", side_effect=lstat_error, return_value=SimpleNamespace(st_mode=mode)) as stat, \
                patch.object(cli.os, "open", side_effect=open_error, return_value=42) as opened, \
                patch.object(cli.os, "read", side_effect=read_error, return_value=data) as read, \
                patch.object(cli.os, "close") as close, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main()
        return code, out.getvalue(), err.getvalue(), stat, opened, read, close

    def check_data(self, data, expected, code=1):
        result = self.invoke(["file"], data)
        self.assertEqual(result[:3], (code, expected + "\n", ""))
        result[4].assert_called_once_with("file", os.O_RDONLY)
        result[5].assert_called_once_with(42, 65)
        result[6].assert_called_once_with(42)

    def check_usage(self, args):
        result = self.invoke(args)
        self.assertEqual(result[:3], (2, "", USAGE))
        result[3].assert_not_called()
        result[4].assert_not_called()

    def test_no_args_usage(self): self.check_usage([])
    def test_two_paths_usage(self): self.check_usage(["one", "two"])
    def test_unknown_flag_usage(self): self.check_usage(["--nope"])
    def test_newline_in_flag_usage(self): self.check_usage(["--nope\nx"])
    def check_help(self, flag):
        result = self.invoke([flag])
        self.assertEqual(result[:3], (0, HELP, ""))
        result[3].assert_not_called()
        result[4].assert_not_called()

    def test_help_short(self): self.check_help("-h")
    def test_help_long(self): self.check_help("--help")
    def test_help_with_path(self): self.check_usage(["-h", "missing"])
    def test_path_newline_usage(self): self.check_usage(["a\nb"])
    def test_path_cr_usage(self): self.check_usage(["a\rb"])
    def test_path_nul_usage(self): self.check_usage(["a\0b"])

    def test_dash_is_filename(self):
        with patch.object(sys, "stdin", new=io.StringIO("unused")) as stdin:
            result = self.invoke(["-"], lstat_error=FileNotFoundError())
            self.assertEqual(result[:3], (1, "error unreadable\n", ""))
            result[3].assert_called_once_with("-")
            self.assertEqual(stdin.tell(), 0)

    def test_missing_unreadable(self):
        self.module("hin_check", "samples/missing.txt", 1, b"error unreadable\n")

    def test_symlink_not_opened(self):
        result = self.invoke(["link"], mode=0o120777)
        self.assertEqual(result[:3], (1, "symlink: link\n", ""))
        result[4].assert_not_called()

    def check_nonregular(self, mode):
        result = self.invoke(["file"], mode=mode)
        self.assertEqual(result[:3], (1, "error unreadable\n", ""))
        result[4].assert_not_called()

    def test_directory_unreadable(self): self.check_nonregular(0o040755)
    def test_nonregular_unreadable(self): self.check_nonregular(0o010600)
    def test_lstat_oserror_unreadable(self):
        result = self.invoke(["file"], lstat_error=PermissionError())
        self.assertEqual(result[:3], (1, "error unreadable\n", ""))
        result[4].assert_not_called()
    def test_open_oserror_unreadable(self):
        self.assertEqual(self.invoke(["file"], open_error=OSError())[:3], (1, "error unreadable\n", ""))
    def test_read_oserror_unreadable(self):
        result = self.invoke(["file"], read_error=OSError())
        self.assertEqual(result[:3], (1, "error unreadable\n", ""))
        result[6].assert_called_once_with(42)
    def test_65_too_large(self):
        for data in (b"A" * 65, b"A" * 64 + b"\n", b"-" + b"A" * 64, bytes([0]) + b"A" * 64):
            with self.subTest(data=data): self.check_data(data, "error too-large")
    def test_64_allowlist_bad_length(self): self.check_data(b"A" * 64, "error bad-length")
    def test_63_allowlist_plus_lf_bad_length(self): self.check_data(b"A" * 63 + b"\n", "error bad-length")
    def test_empty_bad_length(self): self.check_data(b"", "error bad-length")
    def test_11_bad_length(self): self.check_data(b"ZZZ00000A22", "error bad-length")
    def test_13_bad_length(self): self.check_data(b"ZZZ00000A2230", "error bad-length")
    def test_short_I_bad_length(self): self.check_data(b"ZZZ0000I", "error bad-length")
    def test_hyphen_12_bad_char(self): self.check_data(b"ZZZ00000-223", "error bad-char")
    def test_slash_12_bad_char(self): self.check_data(b"ZZZ00000/223", "error bad-char")
    def test_space_12_bad_char(self): self.check_data(b"ZZZ00000 223", "error bad-char")
    def test_short_hyphen_bad_char(self): self.check_data(b"Z-", "error bad-char")
    def test_trailing_hyphen_bad_char(self): self.check_data(CLEAN + b"-", "error bad-char")
    def test_tab_bad_char(self): self.check_data(b"ZZZ00000A22" + bytes([9]), "error bad-char")
    def test_crlf_bad_char(self): self.check_data(CLEAN + bytes([13, 10]), "error bad-char")
    def test_two_lf_bad_char(self): self.check_data(CLEAN + b"\n\n", "error bad-char")
    def test_nul_bad_char(self): self.check_data(bytes([0]) + CLEAN[1:], "error bad-char")
    def test_non_ascii_bad_char(self): self.check_data(bytes([0xc3]) + CLEAN[1:], "error bad-char")
    def test_del_bad_char(self): self.check_data(bytes([0x7f]) + CLEAN[1:], "error bad-char")
    def test_clean_sample_bytes(self):
        with open("samples/clean.txt", "rb") as f: data = f.read()
        self.assertEqual(data, CLEAN + b"\n")
        self.check_data(data, "hin " + CLEAN.decode(), 0)
    def test_clean_sample_no_lf(self): self.check_data(CLEAN, "hin " + CLEAN.decode(), 0)
    def test_fail_month_sample(self):
        with open("samples/fail-month.txt", "rb") as f: data = f.read()
        self.assertEqual(data, b"ZZZ00000M223\n")
        self.check_data(data, "error bad-month")
    def test_september_I_passes(self): self.check_data(b"ZZZ00000I223", "hin ZZZ00000I223", 0)
    def test_serial_I_pos8(self): self.check_data(b"ZZZ0000IA223", "error bad-char")
    def test_serial_I_pos4(self): self.check_data(b"ZZZI0000A223", "error bad-char")
    def test_serial_O(self): self.check_data(b"ZZZ0000OA223", "error bad-char")
    def test_serial_Q(self): self.check_data(b"ZZZ0000QA223", "error bad-char")
    def test_serial_lower(self): self.check_data(b"ZZZ0000aA223", "error bad-char")
    def test_serial_symbol(self): self.check_data(b"ZZZ*0000A223", "error bad-char")
    def test_serial_wins_over_month(self): self.check_data(b"ZZZ0000IM223", "error bad-char")
    def test_months_A_through_L(self):
        for c in b"ABCDEFGHIJKL":
            data = b"ZZZ00000" + bytes([c]) + b"223"
            self.check_data(data, "hin " + data.decode(), 0)
    def test_months_M_through_Z(self):
        for c in b"MNOPQRSTUVWXYZ": self.check_data(b"ZZZ00000" + bytes([c]) + b"223", "error bad-month")
    def test_month_lower(self): self.check_data(b"ZZZ00000a223", "error bad-month")
    def test_month_digit(self): self.check_data(b"ZZZ000001223", "error bad-month")
    def test_month_symbol(self): self.check_data(b"ZZZ00000*223", "error bad-month")
    def test_month_wins_over_year(self): self.check_data(b"ZZZ00000M22X", "error bad-month")
    def test_bad_year_pos10(self): self.check_data(b"ZZZ00000AX23", "error bad-year")
    def test_bad_year_pos11(self): self.check_data(b"ZZZ00000A2X3", "error bad-year")
    def test_bad_year_pos12(self): self.check_data(b"ZZZ00000A22X", "error bad-year")
    def test_year_digits_0_through_9(self):
        for c in b"0123456789":
            for pos in (9, 10, 11):
                data = bytearray(b"ZZZ00000A222")
                data[9:] = b"223" if pos == 9 else b"222"
                data[pos] = c
                self.check_data(bytes(data), "hin " + data.decode(), 0)
    def test_model_year_not_compared(self):
        for data in (b"ZZZ00000A999", b"ZZZ00000A023"): self.check_data(data, "hin " + data.decode(), 0)
    def test_model_year_illustrations(self):
        for data in (b"ZZZ00000A182", b"ZZZ00000A183"): self.check_data(data, "hin " + data.decode(), 0)
    def test_mic_ioq(self): self.check_data(b"IOQ00000A223", "hin IOQ00000A223", 0)
    def test_mic_lowercase(self): self.check_data(b"zzZ00000A223", "hin zzZ00000A223", 0)
    def test_mic_symbol(self):
        for data in (b"*ZZ00000A223", b"~ZZ00000A223"): self.check_data(data, "hin " + data.decode(), 0)
    def test_every_mic_byte(self):
        self.assertEqual(len(ALLOWED), 92)
        for c in ALLOWED:
            data = bytes([c]) + b"ZZ00000A223"
            self.check_data(data, "hin " + data.decode(), 0)
    def test_every_serial_byte(self):
        self.assertEqual(len(SERIAL), 33)
        for c in SERIAL:
            data = CLEAN[:3] + bytes([c]) + CLEAN[4:]
            self.check_data(data, "hin " + data.decode(), 0)
    def module(self, module, path, code, output):
        result = subprocess.run([sys.executable, "-B", "-m", module, path], capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (code, output, b""))
    def test_module_entry(self): self.module("hin_check", "samples/clean.txt", 0, b"hin ZZZ00000A223\n")
    def test_cli_module_entry(self): self.module("hin_check.cli", "samples/clean.txt", 0, b"hin ZZZ00000A223\n")
    def test_module_fail_entries(self):
        for module in ("hin_check", "hin_check.cli"): self.module(module, "samples/fail-month.txt", 1, b"error bad-month\n")
    def test_fuzz_seed_3114(self):
        rng = random.Random(3114)
        pool = ALLOWED + b"ioq -/\n\r\t"
        for index in range(200):
            if index % 20 == 0:
                data = bytes(rng.randrange(256) for _ in range(rng.randint(0, 80)))
            else:
                data = bytes(rng.choice(pool) for _ in range(rng.randint(0, 40)))
            raw = data[:65]
            if len(raw) > 64: expected = "error too-large"
            else:
                value = raw[:-1] if raw.endswith(b"\n") else raw
                if any(c not in ALLOWED for c in value): expected = "error bad-char"
                elif len(value) != 12: expected = "error bad-length"
                elif any(c not in SERIAL for c in value[3:8]): expected = "error bad-char"
                elif value[8] not in b"ABCDEFGHIJKL": expected = "error bad-month"
                elif any(c not in b"0123456789" for c in value[9:]): expected = "error bad-year"
                else: expected = "hin " + value.decode("ascii")
            self.check_data(raw, expected, 0 if expected.startswith("hin ") else 1)
