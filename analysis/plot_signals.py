#!/usr/bin/env python3
"""
Signal sanity-check plots for the three EMG recordings.

Two independent sets are produced, in separate folders:
  output/signal_checks/processed/  -> the PROCESSED signal only
                                      (bipolar difference -> 20-450 Hz band-pass + 60 Hz notch)
  output/signal_checks/raw/        -> the RAW signal only
                                      (bipolar difference, DC-removed, no filtering)

For each recording and each muscle:
  * <name>_overview.png : full-duration min/max envelope (nothing lost when
                          down-sampled), with the segment boundaries
                          (6 for dynamic, 3 for isometric) and the MVC peak marked;
  * <name>_zoom.png     : a few-second window showing the actual waveform.

Every muscle is the bipolar difference of its electrode pair (EMG_a - EMG_b).

Run:  .venv/bin/python analysis/plot_signals.py
"""

import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emg_analysis import (read_deymed, preprocess, moving_rms, MUSCLES, FILES,
                          RAW_DIR, N_SEG_DYNAMIC, N_SEG_ISOMETRIC)

OUT = "output/signal_checks"
NSEG = {"dynamic": N_SEG_DYNAMIC, "isometric": N_SEG_ISOMETRIC, "MVC": None}
ZOOM_S = 3.0  # seconds for the waveform zoom
COLOR = {"processed": "#aa3377", "raw": "#4477aa"}


def muscle_trace(rec, i, j, kind):
    """Bipolar difference, then either DC-removed raw or fully processed."""
    d = rec["data"][:, i] - rec["data"][:, j]
    if kind == "raw":
        return d - d.mean()
    return preprocess(d, rec["fs"])            # band-pass 20-450 Hz + 60 Hz notch


def minmax_envelope(x, n_bins=4000):
    """Down-sample to <=n_bins keeping per-bin min and max (extent preserved)."""
    n = len(x)
    if n <= 2 * n_bins:
        return np.arange(n), x, x
    edges = np.linspace(0, n, n_bins + 1).astype(int)
    centres, lo, hi = [], [], []
    for k in range(n_bins):
        a, b = edges[k], edges[k + 1]
        if b <= a:
            continue
        seg = x[a:b]
        centres.append((a + b) // 2)
        lo.append(seg.min())
        hi.append(seg.max())
    return np.array(centres), np.array(lo), np.array(hi)


def overview_figure(name, rec, kind, outdir):
    fs, ns = rec["fs"], rec["n_samples"]
    fig, axes = plt.subplots(len(MUSCLES), 1, figsize=(11, 9), sharex=True)
    for ax, (mname, i, j) in zip(axes, MUSCLES):
        sig = muscle_trace(rec, i, j, kind)
        c, lo, hi = minmax_envelope(sig)
        ax.fill_between(c / fs, lo, hi, color=COLOR[kind], linewidth=0)
        ax.set_ylabel(mname, fontsize=8, rotation=0, ha="right", va="center")
        ax.tick_params(labelsize=7)
        k = NSEG[name]
        if k:
            for s in range(1, k):
                ax.axvline(s * ns / k / fs, color="0.5", ls="--", lw=0.8)
        else:  # MVC: mark peak of the 250 ms moving-RMS envelope (always from processed)
            env = moving_rms(muscle_trace(rec, i, j, "processed"), int(round(0.25 * fs)))
            ax.axvline(int(np.argmax(env)) / fs, color="crimson", lw=1.0)
    axes[-1].set_xlabel("time (s)")
    seg_txt = f"{NSEG[name]} segments" if NSEG[name] else "MVC peak marked (red)"
    fig.suptitle(f"{name} — {kind} signal (a.u.)  ·  {seg_txt}", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    p = os.path.join(outdir, f"{name}_overview.png")
    fig.savefig(p, dpi=130); plt.close(fig)
    return p


def zoom_figure(name, rec, kind, outdir):
    fs, ns = rec["fs"], rec["n_samples"]
    w = int(ZOOM_S * fs)
    start = max(0, ns // 2 - w // 2)
    sl = slice(start, start + w)
    t = np.arange(start, start + w) / fs
    fig, axes = plt.subplots(len(MUSCLES), 1, figsize=(11, 9), sharex=True)
    for ax, (mname, i, j) in zip(axes, MUSCLES):
        ax.plot(t, muscle_trace(rec, i, j, kind)[sl], color=COLOR[kind], lw=0.6)
        ax.set_ylabel(mname, fontsize=8, rotation=0, ha="right", va="center")
        ax.tick_params(labelsize=7)
    axes[-1].set_xlabel("time (s)")
    fig.suptitle(f"{name} — {kind} signal, waveform zoom "
                 f"({ZOOM_S:.0f} s from mid-recording, a.u.)", fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    p = os.path.join(outdir, f"{name}_zoom.png")
    fig.savefig(p, dpi=130); plt.close(fig)
    return p


def main():
    written = []
    for kind in ("processed", "raw"):
        outdir = os.path.join(OUT, kind)
        os.makedirs(outdir, exist_ok=True)
        for name, fn in FILES.items():
            rec = read_deymed(os.path.join(RAW_DIR, fn))
            written.append(overview_figure(name, rec, kind, outdir))
            written.append(zoom_figure(name, rec, kind, outdir))
    print("wrote:")
    for p in written:
        print("  ", p)


if __name__ == "__main__":
    main()
