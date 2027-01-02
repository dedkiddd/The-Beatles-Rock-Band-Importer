"""Clothes from custom songs. A fan-made song can dress the Beatles itself: a little program in its songs.dta deletes pieces of
an outfit, brings in pieces of another and paints them with pictures from the song's own milo. This runs that program on
lists of names, without the game, and says what everybody ends up wearing.

    worn = dress(script, {'george': {'dream': 'cavern02', 'hist': 'sgtpepper'}, ...}, listing)
    worn['george']['dream'] -> [Mesh]: .file (the outfit it's from), .name, .mats {material: {'diffuse_tex': ...}}

listing(beatle, outfit) -> (mesh names, material names), or None if there's no such outfit."""
import copy
import re

MEMBERS = ('george', 'john', 'paul', 'ringo')
WAITS = {'script_task', 'thread_task'}                        # what happens during the song: cuts and swapped places, no clothes


class Cmd(list):
    """{something to do}, as against (a list)"""


def parse(text):
    """a .dta's text -> nested lists, with {} as Cmd"""
    root = []; stack = [root]
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in ' \t\r\n':
            i += 1
        elif c == ';':
            while i < n and text[i] != '\n':
                i += 1
        elif c in '({[':
            new = Cmd() if c == '{' else []
            stack[-1].append(new); stack.append(new); i += 1
        elif c in ')}]':
            if len(stack) > 1:
                stack.pop()
            i += 1
        elif c in '"\'':
            j = text.find(c, i + 1)
            j = n if j < 0 else j
            stack[-1].append(text[i + 1:j]); i = j + 1
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n(){}[];':
                j += 1
            stack[-1].append(text[i:j]); i = j
    return root


def scripts(text):
    """{song: its context script} for every song in a songs.dta"""
    out = {}
    for e in parse(text):
        if isinstance(e, list) and e and isinstance(e[0], str):
            for c in e[1:]:
                if isinstance(c, list) and c and c[0] == 'context':
                    out[e[0]] = c[1:]
    return out


def titles(text):
    return {e[0]: next((c[1] for c in e[1:] if isinstance(c, list) and len(c) > 1 and c[0] == 'name'), e[0])
            for e in parse(text) if isinstance(e, list) and e and isinstance(e[0], str)}


class Mesh:
    def __init__(self, name, home):
        self.name, self.first, self.home, self.file, self.on, self.gone = name, name, home, home.file, True, False

    @property
    def mats(self):
        return {k: m.props for k, m in self.home.mats.items()}


class Mat:
    def __init__(self, name):
        self.name, self.props = name, {}


class Group:
    """lod0.grp and its like: what's drawn up close, further off, far away"""
    def __init__(self, home, name):
        self.home, self.name = home, name


class Dir:
    def __init__(self, who, file, names=None):
        self.who, self.file, self.meshes, self.mats, self.guests = who, file, {}, {}, []
        for m in (names or ((), ()))[0]:
            self.meshes[m] = Mesh(m, self)
        for m in (names or ((), ()))[1]:
            self.mats[m] = Mat(m)

    def find(self, n):
        if n in self.meshes:
            return self.meshes[n]
        if n in self.mats:
            return self.mats[n]
        if isinstance(n, str) and n.endswith('.grp'):
            return Group(self, n)
        if isinstance(n, str) and n.endswith('.tex'):
            return ('tex', self.who + '/' + self.file, n)
        return None

    def worn(self):
        return [m for m in list(self.meshes.values()) + self.guests if m.on and not m.gone]


class Char:
    def __init__(self, who):
        self.who, self.sets = who, {}

    def find(self, n):
        return self.sets.get(n)


