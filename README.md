# EMG pipeline — raw → denoised → processed

This repository does one thing: it takes the EMG recordings and, for **each
muscle**, shows the signal through the **three steps** of the analysis, in one
picture. The goal is that you can *see* what happens to the signal at every
stage, not just trust a number.

```
python emg_pipeline.py
```

→ writes one figure per muscle into `figures/` (e.g. `isometric__Upper_trapezius.png`).
Each figure has three panels: **RAW**, **DENOISED**, **PROCESSED**.

---

## The data

Three recordings, each of the same five arm/shoulder muscles
(flexor carpi radialis, biceps brachii, deltoid lateralis, deltoid anterior,
upper trapezius), sampled **4096 times per second**:

| Recording | What it is |
|-----------|------------|
| **MVC** | each muscle pushed as hard as possible (gives the "maximum") |
| **dynamic** | a moving exercise |
| **isometric** | a static hold (~30 s) |

They live in `data/raw/` as Deymed `.EEG` files. (The small `.EE_/.AN30/.TMS`
files next to them are the device's own metadata and are not used.)

---

## Step 1 — RAW signal

Each muscle is measured by **two electrodes**. The muscle's signal is the
**difference between them** (this is called a *bipolar* recording). Subtracting
the two cancels out noise that both electrodes pick up equally (e.g. interference
from the room), leaving the muscle's own activity.

The raw signal still contains things we don't want: a slow wandering **baseline
(offset/drift)** and electrical **hum from the mains power**.

## Step 2 — DENOISED signal

Two standard EMG filters clean it up:

- **Band-pass filter, 20–450 Hz** — keeps only the frequency range where real
  muscle activity lives. It throws away the slow drift (below 20 Hz) and any
  very high-frequency noise (above 450 Hz).
- **Notch filter, 60 Hz** — removes the narrow electrical hum from the mains
  power supply.

Both are applied **"zero-phase"**, meaning they clean the signal without
shifting it in time, so events stay where they really happened.

After this step the signal is centred on zero and shows clean bursts of muscle
activity.

## Step 3 — PROCESSED signal (the measurement)

Now we turn the cleaned-up wiggles into a number that says *"how hard is the
muscle working?"*

1. **Rectify** — flip the negative parts up, so we look at the *size* of the
   signal regardless of sign.
2. **RMS (root-mean-square)** — a fair way to measure the average size of a
   signal that swings above and below zero: square every value, average them,
   take the square root. Bigger RMS = stronger activation.
3. **Envelope** — we compute the RMS inside a small **sliding window**
   (250 ms wide) that slides along the whole recording. The result is a smooth
   line — the *activation envelope* — that traces how hard the muscle works
   over time.

Then, depending on the recording:

- **MVC** → we take the **highest point** of the envelope. That value is the
  muscle's **maximum**, used as its **100% reference**.
- **dynamic** → the recording is cut into **6 equal time windows**; we measure
  the RMS in each, to see how activation changes across the movement.
- **isometric** → the recording is cut into **3 equal windows** — **initial,
  central, final** — to compare the start, middle, and end of the hold.

Finally each window's value is divided by that muscle's maximum and ×100, giving
**% MVC** ("percent of maximum"). This is the number to read: it puts every
muscle on the same 0–100% scale, so they can be compared fairly. These numbers
are written directly on the third panel of each figure.

### The processing, as formulas

The processing works on the **denoised** signal — its samples `x[1], x[2], …,
x[N]`, sampled at `fs = 4096` per second.

**RMS (root-mean-square)** — the typical size of the signal over `N` samples:

> RMS = √( ( x[1]² + x[2]² + … + x[N]² ) / N )

Squaring makes every value positive, so up- and down-swings both count — that is
why no separate "rectify" step is needed.

**Activation envelope** — the same RMS taken inside a short window of `W` samples
(`W = 0.25 s × fs ≈ 1024`) that slides along the signal one sample at a time. For
a window starting at sample `m`:

> e[m] = √( ( x[m]² + x[m+1]² + … + x[m+W−1]² ) / W )

This is the smooth green line: how hard the muscle works over time.

**MVC reference (per muscle)** — the highest point of that envelope in the MVC
recording:

> MVC = max over m of e[m]

**Per-window RMS** — the recording is split into `K` equal windows (`K = 6` for
dynamic, `K = 3` for isometric); window `k` (length `Nₖ`) gets its own RMS:

> RMS\_k = √( ( sum of x[n]² for the samples n in window k ) / Nₖ )

**Percent of maximum** — each window relative to that muscle's maximum:

> %MVC\_k = 100 × RMS\_k / MVC

---

## How to read a figure

- **Top (blue):** the raw signal — note the drift/offset.
- **Middle (pink):** the same signal after cleaning — centred, with clear bursts.
- **Bottom (green):** the activation envelope. Red marks show the measurement —
  the **MVC peak**, or the **per-window RMS and % MVC**. Dashed lines are the
  window boundaries.

---

## A couple of notes

- **Muscle order:** the five muscles were assigned in the order listed above.
  If the electrodes were connected in a different order, change the `MUSCLES`
  list at the top of `emg_pipeline.py` — nothing else needs to change.
- **Units:** amplitudes are in device units (**a.u.**). The **% MVC** values do
  not depend on units, so they are exact regardless.

## Setup

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python emg_pipeline.py
```
