#!/usr/bin/env python3
"""
EMG pipeline  —  raw  ->  denoised  ->  processed,  one figure per muscle.

This single script reads the three Deymed recordings, and for every muscle it
produces ONE figure with three stacked panels that follow the signal through
the whole chain:

    1. RAW       the muscle signal exactly as recorded
    2. DENOISED  after the standard EMG filtering (band-pass + notch)
    3. PROCESSED the activation measure used for the results
                 (rectified + moving-RMS envelope), with the numbers marked:
                   - MVC file  -> the peak  (each muscle's 100% reference)
                   - dynamic   -> 3 time windows, their RMS and % MVC
                   - isometric -> 3 windows (initial/central/final), RMS and % MVC

See README.md for a plain explanation of every step.

Run:    python emg_pipeline.py
Output: figures/<recording>__<muscle>.png   (one per muscle)
"""

import os
import re
import struct
import numpy as np
from scipy import signal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ───────────────────────── settings you can change ──────────────────────────
RAW_DIR = "data/raw"
FIG_DIR = "figures"

FILES = {                                   # recording role -> file name
    "MVC":       "20260616101827.EEG",      # all maximal efforts, one per muscle
    "dynamic":   "20260616102547.EEG",      # a moving exercise
    "isometric": "20260616101937.EEG",      # a static (~30 s) hold
}

# Each muscle is the difference of two electrodes (a "bipolar" pair).
# (label, electrode A index, electrode B index)  -- order = the email's order.
# Lower limb (quadriceps): the 3 muscles sit on the first 3 bipolar pairs
# (EMG_1-2, EMG_3-4, EMG_5-6); pairs 4-6 are disconnected/saturated channels.
MUSCLES = [
    ("Rectus femoris",   0, 1),
    ("Vastus lateralis", 2, 3),
    ("Vastus medialis",  4, 5),
]

BANDPASS_HZ   = (20.0, 450.0)   # keep only real EMG frequencies
NOTCH_HZ      = 60.0            # remove mains electrical hum (US = 60 Hz)
NOTCH_Q       = 30.0
MVC_WINDOW_MS = 250.0           # width of the sliding window for the RMS envelope
N_SEGMENTS    = {"dynamic": 3, "isometric": 3, "MVC": None}
PHASE         = {1: "initial", 2: "central", 3: "final"}


# ───────────────────────────── 1. read the file ─────────────────────────────
def read_deymed(path):
    """Read a Deymed TruScan 'V3.0' .EEG file.

    The recordings are float32, 13 channels, interleaved (one full set of
    channel values per time point), at 4096 Hz. The data start offset is stored
    as a 32-bit integer at byte 0x10; the sampling rate sits in each channel's
    header block. (Layout reverse-engineered from the files and cross-checked.)
    """
    with open(path, "rb") as f:
        buf = f.read()
    if buf[:4] != b"V3.0":
        raise ValueError(f"{path}: not a Deymed V3.0 file")

    data_off = struct.unpack_from("<I", buf, 16)[0]
    header   = buf[:data_off].decode("latin-1")
    names    = re.findall(r"EMG_\d+|DTRIG\d*|TRIG\d*", header)
    floats   = [float(m) for m in re.findall(r"[ +-]\d\.\d{9}E[+-]\d{4}", header)]
    nchan    = len(names)
    fs       = floats[0]                                 # field 0 of channel 0

    data = np.frombuffer(buf, dtype="<f4", offset=data_off).reshape(-1, nchan)
    return {"fs": fs, "data": data, "n_samples": data.shape[0]}


# ─────────────────────────── 2. processing steps ────────────────────────────
def denoise(raw_signal, fs):
    """Standard EMG cleaning: remove the offset, keep 20-450 Hz, kill 60 Hz hum."""
    x = raw_signal - np.mean(raw_signal)                 # remove DC offset / drift
    b, a = signal.butter(4, list(BANDPASS_HZ), btype="band", fs=fs)
    x = signal.filtfilt(b, a, x)                         # band-pass (zero-phase)
    bn, an = signal.iirnotch(NOTCH_HZ, NOTCH_Q, fs=fs)
    x = signal.filtfilt(bn, an, x)                       # notch (zero-phase)
    return x


def moving_rms(x, win):
    """Sliding-window RMS = the signal's 'activation envelope'. `win` in samples."""
    p = np.square(x, dtype=np.float64)
    c = np.concatenate(([0.0], np.cumsum(p)))
    return np.sqrt((c[win:] - c[:-win]) / win)


def rms(x):
    """Root-mean-square: the typical magnitude of the signal over a stretch."""
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))


def muscle_signal(rec, i, j):
    """RAW muscle signal = bipolar difference of its two electrodes."""
    return rec["data"][:, i] - rec["data"][:, j]