class Run:
    def __init__(self, chars, listing):
        self.chars, self.listing = chars, listing
        self.env, self.funcs, self.at, self.steps = {}, {}, [], 0

    # ---- values
    def ev(self, x):
        if isinstance(x, Cmd):
            return self.do(x)
        if isinstance(x, str) and x.startswith('$'):
            return self.env.get(x, 'world' if x == '$world' else None)
        return x

    def text(self, x):
        v = self.ev(x)
        if isinstance(v, (Mesh, Mat, Group)):
            return v.name
        if isinstance(v, tuple):
            return v[-1]
        return '' if v is None else str(v)

    @staticmethod
    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0

    def true(self, v):
        if v is None or v is False:
            return False
        if isinstance(v, str):
            return v.upper() != 'FALSE' and v != '' and not (re.fullmatch(r'-?[\d.]+', v) and self.num(v) == 0)
        return v != 0

    def body(self, xs):
        v = None
        for x in xs:
            if isinstance(x, Cmd):
                v = self.do(x)
        return v

    def obj(self, x):
        """what a name means inside {with somewhere ...}"""
        v = self.ev(x)
        if isinstance(v, str) and self.at:
            d = self.at[-1]
            got = d.find(v) if isinstance(d, (Dir, Char)) else None
            if got is not None:
                return got
        return v

    # ---- commands
    def do(self, x):
        self.steps += 1
        if self.steps > 400000 or not x:
            return None
        h = x[0]
        if isinstance(h, str) and not h.startswith('$'):
            f = getattr(self, 'c_' + NAMES.get(h, h), None)
            if f:
                return f(x[1:])
            if h in self.funcs:
                return self.call(h, x[1:])
            o = self.obj(h)
            return None if isinstance(o, str) else self.tell(o, x[1:])
        o = self.obj(h)
        if isinstance(o, str) and o != 'world':                # {$f ...}: a command kept in a variable
            return self.do(Cmd([o] + list(x[1:])))
        return self.tell(o, x[1:])

    def call(self, name, args):
        params, body = self.funcs[name]
        vals = [self.ev(a) for a in args]
        old = {p: self.env.get(p) for p in params}
        self.env.update(zip(params, vals))
        v = self.body(body)
        self.env.update(old)
        return v

    def c_func(self, a):
        params = a[1] if len(a) > 1 and isinstance(a[1], list) and not isinstance(a[1], Cmd) else []
        self.funcs[a[0]] = (params, a[2:] if params or (len(a) > 1 and a[1] == []) else a[1:])

    def c_do(self, a):
        return self.body(a)

    def c_if(self, a):
        return self.body(a[1:]) if self.true(self.ev(a[0])) else None

    def c_unless(self, a):
        return None if self.true(self.ev(a[0])) else self.body(a[1:])

    def c_if_else(self, a):
        return self.ev(a[1] if self.true(self.ev(a[0])) else a[2]) if len(a) > 2 else None

    def c_and(self, a):
        return all(self.true(self.ev(x)) for x in a)

    def c_or(self, a):
        return any(self.true(self.ev(x)) for x in a)

    def c_not(self, a):
        return not self.true(self.ev(a[0]))

    def same(self, a):
        x, y = self.ev(a[0]), self.ev(a[1])
        if isinstance(x, (str, int, float)) and isinstance(y, (str, int, float)):
            return str(x) == str(y) or (re.fullmatch(r'-?[\d.]+', str(x)) is not None and re.fullmatch(r'-?[\d.]+', str(y)) is not None and self.num(x) == self.num(y))
        return x is y or x == y

    def c_eq(self, a):
        return self.same(a)

    def c_ne(self, a):
        return not self.same(a)

    def c_lt(self, a):
        return self.num(self.ev(a[0])) < self.num(self.ev(a[1]))

    def c_gt(self, a):
        return self.num(self.ev(a[0])) > self.num(self.ev(a[1]))

    def c_plus(self, a):
        v = sum(self.num(self.ev(x)) for x in a)
        return int(v) if v == int(v) else v

    def c_minus(self, a):
        v = [self.num(self.ev(x)) for x in a]
        v = -v[0] if len(v) == 1 else v[0] - sum(v[1:])
        return int(v) if v == int(v) else v

    def c_times(self, a):
        v = 1.0
        for x in a:
            v *= self.num(self.ev(x))
        return int(v) if v == int(v) else v

    def c_set(self, a):
        v = self.ev(a[1]) if len(a) > 1 else None
        self.env[a[0] if isinstance(a[0], str) else ''] = v
        return v

    def c_sprint(self, a):
        return ''.join(self.text(x) for x in a)

    def c_has_substr(self, a):
        return self.text(a[1]) in self.text(a[0])

    def c_has_any_substr(self, a):
        s = self.text(a[0])
        return any(self.text(x) in s for x in self.ev(a[1]) or ())

    def c_startswith(self, a):
        return self.text(a[0]).startswith(self.text(a[1]))

    def c_eval(self, a):
        return self.ev(a[0])

    def c_array(self, a):
        return self.ev(a[0])

    def c_size(self, a):
        v = self.ev(a[0])
        return len(v) if isinstance(v, list) else 0

    def c_elem(self, a):
        v, i = self.ev(a[0]), int(self.num(self.ev(a[1])))
        return self.ev(v[i]) if isinstance(v, list) and -len(v) <= i < len(v) else None

    def c_find_elem(self, a):
        v, want = self.ev(a[0]), self.text(a[1])
        for i, x in enumerate(v if isinstance(v, list) else ()):
            if self.text(x) == want:
                if len(a) > 2:
                    self.env[a[2]] = i
                return True
        return False

    def c_foreach(self, a):
        v = self.ev(a[1])
        for x in list(v) if isinstance(v, list) else ():
            self.env[a[0]] = self.ev(x); self.body(a[2:])

    def c_foreach_int(self, a):
        for i in range(int(self.num(self.ev(a[1]))), int(self.num(self.ev(a[2])))):
            self.env[a[0]] = i; self.body(a[3:])

    def c_with(self, a):
        self.at.append(self.obj(a[0]))
        try:
            return self.body(a[1:])
        finally:
            self.at.pop()

    def c_find_obj(self, a):
        o, rest = self.ev(a[0]), [self.text(x) for x in a[1:]]
        if o != 'chars':
            return ('tex', '', rest[-1]) if o == 'world' and rest and rest[-1].endswith('.tex') else None
        o = self.chars.get(rest[0]) if rest else None
        for n in rest[1:]:
            o = o.find(n) if isinstance(o, (Char, Dir)) else None
        return o

    def c_load_objects(self, a):
        m = re.search(r'char/(\w+)/outfit/(\w+)\.milo', self.text(a[0]).replace('\\', '/'))
        names = self.listing(m.group(1), m.group(2)) if m else None
        return Dir(m.group(1), m.group(2), names) if names else None

    def c_merge_dirs(self, a):
        src, dst = self.obj(a[0]), self.obj(a[1])
        if isinstance(src, Dir) and isinstance(dst, Dir):
            new = copy.deepcopy(src)
            for n, m in new.meshes.items():
                if n not in dst.meshes:
                    dst.meshes[n] = m                          # it keeps the materials it came with
            for n, m in new.mats.items():
                if n not in dst.mats:
                    dst.mats[n] = m
                else:
                    new.mats[n] = dst.mats[n]

    def c_delete(self, a):
        o = self.obj(a[0])
        if isinstance(o, Mesh):
            o.gone = True
            for c in self.chars.values():
                for d in c.sets.values():
                    for n in [n for n, m in d.meshes.items() if m is o]:
                        del d.meshes[n]
            for n in [n for n, m in o.home.meshes.items() if m is o]:
                del o.home.meshes[n]

    # ---- messages to an object
    def tell(self, o, a):
        if not a:
            return o
        what = a[0] if isinstance(a[0], str) else ''
        what = self.text(what) if what.startswith('$') else what
        if what == 'chars_dir':
            return 'chars'
        if o == 'world':
            n = self.text(a[1]) if len(a) > 1 else ''
            return (('tex', '', n) if n.endswith('.tex') else ('world', n)) if what == 'find' else None
        if what == 'name':
            return self.text(o)
        if what == 'find' and isinstance(o, (Char, Dir)):
            return o.find(self.text(a[1]))
        if what == 'iterate' and isinstance(o, Dir):
            kind, var = a[1], a[2]
            for m in list((o.meshes if kind == 'Mesh' else o.mats if kind == 'Mat' else {}).values()):
                self.env[var] = m; self.body(a[3:])
        elif what == 'set_showing' and isinstance(o, Mesh):
            o.on = self.true(self.ev(a[1]))
        elif what == 'set_name' and isinstance(o, (Mesh, Mat)):
            new, home = self.text(a[1]), None
            to = self.obj(a[2]) if len(a) > 2 else None
            for d in [d for c in self.chars.values() for d in c.sets.values()] + ([o.home] if isinstance(o, Mesh) else []):
                for box in (d.meshes, d.mats):
                    for n in [n for n, m in box.items() if m is o]:
                        del box[n]; home = (d, box)
            o.name = new
            if isinstance(to, Dir):
                (to.meshes if isinstance(o, Mesh) else to.mats)[new] = o
            elif home:
                home[1][new] = o
        elif what in ('add_object', 'remove_object') and isinstance(o, Group) and o.name == 'lod0.grp':
            m = self.obj(a[1])
            if isinstance(m, Mesh):
                if what == 'remove_object':
                    o.home.guests = [g for g in o.home.guests if g is not m]
                elif m not in o.home.guests and not any(m is x for x in o.home.meshes.values()):
                    o.home.guests.append(m)
        elif what == 'set' and isinstance(o, Mat) and len(a) > 2:
            v = self.ev(a[2])
            o.props[self.text(a[1])] = [self.num(self.ev(x)) for x in v] if isinstance(v, list) else v
        return None


