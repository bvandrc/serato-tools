import struct


def workload():
    # a fixed mix of what the package spends its time on: packing and unpacking bytes, encoding text, and dict and list work
    out = []
    seen = {}
    for i in range(20000):
        s = f"Artist {i % 1500} - Track {i}.mp3"
        b = s.encode("utf-16-be")
        h = struct.pack(">4sI", b"pfil", len(b))
        f, n = struct.unpack(">4sI", h)
        seen[s.upper()] = n
        out.append(h + b)
    return len(b"".join(out)) + len(seen)
