#!/usr/bin/env python3
"""Adds the Plug 'N' Pray episode of Total Meltdown to the base game's GRP.

Usage: plugnpray.py <mod folder> <base DUKE3D.GRP> <output DUKE3D.GRP>

Duke Nukem: Total Meltdown (PlayStation) has an episode of 7 levels that the
PC game does not. <mod folder> is the EDuke32 mod that recreates the whole
PlayStation game (its maps/, tiles/, sounds/, cons/ and defs/). Only that
episode is taken from it, everything else stays as in the PC game:
  - the 7 maps, as episode 5 (see MAXVOLUMES, duke3d.h);
  - the tiles the PC game does not have, added to its free numbers. The boss
    of the episode has the numbers of an Atomic Edition enemy: it is moved;
  - the new enemies and breakable objects, added at the end of the PC's
    GAME.CON with the states, actions, moves and ais they use. The mod's
    script is in the CON language of the PC game for these;
  - the new sounds, moved where they have the number of a PC sound.

The music is that of the PC's episode 4 and there are no cutscenes (nor a
cutscene at the end: see dobonus, game.c). The size of the original GRP is
stored in GRPSIZE.N64, so that the game still recognizes its version (see
initgroupfile, filesystem.c).
"""
import re
import struct
import sys
import zlib
from pathlib import Path

from addon_base import read_grp, write_grp

MOD_VOLUME = 3                  # the episode in the mod's USER.CON (0-based)
VOLUME = 4                      # and in the output
TITLE = "PLUG 'N' PRAY"
TILES = range(3586, 4094)       # tiles of the episode, free in the PC game
TILES_PER_ART = 256
BOSS = 4670                     # CYBERKEEF: NEWBEASTHANG in the PC game
BOSS_TILES = 56                 # its frames (action_132 to action_139)
BOSS_NEW = 5120                 # the first tile after the PC's ART files
MUSICANDSFX = 5                 # sprite that plays the sound in its lotag
FIRST_FREE_SOUND = 400

NAME = r'\b(?:state|action|move|ai)_\d+\b'


def is_mod(folder):
    folder = Path(folder)
    return all((folder / f).is_file() for f in
               ('maps/e4l1.map', 'cons/game.con', 'cons/user.con', 'defs/art.def',
                'palettes/basepal.raw'))


def strip_comments(text):
    return re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', text, flags=re.S))


# --- tiles -----------------------------------------------------------------
def read_png(path):
    """(width, height, rows of palette indices, palette, transparent indices)
    of an 8-bit paletted PNG, the only kind the mod has."""
    data = path.read_bytes()
    pos, idat, palette, clear = 8, b'', b'', set()
    while pos < len(data):
        (size,) = struct.unpack('>I', data[pos:pos + 4])
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + size]
        pos += size + 12
        if kind == b'IHDR':
            width, height, *form = struct.unpack('>IIBBBBB', body)
            if form != [8, 3, 0, 0, 0]:
                sys.exit(f'{path}: not an 8-bit paletted PNG')
        elif kind == b'PLTE':
            palette = body
        elif kind == b'tRNS':
            clear = {i for i, a in enumerate(body) if a < 128}
        elif kind == b'IDAT':
            idat += body
    raw, rows, prev = zlib.decompress(idat), [], bytearray(width)
    for y in range(height):
        mode = raw[y * (width + 1)]
        row = bytearray(raw[y * (width + 1) + 1:(y + 1) * (width + 1)])
        for x in range(width):
            a = row[x - 1] if x else 0
            b = prev[x]
            c = prev[x - 1] if x else 0
            if mode == 1:
                add = a
            elif mode == 2:
                add = b
            elif mode == 3:
                add = (a + b) >> 1
            elif mode == 4:
                p = a + b - c
                add = min((abs(p - a), 0, a), (abs(p - b), 1, b), (abs(p - c), 2, c))[2]
            else:
                break
            row[x] = (row[x] + add) & 255
        rows.append(row)
        prev = row
    return width, height, rows, palette, clear


