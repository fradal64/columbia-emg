#!/usr/bin/env python3
"""
Signal sanity-check plots for the three EMG recordings.

For each recording it produces, per muscle:
  * a full-duration OVERVIEW of the recorded signal (DC-removed, broadband),
    drawn as a min/max envelope so nothing is lost when down-sampled, with the
    segment boundaries (6 for dynamic, 3 for isometric) and the detected MVC
    peak marked; and
  * a short ZOOM (a few seconds) showing the actual waveform shape, raw
    (DC-removed) vs band-pass filtered, so the morphology can be judged.

Run:  .venv/bin/python analysis/plot_signals.py
Output: output/signal_checks/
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


def minmax_envelope(x, n_bins=4000):
    """Down-sample to <=n_bins by keeping per-bin min and max (lossless extent)."""
    n = len(x)
    if n <= 2 * n_bins:
        idx = np.arange(n)
        return idx, x, x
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


def overview_figure(name, rec):
    fs = rec["fs"]
    ns = rec["n_samples"]
    fig, axes = plt.subplots(len(MUSCLES), 1, figsize=(11, 9), sharex=True)
    for ax, (mname, i, j) in zip(axes, MUSCLES):
        sig = rec["data"][:, i] - rec["data"][:, j]
        sig = sig - sig.mean()                       # DC-removed broadband
        c, lo, hi = minmax_envelope(sig)
        t = c / fs
        ax.fill_between(t, lo, hi, color="#4477aa", linewidth=0)
        ax.set_ylabel(mname, fontsize=8, rotation=0, ha="right", va="center")
        ax.tick_params(labelsize=7)
        # segment boundaries
        k = NSEG[name]
        if k:
            for s in range(1, k):
                ax.axvline(s * ns / k / fs, color="0.5", ls="--", lw=0.8)
        else:  # MVC: mark the peak of the 250 ms moving-RMS envelope
            env = moving_rms(preprocess(sig, fs), int(round(0.25 * fs)))
            pk = int(np.argmax(env))
            ax.axvline(pk / fs, color="crimson", lw=1.0)
    axes[-1].set_xlabel("time (s)")
    seg_txt = f"{NSEG[name]} segments" if NSEG[name] else "MVC peak marked (red)"
    fig.suptitle(f"{name} — recorded signal overview (DC-removed, a.u.)  ·  {seg_txt}",
                 fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    p = os.path.join(OUT, f"{name}_overview.png")
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return p


def zoom_figure(name, rec):
    fs = rec["fs"]
    ns = rec["n_samples"]
    w = int(ZOOM_S * fs)
    start = max(0, ns // 2 - w // 2)               # middle window
    sl = slice(start, start + w)
    t = np.arange(start, start + w) / fs
    fig, axes = plt.subplots(len(MUSCLES), 1, figsize=(11, 9), sharex=True)
    for ax, (mname, i, j) in zip(axes, MUSCLES):
        raw = rec["data"][:, i] - rec["data"][:, j]
        raw = raw - raw.mean()
        filt = preprocess(rec["data"][:, i] - rec["data"][:, j], fs)
        ax.plot(t, raw[sl], color="0.6", lw=0.6, label="raw (DC-removed)")
        ax.plot(t, filt[sl], color="#aa3377", lw=0.6, label="band-pass 20–450 Hz")
        ax.set_ylabel(mname, fontsize=8, rotation=0, ha="right", va="center")
        ax.tick_params(labelsize=7)
    axes[0].legend(fontsize=7, loc="upper right", ncol=2)
    axes[-1].set_xlabel("time (s)")
    fig.suptitle(f"{name} — waveform zoom ({ZOOM_S:.0f} s from mid-recording, a.u.)",
                 fontsize=11)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    p = os.path.join(OUT, f"{name}_zoom.png")
    fig.savefig(p, dpi=130)
    plt.close(fig)
    return p


def main():
    os.makedirs(OUT, exist_ok=True)
    written = []
    for name, fn in FILES.items():
        rec = read_deymed(os.path.join(RAW_DIR, fn))
        written.append(overview_figure(name, rec))
        written.append(zoom_figure(name, rec))
    print("wrote:")
    for p in written:
        print("  ", p)


if __name__ == "__main__":
    main()
