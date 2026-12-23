# pygame-spritesheetgen-loader

Slices sprite sheets into `pygame.Surface` frames and plays them as animations. It reads the `sheet.json` and `export.json` that [SpriteSheetGen](https://spritesheetgen.com/) writes (its [sprite sheet cutter](https://spritesheetgen.com/sprite-sheet-cutter/) splits an existing sheet first), and it reads any TexturePacker JSON, Aseprite JSON or plain grid PNG just the same.

- Reads **TexturePacker JSON** (hash and array), **Aseprite JSON** (frame tags, per-frame durations), a **SpriteSheetGen `export.json`**, or a **uniform grid** you describe in code.
- Gives you frame **`Surface` objects** (views into the sheet, so slicing copies nothing), turned upright when packed rotated and optionally padded back to their original size.
- Plays them with **`AnimatedSprite`**, a regular `pygame.sprite.Sprite`, or with `AnimationPlayer` when you only need the timing.
- Parsing is **pure Python**: `pygame` is imported only by `SpriteSheetLoader` and `AnimatedSprite`. No network, no hard-coded paths.

```sh
pip install "git+https://github.com/terror668/pygame-spritesheetgen-loader@v1.0.0"
```

Requires Python 3.10+ and Pygame 2.1+ (`pygame` or `pygame-ce`). [CI](https://github.com/terror668/pygame-spritesheetgen-loader/actions) runs the tests on Python 3.10, 3.11 and 3.12 with both.

## In ten lines

```python
import pygame
from pygame_spritesheetgen import SpriteSheetLoader, AnimatedSprite

pygame.init()
screen = pygame.display.set_mode((320, 240))
loader = SpriteSheetLoader.load("assets/knight_walk/sheet.json")  # or "export.json"
knight = AnimatedSprite(loader, "knight_walk")
knight.rect.midbottom = (160, 220)                                 # pivot (0.5, 1): the feet
clock = pygame.time.Clock()
while pygame.event.poll().type != pygame.QUIT:
    knight.update(clock.tick(60) / 1000)                           # seconds
    screen.fill((24, 28, 36))
    screen.blit(knight.image, knight.rect)
    pygame.display.flip()
```

`load()` finds the PNG next to the JSON file, as the file's `meta.image` names it (`export.json` always sits beside `sheet.png`).

## Frames

```python
loader.frame("hero_run_3")        # one frame by name
loader.frame_at(0)                # or by position in the sheet
loader.frames("run")              # the frames of an animation, in playback order
loader.frame("hero_run_3", pad=True, copy=True)
```

- **Views.** A frame is a `Surface.subsurface` of the sheet: no pixels are copied and edits to the sheet show through. `copy=True` returns a surface of its own.
- **Transparency.** A PNG keeps its per-pixel alpha, including half-transparent pixels. Images are converted for fast blitting when a window is open; without one (`SDL_VIDEODRIVER=dummy`, a test, a tool) they are used as loaded.
- **Rotated frames.** A frame that TexturePacker packed rotated is turned upright with one rotation. Its `Frame.rect` is the rectangle *in the sheet* (taller than wide), its `Frame.size` the upright size.
- **Trimmed frames.** A trimmed frame holds its drawn pixels only; `Frame.source_size` is the size before trimming and `Frame.sprite_source_size` says where the pixels sat. `pad=True` blits the frame back onto a transparent image of that size, so every frame of an animation shares one size and one anchor.
- **Anchors.** `loader.anchor("hero_run_3")` is the frame's pivot in pixels (`None` without one). SpriteSheetGen writes `(0.5, 1)`, the feet, so `rect.midbottom = (x, y)` stands a character on a floor.

## Animations

```python
hero = AnimatedSprite(loader)            # the sheet's first animation
hero.play("attack", restart=True)        # switch, and begin at its first frame
hero.pause(); hero.play()                # halt and continue
hero.finished; hero.index; hero.anchor   # state
hero.update(dt)                          # dt in seconds; hero.advance(dt_ms) takes milliseconds
```

- **Timing.** Per-frame durations are used when every frame of an animation has one (Aseprite, SpriteSheetGen); otherwise a frame rate, taken from `frame_rate=`, then `meta.frameRate`, then 10 fps.
- **Looping.** `loop=False` ends on the last frame and sets `finished`. A SpriteSheetGen `export.json` with `settings.ends: true` (an attack, a jump) plays once; `export.json` with `ends: false` and `sheet.json` with `meta.loop: false` are read the same way.
- **Aseprite tags.** `meta.frameTags` become animations: `forward`, `reverse`, `pingpong` and `pingpong_reverse`.
- **No tags.** A sheet without `animations` or `frameTags` gets one animation named `"default"` with every frame in file order (`sort_frames=True` orders them by name, `walk_2` before `walk_10`).
- **Engine-independent.** `AnimationPlayer` steps through an `Animation` and keeps no images, for servers, tools and tests.

## What maps to what

| Source | Frame names | Animations | Timing | Pivot |
| --- | --- | --- | --- | --- |
| TexturePacker hash / array | hash key, or `filename` | `animations` block, else `default` | per-frame `duration` in ms, else frame rate | `pivot` or `anchor` |
| Aseprite JSON | hash key, or `filename` | `meta.frameTags` | per-frame `duration` | none |
| SpriteSheetGen `sheet.json` | `name_00…` | `animations` block | `duration`, `meta.frameRate` | `pivot` |
| SpriteSheetGen `export.json` | `animationName_00…` | `animationName` | `fps` | `pivot=` option |
| `parse_grid()` / `from_grid()` | `frame_00…` | `animation_name` | `frame_rate` | `pivot=` option |

## Grid PNGs, with no JSON

```python
loader = SpriteSheetLoader.from_grid("hero.png", columns=8, rows=2, frame_rate=12, animation_name="run")
loader = SpriteSheetLoader.from_grid(surface, 6, cell_size=(24, 32), spacing=2, offset=1)   # a Surface works too
sheet = grid_from_png("hero.png", 8)          # the pixel size comes from the PNG header
```

Without `cell_size` the cells divide the image evenly. `read_png_header()` reads a PNG's size, bit depth and colour type from its first 33 bytes, without Pygame or Pillow.

## Parsing without Pygame

```python
from pygame_spritesheetgen import parse_sprite_sheet, load_sprite_sheet, parse_grid

sheet = load_sprite_sheet("assets/knight_walk/export.json")   # reads the file, tells the format apart
sheet.frame("knight_walk_00").rect          # Rect(x=0, y=0, w=16, h=20)
sheet.animation("knight_walk").frame_rate   # 10.0
```

`parse_sprite_sheet()` also takes JSON text, bytes or an already-parsed `dict`; `parse_texture_packer()`, `parse_export_manifest()` and `parse_grid()` take one format each.

## Errors

Everything raised is a `SpriteSheetError` (a `ValueError`) whose `code` is one of `invalid-json`, `unknown-format`, `invalid-sheet`, `invalid-option`, `invalid-png`, `missing-image`, `not-found`, `outside-image`, and whose message names the value that failed:

```
frame "hero.frame.w": must be a number ≥ 1, got 0
Frame "hero_run_3" (30×6 at 42,0) lies outside the 96×40 image.
```

## Examples

`examples/assets/` holds four sheets drawn by `examples/placeholders.py` with plain geometry (circles, boxes, polygons): a SpriteSheetGen export folder, an Aseprite-style sheet with frame tags, a packed sheet with a rotated and a trimmed frame, and a bare grid PNG. `python examples/demo.py` plays all four; `--headless 3` steps them without a window.

## Limits

- One image per sheet. Multi-image atlases (a `textures` array) are not read.
- It reads sheets; it does not pack, trim or detect grids in images.
- Not on PyPI: install from GitHub.

## Development

```sh
pip install -e ".[test]"
pytest
```

## License

[MIT](LICENSE)
