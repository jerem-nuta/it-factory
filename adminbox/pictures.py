"""Pictures for the sign-in page: PNG, JPEG or WebP only, read from their bytes (never from their name), and cleaned of what a photo can say about where and when it was taken (EXIF, XMP, comments).

No SVG: a drawing in SVG can carry a script. No outside library: only the headers are read, the pixels are kept as they are.
"""

import struct

PNG, JPEG, WEBP = "image/png", "image/jpeg", "image/webp"
LARGEST_SIDE = 8000


class BadPicture(ValueError):
    pass


def kind(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return WEBP
    return None


def clean(data: bytes) -> tuple[str, bytes, int, int]:
    """Its type, its bytes without the photo details, its width and height. Refuses anything else, or a broken file."""
    t = kind(data)
    try:
        if t == PNG:
            out, w, h = _png(data)
        elif t == JPEG:
            out, w, h = _jpeg(data)
        elif t == WEBP:
            out, w, h = _webp(data)
        else:
            raise BadPicture("Use a PNG, JPEG or WebP picture.")
    except (struct.error, IndexError):
        raise BadPicture("This picture is damaged, or only part of it arrived.") from None
    if not (0 < w <= LARGEST_SIDE and 0 < h <= LARGEST_SIDE):
        raise BadPicture(f"This picture is {w} by {h} pixels. Use one of {LARGEST_SIDE} pixels or less on each side.")
    return t, out, w, h


# PNG: a signature, then chunks of length, type, data and checksum. Text chunks and EXIF go.
_PNG_DROP = {b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"tIME"}


def _png(data: bytes) -> tuple[bytes, int, int]:
    pos, out, w, h, end = 8, [data[:8]], 0, 0, False
    while pos < len(data):
        n, = struct.unpack(">I", data[pos:pos + 4])
        typ = data[pos + 4:pos + 8]
        stop = pos + 12 + n
        if stop > len(data):
            raise BadPicture("This picture is damaged, or only part of it arrived.")
        if typ == b"IHDR":
            w, h = struct.unpack(">II", data[pos + 8:pos + 16])
        if typ not in _PNG_DROP:
            out.append(data[pos:stop])
        pos = stop
        if typ == b"IEND":
            end = True
            break
    if not end or not w:
        raise BadPicture("This picture is damaged, or only part of it arrived.")
    return b"".join(out), w, h


# JPEG: markers with their length, until the picture data. APP1 (EXIF, XMP), APP13 (IPTC) and comments go;
# the colour profile (APP2) and the Adobe marker (APP14) stay, or the colours change.
_JPEG_DROP = {0xE1, 0xEC, 0xED, 0xFE}
_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def _jpeg(data: bytes) -> tuple[bytes, int, int]:
    pos, out, w, h = 2, [data[:2]], 0, 0
    while pos < len(data):
        if data[pos] != 0xFF:
            raise BadPicture("This picture is damaged, or only part of it arrived.")
        m = data[pos + 1]
        if m == 0xFF:  # padding
            pos += 1
            continue
        if m == 0xD9:
            out.append(data[pos:pos + 2])
            break
        n, = struct.unpack(">H", data[pos + 2:pos + 4])
        stop = pos + 2 + n
        if n < 2 or stop > len(data):
            raise BadPicture("This picture is damaged, or only part of it arrived.")
        if m in _SOF:
            h, w = struct.unpack(">HH", data[pos + 5:pos + 9])
        if m == 0xDA:  # start of the picture data: the rest is kept as it is
            out.append(data[pos:])
            break
        if m not in _JPEG_DROP:
            out.append(data[pos:stop])
        pos = stop
    if not w:
        raise BadPicture("This picture is damaged, or only part of it arrived.")
    return b"".join(out), w, h


# WebP: RIFF chunks. EXIF and XMP go, and the extended header no longer says they are there.
def _webp(data: bytes) -> tuple[bytes, int, int]:
    pos, chunks, w, h = 12, [], 0, 0
    while pos + 8 <= len(data):
        typ = data[pos:pos + 4]
        n, = struct.unpack("<I", data[pos + 4:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if len(body) < n:
            raise BadPicture("This picture is damaged, or only part of it arrived.")
        if typ == b"VP8X":
            body = bytes([body[0] & ~0x0C]) + body[1:]
            w = 1 + int.from_bytes(body[4:7], "little")
            h = 1 + int.from_bytes(body[7:10], "little")
        elif typ == b"VP8 " and not w:
            if body[3:6] != b"\x9d\x01\x2a":
                raise BadPicture("This picture is damaged, or only part of it arrived.")
            w, h = (struct.unpack("<H", body[6:8])[0] & 0x3FFF), (struct.unpack("<H", body[8:10])[0] & 0x3FFF)
        elif typ == b"VP8L" and not w:
            if body[0] != 0x2F:
                raise BadPicture("This picture is damaged, or only part of it arrived.")
            b = int.from_bytes(body[1:5], "little")
            w, h = (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        if typ not in (b"EXIF", b"XMP "):
            chunks.append(typ + struct.pack("<I", n) + body + (b"\x00" if n % 2 else b""))
        pos += 8 + n + (n % 2)
    if not w:
        raise BadPicture("This picture is damaged, or only part of it arrived.")
    payload = b"WEBP" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(payload)) + payload, w, h
