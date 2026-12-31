# Where the code comes from

`src/engine` and `src/game` come from **Chocolate Duke3D**
(https://github.com/fabiensanglard/chocolate_duke3D, commit `1cfa190`, 2019-03-08),
the Duke Nukem 3D v1.5 source code released by 3D Realms in 2003, cleaned up and ported
to SDL.

To see what changed from the original, compare with that commit: every N64 adaptation is
marked with `PLATFORM_N64` / `N64`.

## Licenses

- Game code (`src/game`): **GPL v2 or later** (3D Realms).
- Build engine (`src/engine`): **Ken Silverman's license**, see `BUILDLIC.TXT`.
  It only allows distributing derived works **for free and over the Internet**
  (no sales and no physical cartridges) and requires keeping its copyright notices.
- The game data (`DUKE3D.GRP`) is **not** free and is not included.
- "powered by libdragon" intro (`src/n64/n64_intro.c`, `assets/intro/*.png`): MIT,
  N64brew-GameJam2024 via lambertjamesd/n64brew2025, ported from the N64 Doom port.
- SoundFont `assets/soundfont/SC-55-SoundFont-v1.2a1.sf2`: samples of the Roland SC-55
  Sound Canvas (its own notice: "Roland Corporation (C) 1991"), fixed by Triaxis. It comes
  with no license; see `assets/soundfont/README.md`.

## Original files not compiled on the N64

| File | Replaced by |
|---|---|
| `engine/display.c` (SDL driver) | `n64/n64_display.c` |
| `engine/mmulti.c` (UDP/enet networking) | nothing: no networking (`USER_DUMMY_NETWORK`) |
| `engine/unix_compat.h` | `engine/n64_compat.h` |
| `game/audiolib/fx_man.c`, `multivoc.c`, `mv_mix.c`, `mvreverb.c`, `dsl.c`, `ll_man.c`, `nodpmi.c`, `user.c` (CPU mixer + SDL_mixer) | `n64/n64_fx.c` (`FX_*` API on top of the libdragon RSP mixer; only `pitch.c` is used) |
| `game/audiolib/usrhooks.c` | duplicate of functions in `game/sounds.c` |
| `game/midi/sdl_midi.c` (not copied) | `n64/n64_music.c` (libdragon MID64 + SF64 SoundFont) |
| `game/dukeunix.h` | `game/duken64.h` |

`n64/SDL.h` replaces the few SDL calls left in the game with empty functions.

## Changes to the original code

- `engine/engine.c`: `transluc` is read as bytes (before, as byte-swapped `int32`, which
  corrupted it on big-endian).
- `engine/tiles.c`: texture cache limited to `N64_TILE_CACHE_SIZE`; the ART headers are
  read at once and decoded in memory (before, thousands of 2-4 byte reads).
- `game/gamedef.c`: the CON compiler looks up keywords and labels with hash tables
  (`con_keyword_first`, `con_label_first`) instead of walking the lists with `strcmp` on
  every word: compiling GAME.CON goes from 6.7 s to 0.3 s on the N64, with the same result.
- `engine/filesystem.c`: no GRP CRC (avoids reading ~26 MB at boot and a 1 MB buffer).
- `engine/build.h`: smaller `MAXXDIM`/`MAXYDIM`.
- `game/game.c`: the GRP is looked up in `rom:/`, with no executable CRC and no keyboard
  prompts.
- `game/global.c`: `Error()` shows the message on screen; empty `_dos_findfirst`.
- `game/audiolib/multivoc.c`, `game/sounds.c`: VOC/WAV headers read byte by byte as
  little-endian (before: misaligned 16/32-bit reads, which the VR4300 does not allow).
- `game/config.c`: on the N64, 8 voices at 22,050 Hz (Chocolate forced 32 at 44,100 Hz)
  and no 0.75 s wait when reading the configuration.
- `game/game.c`: the episode 1 ending animation read past the end of the `bossmove` array.
- `game/game.c` (`spawn`, `WATERDRIP`): a drip with no parent sprite (`j = -1`) read
  `sprite[-1].statnum`.
- `game/actors.c` (the crane): it played the grunt of `ps[p]` before setting `p`, which
  could read any address.
- `game/gamedef.c` (`loadefs`): the CON text was ended by cutting its last two bytes (a
  DOS CR LF); a file ending in `ends` followed by a single LF, or by nothing, lost part of
  the keyword. Now only trailing blanks, line ends and `^Z` go (same result for the CR LF
  files of the original and the expansions).
- `engine/engine.c` (`clippoly`): the left-edge pass of the textured map's polygon clipping
  copied the next point instead of the current one (a Chocolate Duke3D slip; BUILD and the
  other three passes take the current one): every sector cut by the left edge of the screen
  was drawn as wrong triangles, leaving black gaps and painting over its neighbours.
- `game/actors.c` (`movesprite`): the snowflakes of Nuclear Winter's falling snow
  (`NWSNOW.CON`, the CON label `SNOWFLAKE`, read in `game/gamedef.c` after compiling) move
  straight, through openings into the next sector but never through walls, instead of with
  `clipmove`: as actors moved like monsters, the snow alone took up to ~60 ms per frame.
  So do the invisible clouds that drop them (`SNOWMAKER`), except through openings whose
  floor or ceiling is in the way.
- `game/actors.c` (`movefta`): a sleeping enemy looks for the point near the player it
  checks starting from the player's sector, not its own, and the second, identical search
  is gone: each one went through every sector of the map (up to ~20 ms per frame in Life's
  A Beach). The random numbers drawn are the same.
- `game/sounds.c` (`loadsound`): only sounds over 160 KB play straight from ROM (64 KB
  before): streamed 8-bit sounds make the mixer split its work into rounds of ~60 samples
  for every channel, and Life's A Beach's ambient loops doubled its CPU time.
- `game/actors.c` (`moveeffectors`, SE 24 conveyors and SE 14 trains): what they carry is
  looked for in its sector and the ones around it (`n64_updatesector_near`), not through the
  whole map: objects pushed into a wall, and the trains' own pivot sprite in Duke It Out In
  D.C., are outside every sector, and `updatesector` searched every sector for them every
  tick (13 ms per frame on D.C.'s E3L4).
- `game/premap.c` (`enterlevel`): the frame after a level is entered is not shown. The menus
  start a game from inside `menus()` and go on drawing themselves: the skill menu came back
  for about a second between the "ENTERING" screen and the level. It also frees the main
  menu's background picture (64 KB, more with an add-on's), loaded again by the next menu:
  kept for the whole game, it left E1L3, reached from the menu, out of memory.
- `game/gamedef.c` (`compilecons`): when a CON script does not compile, the error screen
  shows its first error and the file it is in (only the log saw them), and a missing
  include file no longer gives an empty error screen.
- `game/game.c` (`coolgaugetext`): the item selector is drawn by the RDP like the weapon,
  after it: with the full status bar (drawn on the CPU) it came out behind the weapon.
- `game/game.c` (`faketimerhandler`): at most two game tics wait for the next frame; past
  that the game slows down (below ~15 fps) instead of running more tics in each slow frame.
- `game/premap.c`: the map shows what the player has seen (Build's `automapping`), not only
  the sectors walked through and next to them, as Duke did.
- `game/gamedef.c` (`ifhitspace`), `game/game.c`: a dead player restarts with the fire button
  too (a new press after the death), and quote 13 reads "PRESS FIRE TO RESTART LEVEL".
- `game/types.h`: `true`/`false` defined as in `<stdbool.h>` (same values), which some
  files include as well.
- `engine/fixedPoint_math.c`: `clearbufbyte` repeats the pattern in the machine's byte
  order (it assumed little-endian: on the N64 the wall column limits, `mostbuf`, had their
  bytes swapped and pieces of wall showed up where they should not).
- `int32` passed as `short*` (only works on little-endian): `game/gamedef.c` (`pushmove`
  when an actor falls: dead enemies ended up outside their sector) and the volume, screen
  size and brightness bars of `game/menues.c` (`bar32`).
- Saved games on the N64 (`game/menues.c`, `game/config.c`, `engine/filesystem.c`): files
  in `save:/` (FlashRAM, `n64/n64_savefs.c`); without the compiled CON script (it is
  recompiled at boot; the CON CRC is part of the version, `SAVE_BYTEVERSION`); only the
  walls and sectors in use; free sprites and actors zeroed; `dfwrite`/`dfread` keep the
  delta encoding but without the LZW (misaligned reads). Two slots (`N64_SAVE_SLOTS`):
  what the 128 KB hold.
- `game/menues.c`: "SAVING..." and "LOADING..." are shown while a game is saved or loaded
  (`n64_busy_message`), and the menus' questions name the controller's buttons (`YES_NO_TEXT`).
- Settings on the N64 (`game/config.c`, `game/game.c`): there is no `DUKE3D.CFG`; the
  menu settings (volumes, brightness, screen size, aiming...) are kept in
  `save:/settings.dat`, written when the menus change page or close and something changed
  (`CONFIG_N64PollSettings`, after each `menus()`). The Video setup adds FPS LIMIT (30 fps,
  on by default, `n64_set_fps_limit`).
- A fifth episode (`MAXVOLUMES` in `game/duke3d.h`: `game/global.c`, `game/gamedef.c`,
  `game/menues.c`, `game/game.c`): Plug 'N' Pray, which `tools/plugnpray.py` adds to the base
  GRP. It exists if the scripts name it (`volume_names[4]`): then the episode menu has it,
  version 1.4 is recognized in spite of the longer scripts, and `dobonus` ends it with a
  screen of its own.
- `game/actors.c` (`checkavailweapon`): on the N64, a weapon out of ammo gives way to the
  one held before it (`n64_track_weapon`), not to the first of the weapon order with ammo.
- `game/actors.c` (`movestandables`, `CRANE`): Chocolate Duke3D lost the move of the
  original (`IFMOVING`) in states 1 and 6 of the crane, which then never left its place
  (E1L4, the crane over the conveyor belt: the level could not be finished). `ssp` again.
- `game/sounds.c`: `xyzsound` kept the pitch range in `cx`, the listener's position, which
  it still used afterwards: sounds started panned to the wrong side. A loop refused because
  it was already playing no longer keeps a lock on its sound. On the N64 the callback knows
  which voice ended (`n64_fx_ended_voice`), so exactly that instance leaves the list, once:
  the original took off the last one, and `stopsound` did it twice.
- `game/config.c` (`readsavenames`): a save of another version was left open, with its
  40-50 KB in memory.
- `game/gamedef.c` (`furthestangle`, `furthestcanseepoint`): the angle is counted in an
  `int32_t`; a `short` wrapped around without end with large angles.
- `engine/filesystem.c`: `kopen4load` read before its table with every slot taken, `kread`
  past the end asked for a negative length and `SEEK_END` ignored the offset.
- `game/game.c` (`animatesprites`): an actor's current action was recognized with
  `t4 > 10000`, which on the N64 (addresses 0x80xxxxxx, negative as `int32`) was never
  true: action frames (walking, dying...) were not applied. Now it checks that the address
  is inside `script[]`.
- `game/animlib.c` (ANM animations): headers and page tables converted from little-endian
  when loaded, and misaligned 16-bit words read byte by byte.
- `engine/engine.c` (`wallscan`) and `game/game.c` (`displayrooms`): on the N64 the RDP
  draws the main view's walls and sky (`n64_rdpscan`, `n64/n64_columns.h`): they are
  recorded per column, the RDP marks their holes in the 8-bit buffer and textures them when
  presenting. Several drawing functions wait for the RDP (`n64_wait_rdp`) because sending
  the frame no longer waits for it.
- `engine/engine.c` (`dorotatesprite`, `drawsprite`, `drawmasks`) and `game/game.c`
  (`displayrooms`, `displayrest`): on the N64 the RDP draws over the frame the unrotated
  (or half-turned, i.e. mirrored) 2D sprites (weapon, crosshair, menus, HUD) and the face
  sprites nearer than every masked wall and than the wall or floor sprites they share
  columns with, clipped per column (`n64/n64_overlay.h`). Also the ANM animations
  (`game/menues.c`, `playanm`) and the screen tilt (`displayrooms`, `n64_view_tilt`), which
  the original did by rendering to a tile and rotating it on the CPU.
- `engine/engine.c` (`drawsprite`, `drawmasks`): opaque wall sprites (fences, signs) that no
  nearer sprite drawn on the CPU overlaps are drawn by the RDP over the frame, as masked
  columns (`n64_maskwallscan_rdp`, `n64_overlay_columns_begin`) instead of `maskwallscan`.
  Masked walls as well (`drawmaskwall`): on the N64, `drawmasks` first works out the order
  in which the original interleaves sprites and masked walls, then sends to the RDP each
  one that nothing drawn on the CPU after it covers (`n64_drawmasks_ordered`), and that
  still fits in the overlay (`n64_overlay_room`): one refused while drawing came out under
  what the RDP drew from farther away (D.C.'s helicopter over the fence in front of it).
- `engine/tiles.c`: on the N64, textures are written back from the CPU cache when loaded,
  and the cache starts on a 16 byte boundary (the RSP mixer plays the sounds in it from
  there, and 8-bit samples not aligned to 16 crackle).
- `game/game.c`: demos disabled on the N64 (their reader puts bytes and `short`s into
  `int32` fields, and the recorded input is little-endian).
- `game/premap.c`: the wait for the skill voice to end keeps the audio running
  (`getpackets()`); it used to be an empty loop that never ended on the N64.
- `engine/draw.c`: the inner loops copy globals into local variables (the `uint8_t*` could
  point to any global and forced re-reading them on every pixel); the `pixelsAllowed` debug
  counter does not exist on the N64.

## Changes to libdragon (submodule)

- `src/audio/mixer.c` (`mixer_ch_apply_freq`): a frequency above the channel's limit is
  clamped to the limit instead of aborting. The music synthesizer (`sf64_synth`) goes over
  it on some high notes with a pitch envelope (e.g. the episode 3 music), and raising the
  limit of the music channels would cost ~800 KB of RAM. After changing it:
  `libdragon install`.
