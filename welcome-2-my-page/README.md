# Welcome 2 My Page

An original 3D loop: Shapur I, the third-century Sasanian king of kings, as a painted marble statue who has come to
life on somebody's terrible 1990s homepage. He dances; a torch, a globe, a lava lamp, a jelly, two dice and a rubber
duck in sunglasses do their best to keep up.

Four seconds, eight beats at 120 BPM, 120 frames at 30 fps, rendered in Cycles. Everything is modelled, rigged and
animated in code. `concept/concept.webp` is the generated concept art the look was aimed at.

| Path | What |
|---|---|
| `blender/welcome_2_my_page.blend` | The built scene. Open it in Blender 5.2 to look around |
| `blender/build.py` | Builds the scene from the scripts, saves it, and renders test stills |
| `blender/page.py` | The page, its title, the lights and the corner camera |
| `blender/props.py` | The clip art |
| `blender/king.py`, `parts.py`, `stone.py` | Head, beard, crown, hands, boots, ribbons, plinth, marble |
| `blender/king_rig.py` | His skeleton and his routine |
| `blender/garments.py`, `cloth.py` | Tunic, trousers, sleeves, jewels and cloak, and the cloth simulation |
| `blender/kit.py` | Tempo, materials, mesh builders, keyframe helpers |
| `blender/render.py` | Renders the saved `.blend` |
| `export.py` | Frames to MP4, WebP and GIF, with a check of the loop's seam |

## The costume

Taken from the description of
[Shapur's victory relief at Naqsh-e Rostam](https://en.wikipedia.org/wiki/Shapur_I%27s_victory_relief_at_Naqsh-e_Rostam):
the crown of battlements under a great globe, the curly ringed beard, necklace and earrings, the belted and pleated
tunic, trousers gathered at the ankle, a billowing cloak held at the chest by two rings, and long pleated ribbons.

Artistic licence: the ribbons fly, where the relief has them hanging down his back; the ring is shown as a real gold
ring round the beard; and the colours, pearls, turquoise, jewelled borders, boots and plinth are invented.

## How the loop closes

- Every motion is a function of the beat, and completes a whole number of cycles in eight beats.
- The clip art holds each drawing for three frames, like a cheap GIF. The king moves on every frame.
- The tunic and cloak are really simulated, in a light wind, over two loops. The second is kept, and its last 24 frames
  fade into the end of the first, which leads straight into the kept loop's frame 1. The result is baked to shape keys
  and cached in `render/`. Changing the rig or the clothes simulates again (about a minute).
- The simulation never falls exactly the same way twice, so a fresh build drapes the cloak a little differently from the
  GIF. The tracked `.blend` holds the drape the GIF was rendered from.

## Run

From the repository root, with `blender` as the Blender 5.2 executable:

```bash
blender --background --factory-startup --python welcome-2-my-page/blender/build.py -- --save welcome-2-my-page/blender/welcome_2_my_page.blend
blender --background welcome-2-my-page/blender/welcome_2_my_page.blend --python welcome-2-my-page/blender/render.py -- --range 1 120 1 --percent 160
python welcome-2-my-page/export.py --check
```

For a quick look at one pose: `build.py -- --still 16 --samples 32 --percent 50`. For a close-up of the king, add
`--look X Z SIZE`. Rebuilding overwrites changes made by hand in the `.blend`, so save those under another name.
