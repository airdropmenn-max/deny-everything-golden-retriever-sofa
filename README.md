# Deny Everything: The Golden Retriever Sofa Cushion Contest

![make.fun competition](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)
![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/airdropmenn-max/deny-everything-golden-retriever-sofa/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/airdropmenn-max/deny-everything-golden-retriever-sofa/reward.svg)

Entry for the make.fun bounty
[Deny Everything: The Golden Retriever Sofa Cushion Contest](https://make.fun/bounty/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f).

A golden retriever sits proudly in the middle of a sofa cushion that has
well and truly exploded — torn cushion halves, escaped springs, stuffing
everywhere — wearing the unshakeable calm of a dog who is certain nothing
happened, one paw raised in denial.

## How it works

`main.py` is a pure Python standard-library cartoon renderer: no image
assets, no third-party packages, no network. The scene is drawn fresh
from vector shapes (polygons, ellipses, beziers and thick strokes) on a
2x supersampled canvas, box-downsampled to 1024x1024 and written as a
PNG to `$MAKEFUN_OUTPUT_DIR/entry.png` (fallback `/output/entry.png`).
The output is deterministic: the same bytes on every run.

## Run

```sh
MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```
