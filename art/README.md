# Making models

Read `docs/STYLE.md` first: a child's desk late at night, every object a chunky, lovingly handmade toy. Then look at the
reference pieces: `art/props/books.py`, `art/props/desk.py` (code) and `art/build/preview/*.png` (renders). New models must
look as if the same person made them.

## How it works
1. A prop is a Python function in `art/props/<group>.py` marked `@prop("name")`. It returns a list of Blender objects.
   `art/shapes.py` has the building blocks (box, lathe, prism, tube, stitches, cut, copy, move...), `art/mats.py` the
   materials (wood, painted, cloth, felt, paper, pages, card, cork, terracotta, enamel, glaze, wax, metal, sugar, yarn, flat).
2. Printed or painted artwork (labels, patterns, lettering) is drawn in `art/printed/<group>.py` with `@decal(name, w, h)`
   and put on with `Decal(...)`. Draw it with `python art/decals.py <decal names>` (system Python, not Blender).
3. Build: `sh art/bl.sh art/make_props.py -- <names> [--fast]`. It bakes all materials into textures, writes
   `web/assets/props/<name>.glb`, prints how well the model fits its collision shape, and renders the finished file from
   four sides to `art/build/preview/<name>.png`. **Look at that picture every time** and compare it with the reference pieces.
4. Organic shapes: sculpt with `art/sdf.py` in the system Python (see `art/hamster_shape.py`), save an .npz to `art/build/`,
   load it with `mesh_obj` from `art/blib.py`.

System Python: `C:/Users/ziwei/AppData/Local/Programs/Python/Python312/python.exe` (numpy, scipy, scikit-image, PIL).
Set `BL_THREADS=3` when others are working at the same time.

## Rules
- Units: 1 = one ball = 3.5 cm. z up, origin at the centre of the base, front towards -y (that is where the player looks
  from, about 40 degrees from above). `maps/models.json` has the collision shape; the balls roll on that, so the surface of the
  model must follow it within about 0.06, above all on top. Small soft or decorative bits may stick out more. The fit report
  tells you where.
- **No coplanar or intersecting faces that show**: two boxes with a common face bake as black squares. Merge the outline
  (`prism`) or leave a height difference of at least 0.02.
- Every edge rounded, 0.04-0.12. Chunky over delicate: nothing thinner than 0.04.
- Muted colours for set dressing (saturation under 55 %). Full colour only for things that matter in play.
- 1,500 to 9,000 triangles per prop, 512-1024 textures (2048 for the boards you play on, with `ground=True`).
- Three to five ideas per prop: a main shape, a second material, a printed or painted detail, a sign of use (a chip, a stain, a
  bent corner), one tiny joke. A bare primitive with a material is not finished.
- No real brands, no screens or phones, nothing glossy-plastic. Invented names are warm and a bit cheeky.
- Surfaces you play on must stay calm and fairly dark, so that cream seeds, a ginger hamster and a blue rival stand out: pattern
  contrast low, nothing on them that could be mistaken for a seed.
- Only touch your own files (`art/props/<group>.py`, `art/printed/<group>.py`, your outputs). If a shared helper lacks something, add
  the helper to your own file.
