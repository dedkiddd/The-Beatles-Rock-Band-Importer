"""Green Day: Rock Band's PropAnims (revision 12). The importer's own reader knows the Beatles' revision.

tracks(chunk) -> [(target, property, kind, [(value, frame)])], kind: 0 number, 1 colour, 2 object (by name), 3 switch, 4 turn, 5 place
"""
import struct


def _s(b, o):
    n = struct.unpack_from('>I', b, o)[0]
    return b[o + 4:o + 4 + n].decode('latin1'), o + 4 + n


def tracks(b):
    n = struct.unpack_from('>I', b, 30)[0]; o = 34; out = []
    for _ in range(n):
        kind = struct.unpack_from('>I', b, o)[0]; who, o = _s(b, o + 8); o += 1
        nodes = struct.unpack_from('>H', b, o)[0]; o += 6; path = []
        for _ in range(nodes):
            t = struct.unpack_from('>I', b, o)[0]; o += 4
            if t in (5, 18):
                x, o = _s(b, o); path.append(x)
            else:
                o += 4
        o += 4; _, o = _s(b, o); o += 4; k = struct.unpack_from('>I', b, o)[0]; o += 4; keys = []
        for _ in range(k):
            if kind == 2:
                _, o = _s(b, o); v, o = _s(b, o)
            elif kind == 3:
                v = bool(b[o]); o += 1
            else:
                m = {0: 1, 1: 4, 4: 4, 5: 3}[kind]; v = struct.unpack_from('>%df' % m, b, o); o += 4 * m; v = v[0] if m == 1 else v
            keys.append((v, struct.unpack_from('>f', b, o)[0])); o += 4
        out.append((who, ' '.join(path), kind, keys))
    return out
