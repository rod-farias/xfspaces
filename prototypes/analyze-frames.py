#!/usr/bin/env python3
"""Analiza una grabación cuadro a cuadro y resume los estados de la pantalla.

Agrupa cuadros consecutivos casi iguales en "estados". Un estado que dura poco
y queda entre otros dos es un destello. Uso: analyze-frames.py video.mkv nombre
"""
import subprocess
import sys

import numpy as np

W, H, FPS = 96, 54, 60
THRESH = 4.0          # diferencia media (0-255) para considerar otro estado

video, name = sys.argv[1], sys.argv[2]
raw = subprocess.run(
    ["ffmpeg", "-loglevel", "error", "-i", video, "-vf", f"scale={W}:{H}",
     "-f", "rawvideo", "-pix_fmt", "gray", "-"],
    capture_output=True, check=True).stdout
frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)

states = []           # [primer_cuadro, n_cuadros, imagen_representativa]
for i, f in enumerate(frames):
    if states and np.abs(f - states[-1][2]).mean() < THRESH:
        states[-1][1] += 1
    else:
        states.append([i, 1, f])

ms = lambda n: n * 1000 / FPS
desc = " → ".join(f"{ms(n):.0f} ms" for _, n, _ in states)
flashes = [s for s in states[1:-1] if s[1] <= 6]          # ≤ 100 ms entre otros dos
net = np.abs(frames[0] - frames[-1]).mean() >= THRESH
print(f"    {name}: {len(frames)} cuadros, {len(states)} estado(s): {desc}")
print(f"    → cambio final del fondo: {'sí' if net else 'no'}; "
      f"destellos (≤100 ms): {len(flashes)}"
      + (" en " + ", ".join(f"{ms(s[0]):.0f} ms ({ms(s[1]):.0f} ms)" for s in flashes) if flashes else ""))
last = frames[-1]
if last.std() < 6:
    print(f"    → ¡PANTALLA UNIFORME al final (brillo {last.mean():.0f}/255)! Probable fondo en blanco")
