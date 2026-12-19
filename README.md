A saved hull identification number is twelve characters, and the month letter is easy to misread.

![Checks](https://github.com/bde-labs/hin-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/hin-check hin-check samples/clean.txt
pipx install git+https://github.com/bde-labs/hin-check
python3 -B -m hin_check samples/clean.txt
```

```text
hin ZZZ00000A223
```

## What it checks

The tool checks the format in 33 CFR 181.25. It accepts bytes 0x21 through 0x7E except hyphen and slash, a set of 92 bytes. Characters 4 through 8 use uppercase letters and digits, excluding I, O, and Q. The month is A through L, with I for September. The last three characters are digits. The year digit is not compared with the model year.

## Scope and non-goals

The tool does not look up a manufacturer, check plates, check that two boats have different numbers, or check construction dates. It does not accept or reject a foreign numbering system.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` from this directory; it needs no network and no extra packages.
