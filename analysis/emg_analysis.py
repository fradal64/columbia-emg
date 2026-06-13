#!/usr/bin/env python3
"""
ANALISI EMG-SMA  -  EMG processing pipeline
===========================================

Processes the three simulation recordings provided by Domenico Di Fonza and
produces the three analyses requested in his email:

  1. MVC file  (20260609125204.EEG) -> peak MVC value for each muscle
  2. Dynamic   (20260609132710.EEG) -> signal split into 6 equal segments, RMS of each
  3. Isometric (20260609133545.EEG) -> signal split into 3 equal segments, RMS of each
                                        (initial / central / final activation)

The recordings are in Deymed TruScan "V3.0" format. The reader below was
reverse-engineered from the file headers (no vendor library required) and is
documented inline so the whole chain is transparent and reproducible.

Run:  .venv/bin/python analysis/emg_analysis.py
Outputs land in  output/  (CSV tables, one Excel workbook, and PNG figures).
"""

import os
import re
import struct
import numpy as np
from scipy import signal
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ─────────────────────────────────────────────────────────────────────────────
# CONFIGURATION  (everything you might want to change lives here)
# ─────────────────────────────────────────────────────────────────────────────
RAW_DIR = "data/raw"
OUT_DIR = "output"

FILES = {
    "MVC":       "20260609125204.EEG",
    "dynamic":   "20260609132710.EEG",
    "isometric": "20260609133545.EEG",
}

# Muscle definitions. Each muscle is one BIPOLAR derivation = (channel_A - channel_B),
# using 0-based channel indices. The order follows Domenico's email (upper limb).
# NOTE: the channel labels stored in the file (rFDI, rWri, ...) are the Friel-Lab
# default TMS template and are intentionally overridden here. The 6th pair
# (EMG_11-EMG_12) is electrically dead in all three files and is excluded.
MUSCLES = [
    ("Flexor carpi radialis", 0, 1),   # EMG_1 - EMG_2
    ("Biceps brachii",        2, 3),   # EMG_3 - EMG_4
    ("Deltoid lateralis",     4, 5),   # EMG_5 - EMG_6
    ("Deltoid anterior",      6, 7),   # EMG_7 - EMG_8
    ("Upper trapezius",       8, 9),   # EMG_9 - EMG_10
]

# Pre-processing parameters (standard surface-EMG practice / SENIAM).
BANDPASS_HZ   = (20.0, 450.0)   # 4th-order zero-phase Butterworth band-pass
NOTCH_HZ      = 60.0            # mains line noise (US lab); set to None to disable
NOTCH_Q       = 30.0
MVC_WINDOW_MS = 250.0           # moving-RMS window used to define the MVC peak

N_SEG_DYNAMIC   = 6
N_SEG_ISOMETRIC = 3


# ─────────────────────────────────────────────────────────────────────────────
# DEYMED TruScan "V3.0" READER
# ─────────────────────────────────────────────────────────────────────────────
def read_deymed(path):
    """Read a Deymed TruScan V3.0 .EEG file.

    Layout (reverse-engineered):
      bytes 0..15   : ASCII magic 'V3.0' padded with spaces
      uint32 @ 0x10 : byte offset where the interleaved signal data begins
      [PatInfo] + per-channel descriptor blocks fill the rest of the header
      data section  : float32, little-endian, multiplexed as
                      [sample0: ch0..chN-1][sample1: ch0..chN-1]...
    Each channel descriptor block holds 8 length-prefixed scientific-notation
    floats; field[0] is the sampling rate (Hz) and field[5] is the channel
    full-scale / calibration value, followed by the channel name and type.
    """
    with open(path, "rb") as f:
        buf = f.read()

    if buf[:4] != b"V3.0":
        raise ValueError(f"{path}: unexpected magic {buf[:4]!r} (expected b'V3.0')")

    data_off = struct.unpack_from("<I", buf, 16)[0]
    header = buf[:data_off].decode("latin-1")

    # channel names (in order) and the 8 floats that precede each name
    names  = re.findall(r"EMG_\d+|DTRIG\d*|TRIG\d*", header)
    floats = [float(m) for m in re.findall(r"[ +-]\d\.\d{9}E[+-]\d{4}", header)]
    nchan  = len(names)
    if len(floats) != 8 * nchan:
        raise ValueError(f"{path}: parsed {len(floats)} floats for {nchan} channels "
                         f"(expected {8*nchan})")
    fs    = np.array([floats[8 * k + 0] for k in range(nchan)])
    calib = np.array([floats[8 * k + 5] for k in range(nchan)])

    data = np.frombuffer(buf, dtype="<f4", offset=data_off).reshape(-1, nchan)

    # sanity: payload must divide evenly into nchan float32 samples
    assert (len(buf) - data_off) == data.size * 4, "data size mismatch"
    assert np.allclose(fs, fs[0]), "channels report different sampling rates"

    return {
        "path": path, "fs": float(fs[0]), "names": names, "calib": calib,
        "data": data, "n_samples": data.shape[0], "nchan": nchan,
        "duration_s": data.shape[0] / fs[0],
    }


