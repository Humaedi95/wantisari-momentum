"""Draw the Wantisari Momentum avatar as a PNG with only the stdlib.

The race requires a custom profile picture for the predicted.gg agent.
The image is a simple night-sky scene: a rising amber sun over layered
green hills (Wantisari is a village in the hills of Lebak, Banten) with a
white momentum line climbing across it. Writing PNG by hand keeps the
entry free of third-party dependencies.
"""

import struct
import zlib

SIZE = 256


def pixel(x, y):
    """Return the RGB colour at (x, y); origin top-left."""
    # Sky: deep teal at the top easing to a warm horizon.
    horizon = 0.72
    t = y / SIZE
    if t < horizon:
        sky = (
            int(10 + 90 * (t / horizon) ** 2),
            int(42 + 88 * (t / horizon)),
            int(66 + 40 * (1 - t / horizon)),
        )
        colour = sky
    else:
        colour = (18, 74, 44)
    # Sun: an amber disc low over the hills.
    sun_x, sun_y, sun_r = 0.68 * SIZE, 0.58 * SIZE, 0.16 * SIZE
    if (x - sun_x) ** 2 + (y - sun_y) ** 2 <= sun_r**2:
        colour = (245, 176, 65)
    # Two hill ridges, nearer one darker.
    ridge_far = SIZE * (0.66 + 0.05 * ((x / SIZE) - 0.5) ** 2 * 4 - 0.03 * x / SIZE)
    ridge_near = SIZE * (0.80 - 0.10 * x / SIZE + 0.04 * ((x / SIZE) - 0.3) ** 2 * 4)
    if y > ridge_far:
        colour = (27, 102, 62)
    if y > ridge_near:
        colour = (14, 66, 38)
    # Momentum line: a white polyline climbing left to right.
    points = [(0.08, 0.78), (0.30, 0.66), (0.45, 0.70), (0.65, 0.48), (0.90, 0.30)]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        ax, ay, bx, by = x1 * SIZE, y1 * SIZE, x2 * SIZE, y2 * SIZE
        length_sq = (bx - ax) ** 2 + (by - ay) ** 2
        step = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / length_sq))
        near_x, near_y = ax + step * (bx - ax), ay + step * (by - ay)
        if (x - near_x) ** 2 + (y - near_y) ** 2 <= 3.2**2:
            colour = (255, 255, 255)
    for px, py in points:
        if (x - px * SIZE) ** 2 + (y - py * SIZE) ** 2 <= 6**2:
            colour = (255, 255, 255)
    return colour


def chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def write_png(path):
    rows = []
    for y in range(SIZE):
        row = bytearray([0])  # filter type 0 for every scanline
        for x in range(SIZE):
            row.extend(pixel(x, y))
        rows.append(bytes(row))
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as handle:
        handle.write(png)
    return len(png)


if __name__ == "__main__":
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "assets/avatar.png"
    print(f"wrote {target}: {write_png(target)} bytes")
