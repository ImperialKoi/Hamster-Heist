# Style guide: "Handmade Midnight"

**One sentence:** a child's desk late at night, where every object looks like a chunky, lovingly handmade toy, lit by a
warm lamp against cool moonlight.

Everything the player sees or hears follows this: models, menus, scoreboard, text, sound. Before adding anything, ask:
*could this object be sitting on that desk?* If not, redesign it until it could.

## 1. Shape: cartoonish proportions
- **Chunky and rounded.** Exaggerate thickness by 20-40 % over reality. Books are fat, pencils stubby, mugs squat.
- **No sharp edges.** Every edge has a visible bevel that catches light: 0.04-0.12 units on props (ball diameter = 1).
- **A little wonky.** Hand-made things are not perfect: covers bulge slightly, stacks are a few degrees off, paint lines
  waver. Collision shapes stay exact; wobble at most 0.03 units.
- **Readable silhouettes.** Each prop must be recognisable as a black shape at 60 pixels.

## 2. Material: natural, touchable
| Use | Materials |
|---|---|
| Characters | plush fur, felt, glass-bead eyes |
| Props | painted or oiled wood, paper, cardboard, cloth book covers, cork, terracotta, enamelled tin, wax, brass, wool |
| Special | sugar-coated gumdrops, clear blown glass (the balls, the jars) |
| Never | chrome, neon, glossy plastic gadgets, holograms, photoreal dirt, brand names, readable real-world logos |

- Texture detail is broad and hand-made: brush strokes, wood grain, felt fibres, paper tooth. No noise for its own sake.
- Roughness is mostly 0.5-0.9. Only glass, eyes, enamel, wax and varnish shine.
- **No phones, screens or calculators.** They break the spell. (Ramps are a wooden ruler board and a folded card box.)

## 3. Light and colour
- Two lights tell the story: **lamp** amber `#ffcf8f` from the back left, **moon** blue `#8fa8e8` through the window.
  Shadows are blue-violet, never grey or black.
- As a match runs, the window goes from night to pink dawn: the sky *is* the clock.

| Name | Hex | Used for |
|---|---|---|
| Paper | `#F6EBD3` | UI cards, page edges, light fur |
| Ink | `#2B2A3A` | text, outlines, night |
| Walnut | `#8A5A3B` | the desk, wood |
| Ginger | `#E08A3C` | **you** (player 1): ball trim, nest, arrows, score |
| Bluebell | `#5B7FC7` | **the rival** (player 2): the same things |
| Berry | `#B8406A` | berries, danger, "spill" |
| Leaf | `#7E9F5B` | success, done |
| Butter | `#F2C250` | highlights, records, sunrise |
| Terracotta | `#C4694A` | pots, accents |
| Clay | `#D9C3A0` | cork, cardboard, neutral props |

- Set dressing stays muted (saturation below 55 %). **Only things that matter in play get full colour**: hamsters, nests,
  seeds, berries, walnut, gumdrops, the cat's paw warning.
- Ginger and Bluebell also differ in brightness and shape (stripe vs. star on the ball), so colour-blind players can
  tell them apart.

## 4. Scale
1 unit = one ball = about 3.5 cm. A pencil is 0.35 thick (chunky), a book 0.8-0.9, a mug 2.6 tall and 2.6 wide, an upturned
flowerpot 2.4 tall. Things beyond the desk (window, bed, shelf, cat) are huge, soft and slightly out of focus.

## 5. Interface: stationery from the same desk
- **Cards and panels**: index cards and torn notebook paper with paper texture and a soft contact shadow, held by washi
  tape or a brass pin. Slightly rotated (1-2 degrees), never floating glass.
- **Buttons**: paper tags or painted wooden tiles. Hover lifts them, press squashes them.
- **Scoreboard**: two shopping lists, "Winter pantry", one per hamster. Each item has a drawn row that gets ticked off
  with a pencil stroke. The timer is a small paper sun rising over the desk edge.
- **Icons are renders of the real 3D models** (seed, berry, walnut, paw, ball), never generic icon fonts or emoji.
- **Headline type**: rounded, heavy, friendly (Baloo 2). **Notes**: handwriting (Patrick Hand). Two fonts, no more.
- **Words**: short, warm, a bit cheeky, sentence case. "Pantry full!", "Raided!", "Butterpaws." No jargon, no "GG".
- Call-outs in play are rubber-stamp marks: one or two words, slammed on, gone in a second.

## 6. Motion
Springy and physical. Squash and stretch on landing, cheeks jiggle, paper slides and settles, stamps thump. Nothing fades
linearly, nothing glows for no reason.

## 7. Sound
Made of the same materials: glass marble on wood, paper rustle, wooden clacks, a cork pop for picking up, coins of seed
shells in a jar for storing, kalimba and music box for melodies, a purr when the cat is near. No synth lasers, no whooshes.

## 8. The cast
- **You**: ginger hamster, ginger trim. **Rivals**: each AI rank is its own hamster with its own coat and one handmade
  accessory (knitted beanie, paper boat hat, button eyepatch, felt scarf, tin-foil crown).
- **The cat**: a huge soft black shape with butter-yellow eyes in the dark beyond the desk. Its paw is black plush with
  berry-pink felt toe beans. Funny first, scary second.