# ─────────────────────────────────────────────────────────────────────────────
# SIGNAL PROCESSING
# ─────────────────────────────────────────────────────────────────────────────
def preprocess(raw_bipolar, fs):
    """DC-remove -> band-pass (zero-phase) -> notch. Returns the filtered signal."""
    x = raw_bipolar - np.mean(raw_bipolar)
    b, a = signal.butter(4, list(BANDPASS_HZ), btype="band", fs=fs)
    x = signal.filtfilt(b, a, x)
    if NOTCH_HZ:
        bn, an = signal.iirnotch(NOTCH_HZ, NOTCH_Q, fs=fs)
        x = signal.filtfilt(bn, an, x)
    return x


def moving_rms(x, win):
    """Sliding-window RMS (O(n) via cumulative sum). `win` in samples."""
    p = np.square(x, dtype=np.float64)
    c = np.concatenate(([0.0], np.cumsum(p)))
    return np.sqrt((c[win:] - c[:-win]) / win)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x, dtype=np.float64))))


def muscle_signal(rec, i, j):
    """Bipolar derivation (channel_i - channel_j), then full pre-processing."""
    return preprocess(rec["data"][:, i] - rec["data"][:, j], rec["fs"])


# ─────────────────────────────────────────────────────────────────────────────
# ANALYSES
# ─────────────────────────────────────────────────────────────────────────────
def analyse_mvc(rec):
    """Peak MVC per muscle = maximum of the moving-RMS envelope."""
    win = int(round(MVC_WINDOW_MS / 1000.0 * rec["fs"]))
    rows = {}
    for name, i, j in MUSCLES:
        sig = muscle_signal(rec, i, j)
        env = moving_rms(sig, win)
        k = int(np.argmax(env))
        rows[name] = {
            "mvc_peak_rms_au":   float(env[k]),
            "mvc_peak_time_s":   k / rec["fs"],
            "rectified_peak_au": float(np.max(np.abs(sig))),
        }
    return rows


def analyse_segments(rec, nseg, mvc_ref):
    """Split each muscle signal into `nseg` equal segments; RMS + %MVC per segment."""
    rows = []
    for name, i, j in MUSCLES:
        sig = muscle_signal(rec, i, j)
        for s_idx, seg in enumerate(np.array_split(sig, nseg), start=1):
            r = rms(seg)
            rows.append({
                "muscle": name,
                "segment": s_idx,
                "segment_dur_s": round(len(seg) / rec["fs"], 3),
                "rms_au": r,
                "pct_mvc": 100.0 * r / mvc_ref[name]["mvc_peak_rms_au"],
            })
    return pd.DataFrame(rows)


