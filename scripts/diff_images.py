"""Compare two images pixel by pixel (used in the terminal demo)."""
import sys

import numpy as np
from PIL import Image

a = np.array(Image.open(sys.argv[1]).convert("RGB")).astype(int)
b = np.array(Image.open(sys.argv[2]).convert("RGB")).astype(int)
d = np.abs(a - b)
print(f"Image size            : {a.shape[1]} x {a.shape[0]}")
print(f"Colour values changed : {int((d > 0).sum()):,} of {d.size:,} ({(d > 0).mean():.4%})")
print(f"Largest change        : {int(d.max())} (out of 255)")