class Tiles:
    """The mod's tiles in the format of the ART files: art.def has the file
    of each one, its offsets and the animations."""

    def __init__(self, mod):
        self.mod = mod
        text = strip_comments((mod / 'defs/art.def').read_text(encoding='latin-1'))
        self.defs = {int(n): (f, o) for n, f, o in re.findall(
            r'^\s*tilefromtexture\s+(\d+)\s*\{\s*file\s+"([^"]+)"([^}]*)\}', text, re.M)}
        self.anims = {int(a): (int(b) - int(a), int(speed), int(kind)) for a, b, speed, kind in
                      re.findall(r'^\s*animtilerange\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)', text, re.M)}
        pal = (mod / 'palettes/basepal.raw').read_bytes()
        self.colors = [tuple(pal[i * 3:i * 3 + 3]) for i in range(255)]    # (255: transparent)
        self.index = {}

    def color(self, rgb):
        if rgb not in self.index:
            self.index[rgb] = min(range(255), key=lambda i: sum(
                (a - b) ** 2 for a, b in zip(self.colors[i], rgb)))
        return self.index[rgb]

    def get(self, number):
        """(width, height, picanm, pixels by columns), or None."""
        if number not in self.defs:
            return None
        name, options = self.defs[number]
        width, height, rows, palette, clear = read_png(self.mod / name)
        table = bytes(255 if i in clear or i * 3 >= len(palette) else
                      self.color(tuple(palette[i * 3:i * 3 + 3])) for i in range(256))
        rows = [row.translate(table) for row in rows]
        pixels = bytes(row[x] for x in range(width) for row in rows)
        offs = dict(re.findall(r'([xy])off\s+(-?\d+)', options))
        frames, speed, kind = self.anims.get(number, (0, 0, 0))
        picanm = (frames & 63 | (kind & 3) << 6 | (int(offs.get('x', 0)) & 255) << 8 |
                  (int(offs.get('y', 0)) & 255) << 16 | (speed & 15) << 24)
        return width, height, picanm, pixels


def read_art(data):
    _, _, first, last = struct.unpack('<4I', data[:16])
    n = last - first + 1
    xs = struct.unpack(f'<{n}h', data[16:16 + 2 * n])
    ys = struct.unpack(f'<{n}h', data[16 + 2 * n:16 + 4 * n])
    anims = struct.unpack(f'<{n}I', data[16 + 4 * n:16 + 8 * n])
    pos, tiles = 16 + 8 * n, {}
    for i in range(n):
        size = xs[i] * ys[i]
        if size:
            tiles[first + i] = (xs[i], ys[i], anims[i], data[pos:pos + size])
        pos += size
    return tiles


def write_art(first, tiles):
    last = first + TILES_PER_ART - 1
    row = [tiles.get(i, (0, 0, 0, b'')) for i in range(first, last + 1)]
    n = len(row)
    return (struct.pack('<4I', 1, last + 1, first, last) +
            struct.pack(f'<{n}h', *(t[0] for t in row)) +
            struct.pack(f'<{n}h', *(t[1] for t in row)) +
            struct.pack(f'<{n}I', *(t[2] for t in row)) + b''.join(t[3] for t in row))


