import os
import sys


SERIAL = b"0123456789ABCDEFGHJKLMNPRSTUVWXYZ"
DIGITS = b"0123456789"


def main():
    args = sys.argv[1:]
    if len(args) == 1 and args[0] in ("-h", "--help"):
        print("hin-check <path>\nCheck one saved 12-character hull identification number from 33 CFR 181.25.")
        return 0
    if (len(args) != 1 or any(c in args[0] for c in "\r\n\0")
            or (args[0].startswith("-") and args[0] != "-")):
        print("usage: hin-check <path>", file=sys.stderr)
        return 2

    path = args[0]
    try:
        mode = os.lstat(path).st_mode
        if mode & 0o170000 == 0o120000:
            print("symlink: " + path)
            return 1
        if mode & 0o170000 != 0o100000:
            print("error unreadable")
            return 1
        fd = os.open(path, os.O_RDONLY)
        try:
            data = os.read(fd, 65)
        finally:
            os.close(fd)
    except OSError:
        print("error unreadable")
        return 1

    if len(data) > 64:
        error = "too-large"
    else:
        if data.endswith(b"\n"):
            data = data[:-1]
        if any(byte < 0x21 or byte > 0x7e or byte in (0x2d, 0x2f) for byte in data):
            error = "bad-char"
        elif len(data) != 12:
            error = "bad-length"
        elif any(byte not in SERIAL for byte in data[3:8]):
            error = "bad-char"
        elif data[8] not in b"ABCDEFGHIJKL":
            error = "bad-month"
        elif any(byte not in DIGITS for byte in data[9:12]):
            error = "bad-year"
        else:
            print("hin " + data.decode("ascii"))
            return 0
    print("error " + error)
    return 1


if __name__ == "__main__":
    sys.exit(main())
