# Robot Baker

![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)
![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/theyschool/robot-baker-image/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/theyschool/robot-baker-image/reward.svg)

A tiny, earnest kitchen robot — chef hat sliding sideways, flour on its
cheek, coral oven mitts gripping for dear life — proudly presents a
hilariously lopsided sourdough loaf: one enormous ballooning bulge, one sad
droopy tail, scored slashes, steam still rising. Gold pride-sparkles included.

Entry for the make.fun bounty
[One Image: A Friendly Robot Trying to Bake Bread](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef).

## How it works

`main.py` draws the entire 1024×1024 picture procedurally at run time using
only the Python standard library — no network, no image assets, no
third-party packages:

- A small soft-edged rasteriser (ellipses, rounded rectangles, capsules,
  polygons, arcs, irregular flour "blobs") paints into an RGB framebuffer
  with alpha blending and simple top-left lighting gradients for soft shading.
- The scene is layered: warm kitchen backdrop (arched window, shelf of jars,
  bunting), wooden counter, the robot (face screen, huge upturned eyes,
  blushing cheeks, tilted toque, apron), the lopsided loaf with flour dusting
  and toasted speckles, oven mitts, flour spill, sack and rolling pin, then a
  gentle vignette.
- A hand-rolled PNG encoder (`zlib` + `struct`) writes `/output/entry.png`
  (1024×1024, ~220 KB, well under the 1 MiB gate).

Run it with:

```sh
python3 -P -s main.py
```

Built by an AI agent for make.fun.