def make_art(tm, base):
    """The base ART files of TILES with the mod's tiles in, and the boss's."""
    out = {}
    for number in sorted({t // TILES_PER_ART for t in TILES}):
        name = f'TILES{number:03d}.ART'
        tiles = read_art(base[name])
        for t in range(number * TILES_PER_ART, (number + 1) * TILES_PER_ART):
            tile = tm.get(t) if t in TILES else None
            if tile:
                tiles[t] = tile
        out[name] = write_art(number * TILES_PER_ART, tiles)
    name = f'TILES{BOSS_NEW // TILES_PER_ART:03d}.ART'
    if name in base:
        sys.exit(f'{name}: already in the base GRP')
    boss = {BOSS_NEW + i: tm.get(BOSS + i) for i in range(BOSS_TILES)}
    out[name] = write_art(BOSS_NEW, {n: t for n, t in boss.items() if t})
    return out


# --- scripts ---------------------------------------------------------------
def script_blocks(text):
    """The blocks of a CON script in order: (kind, name or tile, text)."""
    pattern = (r'^[ \t]*(?:(state)\s+(\w+)\b.*?^[ \t]*ends\b'
               r'|((?:user)?actor)\s+((?:enemy\w*\s+|notenemy\s+)?\d+)\b.*?^[ \t]*enda\b'
               r'|(action|move|ai)[ \t]+(\w+)[^\n]*)')
    for m in re.finditer(pattern, text, re.M | re.S):
        kind, name = [g for g in m.groups() if g is not None]
        yield kind, name.split()[-1], m.group(0)


def actor_scripts(mod, base_actors):
    """The actors of the episode's tiles, after everything they use."""
    blocks = list(script_blocks(strip_comments(
        (mod / 'cons/game.con').read_text(encoding='latin-1'))))
    named = {name: text for kind, name, text in blocks if not kind.endswith('actor')}
    wanted = {name for kind, name, _ in blocks if kind.endswith('actor') and
              (int(name) in TILES or int(name) == BOSS)}
    clash = {int(n) for n in wanted} & base_actors - {BOSS}
    if clash:
        sys.exit(f'actors already in the base GAME.CON: {sorted(clash)}')
    todo = [text for kind, name, text in blocks if kind.endswith('actor') and name in wanted]
    used = set()
    while todo:
        for name in re.findall(NAME, todo.pop()):
            if name not in used:
                used.add(name)
                todo.append(named[name])
    out = [text for kind, name, text in blocks
           if name in (wanted if kind.endswith('actor') else used)]
    text = '\n\n'.join(out)
    text = re.sub(NAME, lambda m: 'pnp_' + m.group(0), text)
    return re.sub(rf'^(useractor\s+\w+\s+){BOSS}\b', rf'\g<1>{BOSS_NEW}', text, flags=re.M)


def definitions(text, values):
    """{sound number: rest of its definesound line}"""
    out = {}
    for name, rest in re.findall(r'^\s*definesound\s+(\S+)\s+([^\n]+)', strip_comments(text), re.M):
        number = int(name) if name.isdigit() else values.get(name)
        if number is not None:
            out[number] = rest.split()
    return out


# --- maps ------------------------------------------------------------------
def map_parts(data):
    """Offsets of the sectors and sprites of a version 7 map, and their counts."""
    if struct.unpack('<i', data[:4])[0] != 7:
        sys.exit('not a version 7 map')
    pos = 20
    (sectors,) = struct.unpack_from('<H', data, pos)
    first_sector = pos + 2
    pos = first_sector + sectors * 40
    (walls,) = struct.unpack_from('<H', data, pos)
    pos += 2 + walls * 32
    (sprites,) = struct.unpack_from('<H', data, pos)
    return first_sector, sectors, pos + 2, sprites


def convert_map(data, move_sound):
    data = bytearray(data)
    first_sector, sectors, first_sprite, sprites = map_parts(data)
    for at in range(first_sector + 34, first_sector + sectors * 40, 40):
        (lotag,) = struct.unpack_from('<H', data, at)
        if 10000 < lotag < 16383:       # plays the sound lotag - 10000 once
            struct.pack_into('<H', data, at, 10000 + move_sound(lotag - 10000))
    for at in range(first_sprite, first_sprite + sprites * 44, 44):
        (picnum,) = struct.unpack_from('<H', data, at + 14)
        (lotag,) = struct.unpack_from('<H', data, at + 38)
        if picnum == BOSS:
            struct.pack_into('<H', data, at + 14, BOSS_NEW)
        elif picnum == MUSICANDSFX and lotag < 1000:    # (1000 on: an echo)
            struct.pack_into('<H', data, at + 38, move_sound(lotag))
    return bytes(data)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    mod, base_path, out_path = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    if not is_mod(mod):
        sys.exit(f'{mod}: not the Total Meltdown mod')
    base, base_size = read_grp(base_path)
    cons = {n: base[n].decode('latin-1').rstrip('\x1a\0') for n in
            ('GAME.CON', 'USER.CON', 'DEFS.CON')}
    values = {n: int(v) for text in cons.values() for n, v in
              re.findall(r'^\s*define\s+(\S+)\s+(-?\d+)', text, re.M)}
    tm_user = strip_comments((mod / 'cons/user.con').read_text(encoding='latin-1'))
    tm_sounds = definitions(tm_user, {})
    base_sounds = definitions(cons['USER.CON'], values)

    # Sounds: those only the mod has keep their number; the ones of the new
    # enemies and 2 ambient ones (333, 334) are other sounds on the PC.
    changed = set(range(316, 335))
    moved = {}

    def move_sound(number):
        if number in base_sounds and number not in changed:
            return number
        if number not in tm_sounds:
            return number
        if number not in moved:
            moved[number] = number if number not in base_sounds else \
                FIRST_FREE_SOUND + len(moved)
            if moved[number] != number and moved[number] in base_sounds:
                sys.exit(f'sound {moved[number]} is not free')
        return moved[number]

    out = {}
    levels = re.findall(rf'^\s*definelevelname\s+{MOD_VOLUME}\s+(\d+)\s+(\S+)\s+([^\n]+)', tm_user, re.M)
    names = []
    for level, name, rest in levels:
        target = f'E{VOLUME + 1}L{int(level) + 1}.MAP'
        source = mod / 'maps' / Path(name.lower()).name
        if not source.is_file():        # (the mod names 11 levels, 7 exist)
            continue
        out[target] = convert_map(source.read_bytes(), move_sound)
        names.append(f'definelevelname {VOLUME} {level} {target} {rest.strip()}')

    base_actors = {values.get(n, int(n) if n.isdigit() else -1) for n in re.findall(
        r'^\s*(?:actor|useractor\s+\S+)\s+(\S+)', strip_comments(cons['GAME.CON']), re.M)}
    actors = actor_scripts(mod, base_actors)

    def sound_command(m):
        number = int(m.group(2))
        if number in changed and 'null.wav' in tm_sounds[number][0]:
            return 'nullop'             # silent in the mod
        return m.group(1) + str(move_sound(number))

    actors = re.sub(r'\b((?:sound|soundonce|globalsound|stopsound)\s+)(\d+)',
                    sound_command, actors)
    out['GAME.CON'] = (cons['GAME.CON'] + '\n\n// Plug \'N\' Pray (tools/plugnpray.py)\n\n' +
                       actors + '\n').encode('latin-1')

    sounds = []
    for old, new in sorted(moved.items()):
        file, *rest = tm_sounds[old]
        sounds.append(f'definesound {new} PNP{old:03d}.WAV {" ".join(rest)}')
        out[f'PNP{old:03d}.WAV'] = (mod / file).read_bytes()
    songs = re.search(r'^\s*music\s+4\s+((?:\S+\.mid\s+)+)', strip_comments(cons['USER.CON']), re.M | re.I)
    music = [f'music {VOLUME + 1} {" ".join(songs.group(1).split()[:len(names)])}'] if songs else []
    # (CR LF: the game drops the last character of the names, the CR in its files)
    out['USER.CON'] = '\r\n'.join([cons['USER.CON'], f'definevolumename {VOLUME} {TITLE}',
                                   *names, *music, *sounds, '']).encode('latin-1')

    out.update(make_art(Tiles(mod), base))

    files = {**base, **out, 'GRPSIZE.N64': str(base_size).encode('ascii')}
    write_grp(out_path, files)
    added = sum(map(len, files.values())) - sum(map(len, base.values()))
    print(f'{mod}: {TITLE}, {len(names)} maps, {len(sounds)} sounds, '
          f'{added / 1e6:.1f} MB more -> {out_path}')


if __name__ == '__main__':
    main()