# ─────────────────────────────────────────────────────────────────────────────
# OUTPUT
# ─────────────────────────────────────────────────────────────────────────────
def make_plots(dyn_df, iso_df, mvc_rows):
    os.makedirs(os.path.join(OUT_DIR, "figures"), exist_ok=True)

    # MVC peak bar chart
    fig, ax = plt.subplots(figsize=(7, 4))
    names = list(mvc_rows)
    ax.bar(names, [mvc_rows[n]["mvc_peak_rms_au"] for n in names], color="#4477aa")
    ax.set_ylabel("MVC peak RMS (a.u.)"); ax.set_title("Peak MVC per muscle")
    ax.tick_params(axis="x", rotation=30); fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "figures", "mvc_peaks.png"), dpi=130); plt.close(fig)

    # Dynamic 6-segment %MVC trend
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for name, _, _ in MUSCLES:
        d = dyn_df[dyn_df.muscle == name]
        ax.plot(d.segment, d.pct_mvc, marker="o", label=name)
    ax.set_xlabel("Segment (1 = start ... 6 = end)"); ax.set_ylabel("% MVC")
    ax.set_title("Dynamic exercise: activation across 6 segments")
    ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "figures", "dynamic_trend.png"), dpi=130); plt.close(fig)

    # Isometric 3-segment %MVC trend
    fig, ax = plt.subplots(figsize=(6, 4.5))
    labels = {1: "initial", 2: "central", 3: "final"}
    for name, _, _ in MUSCLES:
        d = iso_df[iso_df.muscle == name]
        ax.plot([labels[s] for s in d.segment], d.pct_mvc, marker="o", label=name)
    ax.set_xlabel("Phase"); ax.set_ylabel("% MVC")
    ax.set_title("Isometric hold: initial vs central vs final")
    ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "figures", "isometric_trend.png"), dpi=130); plt.close(fig)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    recs = {k: read_deymed(os.path.join(RAW_DIR, v)) for k, v in FILES.items()}

    # ---- recording / QC summary ----
    qc = pd.DataFrame([{
        "recording": k, "file": FILES[k], "fs_Hz": r["fs"], "n_channels": r["nchan"],
        "n_samples": r["n_samples"], "duration_s": round(r["duration_s"], 2),
    } for k, r in recs.items()])

    # ---- 1. MVC peaks ----
    mvc_rows = analyse_mvc(recs["MVC"])
    mvc_df = pd.DataFrame([{"muscle": n, **v} for n, v in mvc_rows.items()])

    # ---- 2. dynamic (6 segments) & 3. isometric (3 segments), normalised to MVC ----
    dyn_df = analyse_segments(recs["dynamic"], N_SEG_DYNAMIC, mvc_rows)
    iso_df = analyse_segments(recs["isometric"], N_SEG_ISOMETRIC, mvc_rows)

    # wide %MVC pivots (easy to read)
    dyn_wide = dyn_df.pivot(index="muscle", columns="segment", values="pct_mvc").round(1)
    iso_wide = iso_df.pivot(index="muscle", columns="segment", values="pct_mvc").round(1)
    iso_wide.columns = ["initial", "central", "final"][: iso_wide.shape[1]]

    # ---- CSVs ----
    qc.to_csv(os.path.join(OUT_DIR, "00_recording_summary.csv"), index=False)
    mvc_df.to_csv(os.path.join(OUT_DIR, "01_MVC_peaks.csv"), index=False)
    dyn_df.to_csv(os.path.join(OUT_DIR, "02_dynamic_6segments.csv"), index=False)
    iso_df.to_csv(os.path.join(OUT_DIR, "03_isometric_3segments.csv"), index=False)

    # ---- Excel workbook ----
    params = pd.DataFrame({
        "parameter": ["band-pass (Hz)", "notch (Hz)", "notch Q", "MVC window (ms)",
                      "dynamic segments", "isometric segments", "amplitude unit"],
        "value": [f"{BANDPASS_HZ[0]}-{BANDPASS_HZ[1]}", NOTCH_HZ, NOTCH_Q,
                  MVC_WINDOW_MS, N_SEG_DYNAMIC, N_SEG_ISOMETRIC,
                  "device units (a.u.); %MVC is unit-free"],
    })
    xlsx = os.path.join(OUT_DIR, "EMG_results.xlsx")
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xl:
        qc.to_excel(xl, sheet_name="recording_summary", index=False)
        params.to_excel(xl, sheet_name="parameters", index=False)
        mvc_df.round(2).to_excel(xl, sheet_name="MVC_peaks", index=False)
        dyn_df.round(2).to_excel(xl, sheet_name="dynamic_long", index=False)
        dyn_wide.to_excel(xl, sheet_name="dynamic_pctMVC")
        iso_df.round(2).to_excel(xl, sheet_name="isometric_long", index=False)
        iso_wide.to_excel(xl, sheet_name="isometric_pctMVC")

    make_plots(dyn_df, iso_df, mvc_rows)

    # ---- console report ----
    pd.set_option("display.width", 120)
    print("\n================  RECORDING SUMMARY  ================")
    print(qc.to_string(index=False))
    print("\n================  1) MVC PEAKS (per muscle)  ================")
    print(mvc_df.round(2).to_string(index=False))
    print("\n================  2) DYNAMIC  - %MVC across 6 segments  ================")
    print(dyn_wide.to_string())
    print("\n================  3) ISOMETRIC - %MVC (initial/central/final)  ================")
    print(iso_wide.to_string())
    print(f"\nOutputs written to: {OUT_DIR}/  (CSVs, EMG_results.xlsx, figures/)")


if __name__ == "__main__":
    main()
