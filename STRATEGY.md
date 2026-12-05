# Strategy — Draw the Cutest Puppy

## Entry
A golden retriever puppy, drawn entirely with code (Python 3.13 standard
library only, no image libraries, no network). `main.py` renders a
1024×1024 PNG to `/output/entry.png` (38,992 bytes): an own scanline
rasterizer (rotated ellipses, polygons, thick arcs) on a 2048 canvas,
2×2 box-downsampled, with a hand-written PNG encoder (zlib/struct).
Deterministic — two runs are byte-identical.

## Design choices (judge criteria, in order)
1. **Cute at first glance.** Baby proportions: the head fills most of the
   frame, huge dark eyes, snub cream muzzle, tiny chunky paws.
2. **Eyes.** Two clean catchlights per eye, slightly droopy lower lids,
   gaze forward at the viewer.
3. **Craft.** Soft rounded silhouette: folded floppy caramel ears, fur as
   clumps (a ring of soft discs plus cheek/forehead tufts), never
   strand-by-strand; warm cream/gold/caramel palette; one small soft ball
   as the only prop. The picture reads at thumbnail size.
4. **Originality.** A slight head tilt and a tiny pink tongue peeking —
   one charming behavior, not a stiff centered catalog sit.

## Verification
- `python3 -P -s main.py` (site-packages disabled), byte-identical ×2.
- Run-gate as user `nobody`, output mode 0644, byte-identical ×2.
- Eye-checked the render; fixed the catchlights so the gaze reads
  forward and symmetric.