NAMES = {'&&': 'and', '||': 'or', '!': 'not', '==': 'eq', '!=': 'ne', '<': 'lt', '>': 'gt', '+': 'plus', '-': 'minus', '*': 'times',
         'script_task': 'wait', 'thread_task': 'wait'}
Run.c_wait = lambda self, a: None


def dress(script, start, listing):
    """-> {beatle: {'hist' or 'dream': [Mesh]}}. start: {beatle: {set: outfit}}"""
    chars = {}
    for who, sets in start.items():
        chars[who] = Char(who)
        for s, o in sets.items():
            names = listing(who, o)
            if names:
                chars[who].sets[s] = Dir(who, o, names)
    r = Run(chars, listing)
    r.body(script)
    return {w: {s: d.worn() for s, d in c.sets.items()} for w, c in chars.items()}


# ------------------------------------------------------------------ in the importer
PLAIN = re.compile(r'hair|stache|sideburn|beard|goatee|facehair|glass|lens|headphone|accessory|mask|^obj|shadow|^blend_|placeholder', re.I)


def key(song, s):
    """an outfit's name: dlc_<song> in the dream scenes, dlc_<song>_studio in the studio"""
    return 'dlc_' + song + ('' if s == 'dream' else '_studio')


class Songs:
    """a folder of custom songs (songs.dta and a folder each), as far as their clothes go"""
    def __init__(self, folder, char, core, log):
        import os
        self.folder, self.char, self.c, self.log, self.seen = folder, char, core, log, {}
        text = open(os.path.join(folder, 'songs.dta'), encoding='latin1').read()
        self.scripts, self.titles = scripts(text), titles(text)

    def milo(self, song):
        import os
        for ext in ('.milo_xbox', '.milo_ps3'):
            p = os.path.join(self.folder, song, 'gen', song + ext)
            if os.path.exists(p):
                return p
        return ''

    def listing(self, who, outfit):
        import os
        if (who, outfit) not in self.seen:
            p = os.path.join(self.char, who, 'outfit', 'gen', outfit + '.milo_xbox')
            hx = self.c._fb_milo(p) if os.path.exists(p) else None
            self.seen[(who, outfit)] = ([m[0] for m in hx['meshes']], list(hx['mats'])) if hx else None
        return self.seen[(who, outfit)]

    def worn(self, song, member):
        """[(outfit name, label, {file: {mesh}}, {(file, mesh): {material: changes}})]: his new clothes"""
        if song not in self.scripts or not self.milo(song):
            return []
        pref = self.c.parse_song_pref(self.c.milo_unpack(open(self.milo(song), 'rb').read())) or {}
        sets = {k: pref.get(n) for k, n in (('dream', 'DreamscapeOutfit'), ('hist', 'StudioOutfit')) if pref.get(n)}
        res = dress(self.scripts[song], {w: dict(sets) for w in MEMBERS}, self.listing).get(member, {})
        out, same = [], []
        for s in ('dream', 'hist'):
            ms = [m for m in res.get(s, []) if not re.search(r'_lod0[1-9]|lod[1-9]|shadow|^blend_', m.name) and m.home.who == member]
            clothes = [m for m in ms if not PLAIN.search(m.name)]
            files, paint = {}, {}
            for m in ms:
                files.setdefault(m.file, set()).add(m.first[:-5] if m.first.endswith('.mesh') else m.first)
                paint[(m.file, m.first[:-5] if m.first.endswith('.mesh') else m.first)] = {k: v for k, v in m.mats.items() if v}
            painted = sorted((m.first, k, sorted((a, str(b)) for a, b in v.items())) for m in clothes for k, v in m.mats.items() if v)
            if not clothes or not painted:
                continue                                      # somebody else's night out: he wears what the game has
            if painted in same:
                continue
            same.append(painted)
            out.append((key(song, s), self.titles[song] + ('' if s == 'dream' or not out else ' (studio)'), files, paint))
        return out


def paint(e, changes, song, songs, tx, char):
    """a material entry with a script's changes in it"""
    import os
    e = dict(e)
    for prop, slot in (('diffuse_tex', 'diffuse'), ('normal_map', 'normal'), ('specular_map', 'specular')):
        if prop not in changes:
            continue
        v = changes[prop]
        if not isinstance(v, tuple) or v[0] != 'tex':
            e[slot] = ''
        elif v[1]:                                            # a picture of another outfit's
            who, of = v[1].split('/')
            texs, _ = tx.read(os.path.join(char, who, 'outfit', 'gen', of + '.milo_xbox'))
            e[slot] = tx.write(texs, v[2], slot == 'normal')
        else:
            e[slot] = tx.song(songs.milo(song), v[2], slot == 'normal', song)
        if slot == 'normal':
            e['normalPS3'] = ''
    if str(changes.get('alpha_cut', '')).upper() in ('TRUE', '1'):
        e['alphaCut'] = True
        e['alphaThreshold'] = e.get('alphaThreshold') or 0.5
    return e