# ─────────────────────── 3. MVC reference per muscle ────────────────────────
def mvc_reference(recs):
    """Each muscle's 100% = peak of its RMS envelope in the MVC recording."""
    fs  = recs["MVC"]["fs"]
    win = int(round(MVC_WINDOW_MS / 1000.0 * fs))
    ref = {}
    for name, i, j in MUSCLES:
        env = moving_rms(denoise(muscle_signal(recs["MVC"], i, j), fs), win)
        ref[name] = float(np.max(env))
    return ref


# ──────────────────────────── plotting helpers ──────────────────────────────
def minmax_envelope(x, n_bins=4000):
    """Down-sample a long signal for display, keeping per-bin min and max."""
    n = len(x)
    if n <= 2 * n_bins:
        return np.arange(n), x, x
    edges = np.linspace(0, n, n_bins + 1).astype(int)
    c, lo, hi = [], [], []
    for k in range(n_bins):
        a, b = edges[k], edges[k + 1]
        if b > a:
            seg = x[a:b]
            c.append((a + b) // 2); lo.append(seg.min()); hi.append(seg.max())
    return np.array(c), np.array(lo), np.array(hi)


def make_figure(name, rec, mname, i, j, mvc_peak):
    fs, ns = rec["fs"], rec["n_samples"]
    raw = muscle_signal(rec, i, j)
    den = denoise(raw, fs)
    win = int(round(MVC_WINDOW_MS / 1000.0 * fs))
    env = moving_rms(den, win)
    t_env = (np.arange(env.size) + win / 2) / fs

    fig, ax = plt.subplots(3, 1, figsize=(11, 8.5), sharex=True)

    # 1. RAW
    c, lo, hi = minmax_envelope(raw)
    ax[0].fill_between(c / fs, lo, hi, color="#4477aa", lw=0)
    ax[0].set_title(f"1. RAW — bipolar difference (EMG_{i+1} − EMG_{j+1}), as recorded",
                    fontsize=9, loc="left")
    ax[0].set_ylabel("a.u.", fontsize=8)

    # 2. DENOISED
    c, lo, hi = minmax_envelope(den)
    ax[1].fill_between(c / fs, lo, hi, color="#aa3377", lw=0)
    ax[1].set_title("2. DENOISED — band-pass 20–450 Hz + 60 Hz notch", fontsize=9, loc="left")
    ax[1].set_ylabel("a.u.", fontsize=8)

    # 3. PROCESSED
    step = max(1, env.size // 4000)
    ax[2].plot(t_env[::step], env[::step], color="#228833", lw=0.8,
               label=f"RMS envelope ({MVC_WINDOW_MS:.0f} ms window)")
    k = N_SEGMENTS[name]
    if k is None:                                        # MVC: mark the peak
        pk = int(np.argmax(env))
        ax[2].axvline(t_env[pk], color="crimson", lw=1.0)
        ax[2].plot(t_env[pk], env[pk], "o", color="crimson", ms=5)
        ax[2].annotate(f"MVC peak = {env[pk]:.0f} a.u. (= 100%)",
                       (t_env[pk], env[pk]), textcoords="offset points",
                       xytext=(8, -4), fontsize=8, color="crimson")
        title3 = "3. PROCESSED — rectified RMS envelope; peak = this muscle's MVC reference"
    else:                                                # dynamic/isometric: window RMS
        for s, seg in enumerate(np.array_split(den, k), start=1):
            a = (s - 1) * ns / k / fs
            b = s * ns / k / fs
            r = rms(seg)
            ax[2].hlines(r, a, b, color="crimson", lw=2)
            if s < k:
                ax[2].axvline(b, color="0.6", ls="--", lw=0.8)
            lab = PHASE[s] if k == 3 else f"win {s}"
            ax[2].annotate(f"{lab}\n{r:.0f} a.u.\n{100*r/mvc_peak:.0f}% MVC",
                           ((a + b) / 2, r), textcoords="offset points",
                           xytext=(0, 6), ha="center", fontsize=7, color="crimson")
        title3 = f"3. PROCESSED — RMS envelope; per-window RMS (red) → % MVC   [{k} windows]"
    ax[2].set_title(title3, fontsize=9, loc="left")
    ax[2].set_ylabel("RMS (a.u.)", fontsize=8)
    ax[2].set_xlabel("time (s)")
    ax[2].legend(fontsize=7, loc="upper right")

    for a in ax:
        a.tick_params(labelsize=7)
    fig.suptitle(f"{name}  —  {mname}", fontsize=12, y=0.995)
    fig.tight_layout(rect=[0, 0, 1, 0.98])
    out = os.path.join(FIG_DIR, f"{name}__{re.sub(r'[^A-Za-z0-9]+', '_', mname)}.png")
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out


# ──────────────────────────────────  run  ───────────────────────────────────
def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    recs = {role: read_deymed(os.path.join(RAW_DIR, fn)) for role, fn in FILES.items()}
    ref = mvc_reference(recs)
    n = 0
    for role, rec in recs.items():
        for mname, i, j in MUSCLES:
            make_figure(role, rec, mname, i, j, ref[mname])
            n += 1
    print(f"Done. Wrote {n} figures to {FIG_DIR}/")


if __name__ == "__main__":
    main()
