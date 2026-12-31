"""Read back a compiled Kindle dictionary: which strings open which entry.

This reader shares no code with the compilers, so it can judge their output. It
understands the two layouts in use: KindleGen keeps the inflected forms in a
separate inflection index, as edit rules applied to the headword; kindling puts
every form in the lookup index, pointing at the same text.
"""

from __future__ import annotations

import html
import pathlib
import re
import struct
from dataclasses import dataclass, field

NO_INDEX = 0xFFFFFFFF
TAG_START, TAG_LENGTH, TAG_INFLECTIONS = 0x01, 0x02, 0x2A
TAG_RULES = 0x1A


@dataclass
class Entry:
    headword: str
    forms: list[str] = field(default_factory=list)
    body: str = ""  # HTML as stored in the file

    def lemmas(self) -> set[str]:
        """Every word explained in the entry: they are the only text in bold."""
        return {self.headword, *(plain_text(bold) for bold in re.findall(r"<b>(.*?)</b>", self.body))}


@dataclass
class Dictionary:
    title: str
    exth: dict[int, list[bytes]]
    entries: list[Entry]


def plain_text(markup: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", markup)).split())


def read_dictionary(path: pathlib.Path) -> Dictionary:
    data = path.read_bytes()
    if data[60:68] != b"BOOKMOBI":
        raise ValueError(f"{path.name} is not a MOBI file")
    count = struct.unpack_from(">H", data, 76)[0]
    offsets = [struct.unpack_from(">I", data, 78 + 8 * i)[0] for i in range(count)] + [len(data)]
    records = [data[a:b] for a, b in zip(offsets, offsets[1:])]
    head = records[0]
    orth_index, infl_index = struct.unpack_from(">2I", head, 40)
    if orth_index == NO_INDEX:
        raise ValueError(f"{path.name} has no lookup index: it is a book, not a dictionary")
    name_at, name_length = struct.unpack_from(">2I", head, 84)
    text = _read_text(records)
    inflections = None if infl_index == NO_INDEX else _InflectionIndex(records, infl_index)

    by_start: dict[int, Entry] = {}
    for label, tags in _read_index(records, orth_index):
        start = tags[TAG_START][0]
        word = label.decode("utf-8")
        entry = by_start.get(start)
        if entry is None:
            length = tags.get(TAG_LENGTH, [0])[0]
            body = text[start : start + length].decode("utf-8", "replace")
            entry = by_start[start] = Entry(word, body=body)
        else:
            entry.forms.append(word)
        if inflections:
            for group in tags.get(TAG_INFLECTIONS, []):
                entry.forms.extend(inflections.expand(label, group))
    for entry in by_start.values():
        _put_headword_first(entry)
    return Dictionary(
        title=head[name_at : name_at + name_length].decode("utf-8"),
        exth=_read_exth(head),
        entries=list(by_start.values()),
    )


def _put_headword_first(entry: Entry) -> None:
    """In a flat index any label can come first; the text says which is the headword."""
    shown = re.search(r"<b>(.*?)</b>", entry.body, re.S)
    if shown and (word := plain_text(shown[1])) != entry.headword and word in entry.forms:
        entry.forms[entry.forms.index(word)] = entry.headword
        entry.headword = word


def _read_exth(head: bytes) -> dict[int, list[bytes]]:
    fields: dict[int, list[bytes]] = {}
    at = head.find(b"EXTH")
    if at < 0:
        return fields
    total = struct.unpack_from(">I", head, at + 8)[0]
    at += 12
    for _ in range(total):
        kind, size = struct.unpack_from(">2I", head, at)
        fields.setdefault(kind, []).append(head[at + 8 : at + size])
        at += size
    return fields


# --- Text -------------------------------------------------------------------
def _read_text(records: list[bytes]) -> bytes:
    head = records[0]
    compression, _, _, count = struct.unpack_from(">2HIH", head, 0)
    if compression not in (1, 2):
        raise ValueError(f"text compression {compression} is not supported")
    header_length = struct.unpack_from(">I", head, 20)[0]
    flags = struct.unpack_from(">H", head, 242)[0] if header_length >= 228 else 0
    parts = []
    for record in records[1 : count + 1]:
        record = _drop_trailing_data(record, flags)
        parts.append(_unpack_palmdoc(record) if compression == 2 else record)
    return b"".join(parts)


def _drop_trailing_data(record: bytes, flags: int) -> bytes:
    for _ in range((flags >> 1).bit_count()):
        size = 0
        for shift, byte in enumerate(reversed(record[-4:])):
            size |= (byte & 0x7F) << (7 * shift)
            if byte & 0x80:
                break
        record = record[: len(record) - size]
    if flags & 1:  # bytes of a character split between two records
        record = record[: len(record) - (record[-1] & 3) - 1]
    return record


def _unpack_palmdoc(record: bytes) -> bytes:
    out = bytearray()
    i, end = 0, len(record)
    while i < end:
        c = record[i]
        i += 1
        if 1 <= c <= 8:
            out += record[i : i + c]
            i += c
        elif c < 0x80:
            out.append(c)
        elif c >= 0xC0:
            out += bytes((0x20, c ^ 0x80))
        else:
            pair = (c << 8 | record[i]) & 0x3FFF
            i += 1
            distance, length = pair >> 3, (pair & 7) + 3
            for _ in range(length):
                out.append(out[-distance])
    return bytes(out)


# --- Indexes ------------------------------------------------------------------
def _read_index(records: list[bytes], first: int) -> list[tuple[bytes, dict[int, list[int]]]]:
    """Every (UTF-8 label, tags) of an INDX index, in stored order."""
    meta = records[first]
    record_count, encoding = struct.unpack_from(">2I", meta, 24)
    control_bytes, tag_table = _read_tag_table(meta)
    decode = _label_decoder(meta, encoding)
    labels = []
    for record in records[first + 1 : first + 1 + record_count]:
        for at, end in _index_slots(record):
            size = record[at]
            label = decode(record[at + 1 : at + 1 + size])
            labels.append((label, _read_tags(record, at + 1 + size, end, control_bytes, tag_table)))
    return labels


def _index_slots(record: bytes) -> list[tuple[int, int]]:
    table, count = struct.unpack_from(">2I", record, 20)
    starts = list(struct.unpack_from(f">{count}H", record, table + 4))
    return list(zip(starts, starts[1:] + [table]))


def _label_decoder(meta: bytes, encoding: int):
    """Labels are symbols of a per-file character table (ORDT), or plain text."""
    header_length = struct.unpack_from(">I", meta, 4)[0]
    if header_length >= 180:
        width_type, symbols, _, table_at = struct.unpack_from(">4I", meta, 164)
        if symbols and meta[table_at : table_at + 4] == b"ORDT":
            table = struct.unpack_from(f">{symbols}H", meta, table_at + 4)

            def decode(raw: bytes) -> bytes:
                codes = raw if width_type else struct.unpack(f">{len(raw) // 2}H", raw)
                return "".join(chr(table[c] if c < symbols else c) for c in codes).encode("utf-8")

            return decode
    if encoding == 65002:
        return lambda raw: raw.decode("utf-16-be").encode("utf-8")
    return lambda raw: raw


def _read_tag_table(meta: bytes) -> tuple[int, list[tuple[int, int, int, int]]]:
    at = struct.unpack_from(">I", meta, 4)[0]
    if meta[at : at + 4] != b"TAGX":
        raise ValueError("index without a tag table")
    size, control_bytes = struct.unpack_from(">2I", meta, at + 4)
    return control_bytes, [tuple(meta[i : i + 4]) for i in range(at + 12, at + size, 4)]


def _read_number(data: bytes, at: int) -> tuple[int, int]:
    value = 0
    while True:
        byte = data[at]
        at += 1
        value = value << 7 | byte & 0x7F
        if byte & 0x80:
            return value, at


def _read_tags(data: bytes, at: int, end: int, control_bytes: int, tag_table) -> dict[int, list[int]]:
    control_at, at = at, at + control_bytes
    pending = []
    for tag, per_value, mask, last in tag_table:
        if last:
            control_at += 1
            continue
        bits = data[control_at] & mask
        if not bits:
            continue
        if bits == mask and mask.bit_count() > 1:  # a byte length follows instead of a count
            size, at = _read_number(data, at)
            pending.append((tag, None, size))
        else:
            pending.append((tag, (bits // (mask & -mask)) * per_value, None))
    tags: dict[int, list[int]] = {}
    for tag, count, size in pending:
        values = []
        stop = at + size if size is not None else None
        while at < stop if stop is not None else len(values) < count:
            value, at = _read_number(data, at)
            values.append(value)
        tags[tag] = values
    if at > end:
        raise ValueError("index entry runs past its slot")
    return tags


class _InflectionIndex:
    """KindleGen's inflection index: groups of edit rules shared between words."""

    INSERT_START, INSERT_END, DELETE_END, DELETE_START = 1, 2, 3, 4

    def __init__(self, records: list[bytes], first: int) -> None:
        meta = records[first]
        self.control_bytes, self.tag_table = _read_tag_table(meta)
        count = struct.unpack_from(">I", meta, 24)[0]
        self.slots = [
            (record, at, end) for record in records[first + 1 : first + 1 + count] for at, end in _index_slots(record)
        ]

    def expand(self, word: bytes, group: int) -> list[str]:
        record, at, end = self.slots[group]
        tags = _read_tags(record, at + 1 + record[at], end, self.control_bytes, self.tag_table)
        return [self._apply(word, rule) for rule in tags.get(TAG_RULES, [])]

    def _apply(self, word: bytes, rule: int) -> str:
        record, at, _ = self.slots[rule]
        out = bytearray(word)
        mode, cursor = None, 0
        for byte in record[at + 1 : at + 1 + record[at]]:
            if byte in (self.INSERT_START, self.DELETE_START):
                if mode not in (self.INSERT_START, self.DELETE_START):
                    cursor = 0
                mode = byte
            elif byte in (self.INSERT_END, self.DELETE_END):
                if mode not in (self.INSERT_END, self.DELETE_END):
                    cursor = len(out)
                mode = byte
            elif 0x0A <= byte <= 0x13:
                if mode not in (self.INSERT_END, self.DELETE_END):
                    mode, cursor = self.INSERT_END, len(out)
                cursor -= byte - 0x0A
            elif mode == self.INSERT_START:
                out.insert(cursor, byte)
                cursor += 1
            elif mode == self.INSERT_END:
                out.insert(cursor, byte)
            elif mode in (self.DELETE_END, self.DELETE_START):
                if mode == self.DELETE_END:
                    cursor -= 1
                if out.pop(cursor) != byte:
                    raise ValueError(f"inflection rule {rule} does not fit {word!r}")
            else:
                raise ValueError(f"inflection rule {rule} starts with {byte:#x}")
        return out.decode("utf-8")
