#!/usr/bin/env python3
"""
Per-muscle pipeline walkthrough  —  one figure per signal, three stages.

For every muscle in every recording this produces ONE figure with three
stacked panels that follow the signal through the whole processing chain:

  STAGE 1 — RAW
      the bipolar difference of the muscle's electrode pair (EMG_a - EMG_b),
      exactly as recorded (offset/drift still present).

  STAGE 2 — DENOISED
      the same signal after the standard surface-EMG conditioning:
      20-450 Hz band-pass (4th-order Butterworth, zero-phase) + 60 Hz notch.

  STAGE 3 — PROCESSED
      what the analysis does to the denoised signal: full-wave rectification
      and a moving-RMS envelope (the "activation" over time), with the actual
      measurement drawn on top —
        * MVC file  -> the peak (each muscle's 100% reference) is marked;
        * dynamic   -> the 6 equal segments and their RMS (and % MVC);
        * isometric -> the 3 phases (initial/central/final) and their RMS (% MVC).

The reader and the processing parameters are imported from emg_analysis.py so
this stays consistent with the main analysis.

Run:    .venv/bin/python analysis/pipeline_per_muscle.py
Output: output/pipeline_per_muscle/<recording>__<muscle>.png   (one per signal)
"""

import os
import sys
import re
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emg_analysis import (read_deymed, preprocess, moving_rms, rms,
                          MUSCLES, FILES, RAW_DIR, MVC_WINDOW_MS,
                          N_SEG_DYNAMIC, N_SEG_ISOMETRIC)

OUT = "output/pipeline_per_muscle"
NSEG = {"dynamic": N_SEG_DYNAMIC, "isometric": N_SEG_ISOMETRIC, "MVC": None}
PHASE_LABEL = {1: "initial", 2: "central", 3: "final"}


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


def minmax_envelope(x, n_bins=4000):
    """Down-sample to <=n_bins keeping per-bin min and max (extent preserved)."""
    n = len(x)
    if n <= 2 * n_bins:
        return np.arange(n), x, x
    edges = np.linspace(0, n, n_bins + 1).astype(int)
    c, lo, hi = [], [], []
    for k in range(n_bins):
        a, b = edges[k], edges[k + 1]
        if b <= a:
            continue
        seg = x[a:b]
        c.append((a + b) // 2); lo.append(seg.min()); hi.append(seg.max())
    return np.array(c), np.array(lo), np.array(hi)


def mvc_reference(recs):
    """Peak of the 250 ms moving-RMS envelope per muscle, from the MVC file."""
    fs = recs["MVC"]["fs"]
    win = int(round(MVC_WINDOW_MS / 1000.0 * fs))
    ref = {}
    for mname, i, j in MUSCLES:
        sig = preprocess(recs["MVC"]["data"][:, i] - recs["MVC"]["data"][:, j], fs)
        ref[mname] = float(np.max(moving_rms(sig, win)))
    return ref


def figure_for_muscle(name, rec, mname, i, j, mvc_peak):
    fs, ns = rec["fs"], rec["n_samples"]

    raw  = rec["data"][:, i] - rec["data"][:, j]          # STAGE 1: raw bipolar diff
    den  = preprocess(raw, fs)                            # STAGE 2: denoised
    win  = int(round(MVC_WINDOW_MS / 1000.0 * fs))        # STAGE 3: rectified RMS envelope
    env  = moving_rms(den, win)
    t_env = (np.arange(env.size) + win / 2) / fs

    fig, ax = plt.subplots(3, 1, figsize=(11, 8.5), sharex=True)

    # STAGE 1 — RAW
    c, lo, hi = minmax_envelope(raw)
    ax[0].fill_between(c / fs, lo, hi, color="#4477aa", lw=0)
    ax[0].set_title("1. RAW  —  bipolar difference (EMG_%d − EMG_%d), as recorded"
                    % (i + 1, j + 1), fontsize=9, loc="left")
    ax[0].set_ylabel("a.u.", fontsize=8)

    # STAGE 2 — DENOISED
    c, lo, hi = minmax_envelope(den)
    ax[1].fill_between(c / fs, lo, hi, color="#aa3377", lw=0)
    ax[1].set_title("2. DENOISED  —  band-pass 20–450 Hz + 60 Hz notch (zero-phase)",
                    fontsize=9, loc="left")
    ax[1].set_ylabel("a.u.", fontsize=8)

    # STAGE 3 — PROCESSED
    step = max(1, env.size // 4000)
    ax[2].plot(t_env[::step], env[::step], color="#228833", lw=0.8,
               label="moving-RMS envelope (%.0f ms)" % MVC_WINDOW_MS)
    k = NSEG[name]
    if k is None:                                   # MVC: mark the peak
        pk = int(np.argmax(env))
        ax[2].axvline(t_env[pk], color="crimson", lw=1.0)
        ax[2].plot(t_env[pk], env[pk], "o", color="crimson", ms=5)
        ax[2].annotate(f"MVC peak = {env[pk]:.0f} a.u. (= 100%%)",
                       (t_env[pk], env[pk]), textcoords="offset points",
                       xytext=(8, -4), fontsize=8, color="crimson")
        title3 = "3. PROCESSED  —  rectified + RMS envelope; peak = MVC reference"
    else:                                           # dynamic/isometric: segment RMS
        for s, seg in enumerate(np.array_split(den, k), start=1):
            a = (s - 1) * ns / k / fs
            b = s * ns / k / fs
            r = rms(seg)
            pct = 100.0 * r / mvc_peak
            ax[2].hlines(r, a, b, color="crimson", lw=2)
            if s < k:
                ax[2].axvline(b, color="0.6", ls="--", lw=0.8)
            lab = PHASE_LABEL[s] if k == 3 else str(s)
            ax[2].annotate(f"{lab}\n{r:.0f} a.u.\n{pct:.0f}% MVC",
                           ((a + b) / 2, r), textcoords="offset points",
                           xytext=(0, 6), ha="center", fontsize=7, color="crimson")
        title3 = ("3. PROCESSED  —  rectified + RMS envelope; per-segment RMS (red) → %% MVC"
                  "   [%d segments]" % k)
    ax[2].set_title(title3, fontsize=9, loc="left")
    ax[2].set_ylabel("RMS (a.u.)", fontsize=8)
    ax[2].set_xlabel("time (s)")
    ax[2].legend(fontsize=7, loc="upper right")

    for a in ax:
        a.tick_params(labelsize=7)
    fig.suptitle(f"{name}  —  {mname}", fontsize=12, y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    p = os.path.join(OUT, f"{name}__{slug(mname)}.png")
    fig.savefig(p, dpi=130); plt.close(fig)
    return p


def main():
    os.makedirs(OUT, exist_ok=True)
    recs = {k: read_deymed(os.path.join(RAW_DIR, v)) for k, v in FILES.items()}
    ref = mvc_reference(recs)
    written = []
    for name, rec in recs.items():
        for mname, i, j in MUSCLES:
            written.append(figure_for_muscle(name, rec, mname, i, j, ref[mname]))
    print(f"wrote {len(written)} figures to {OUT}/")
    for p in written:
        print("  ", p)


if __name__ == "__main__":
    main()
