"""Fixed-dialect CSV parsing without changing Python's global field-size limit.

The stdlib reader supplies C speed for the pages it can read in this dialect.
The hand tokenizer takes over for what it cannot: a field past the global
field-size limit, and the malformed quoting the strict reader rejects. Text
runs are consumed together so large cells do not require one allocation per
character.
"""

from __future__ import annotations

import csv
import io
import re

_TOKENS = re.compile(r'[^,"\r\n]+|.', re.DOTALL)


def parse_csv(text: str) -> list[list[str]]:
    try:
        # Same dialect the tokenizer below implements; csv.Error marks the
        # documents that need the tokenizer instead.
        return list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error:
        # A field past the global field-size limit, or quoting the strict
        # reader refuses: neither changes Python's global limit, so the
        # tokenizer reads them here.
        pass
    records: list[list[str]] = []
    row: list[str] = []
    fragments: list[str] = []
    state = "start"
    skip_lf = False
    for match in _TOKENS.finditer(text):
        token = match[0]
        if skip_lf:
            skip_lf = False
            if token == "\n":
                continue
        if state == "quoted":
            if token == '"':
                state = "after_quote"
            else:
                fragments.append(token)
            continue
        if state == "after_quote":
            if token == '"':
                fragments.append('"')
                state = "quoted"
                continue
            if token not in (",", "\r", "\n"):
                raise ValueError("Unexpected text after a closing CSV quote.")
        if token == ",":
            row.append("".join(fragments))
            fragments.clear()
            state = "start"
        elif token in ("\r", "\n"):
            if state != "start" or row:
                row.append("".join(fragments))
            records.append(row)
            row = []
            fragments.clear()
            state = "start"
            skip_lf = token == "\r"
        elif token == '"' and state == "start":
            state = "quoted"
        else:
            fragments.append(token)
            state = "unquoted"
    if state == "quoted":
        raise ValueError("Unterminated CSV quote.")
    if state != "start" or row:
        row.append("".join(fragments))
        records.append(row)
    return records
