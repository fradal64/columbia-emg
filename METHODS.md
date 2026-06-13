# ANALISI EMG-SMA — Methods & How the Results Were Derived

This document explains, step by step, how the three requested analyses were
produced from the raw recordings. It is written so the procedure can be
reported in a methods section and re-run on the real (pediatric) data.

Everything is produced by a single script: [`analysis/emg_analysis.py`](analysis/emg_analysis.py).
Run it with:

```bash
.venv/bin/python analysis/emg_analysis.py
```

---

## 1. The data

Three recordings were provided (a "simulation" of the protocol that will be
used with the children):

| Role | File | Sampling rate | Duration |
|------|------|--------------:|---------:|
| MVC (all maximal efforts in one acquisition) | `20260609125204.EEG` | 4096 Hz | 348.6 s |
| Dynamic exercise | `20260609132710.EEG` | 4096 Hz | 186.3 s |
| Isometric hold (~30 s) | `20260609133545.EEG` | 4096 Hz | 44.9 s |

**File format.** The files are **Deymed TruScan "V3.0"**. Each `.EEG` is a
binary file: a text/parameter header followed by the signal samples. The reader
in the script parses the header directly (no vendor software needed):

- byte offset of the data is read from a 32-bit integer at position `0x10`;
- the signal is **float32, little-endian, 13 channels**, stored *multiplexed*
  (one full set of 13 channel values per time sample);
- the sampling rate (4096 Hz) and a per-channel full-scale value are read from
  the per-channel descriptor blocks in the header.

The `.EE_`, `.AN30`, `.TMS` sidecar files only hold montage/marker/processing
metadata; they are not needed for the computation (the `.AN30` confirms the
mains frequency is **60 Hz**).

---

## 2. Channels → muscles

The recordings contain 13 channels: `EMG_1 … EMG_12` plus a digital trigger
(`DTRIG`). The 12 EMG inputs form **6 bipolar derivations** (a muscle signal is
the difference of two electrodes). In all three files:

- `EMG_1…EMG_10` carry signal → **5 active muscles**;
- `EMG_11 / EMG_12` are electrically flat (rail value) → the 6th pair is **dead/unused**;
- `DTRIG` is all zeros → **no event markers** were recorded.

The 5 active bipolar derivations are mapped, **in order**, to the muscle list
from the email:

| # | Bipolar derivation | Muscle |
|---|--------------------|--------|
| 1 | `EMG_1 − EMG_2`  | Flexor carpi radialis |
| 2 | `EMG_3 − EMG_4`  | Biceps brachii |
| 3 | `EMG_5 − EMG_6`  | Deltoid lateralis |
| 4 | `EMG_7 − EMG_8`  | Deltoid anterior |
| 5 | `EMG_9 − EMG_10` | Upper trapezius |

> ⚠️ **Please confirm this mapping.** The channel labels stored *inside* the
> file (`rFDI, rWri, rBic, …`) are the Friel-Lab default TMS-hand template and
> were ignored. The mapping above assumes the electrodes were connected in the
> same order as the muscle list in the email. If the acquisition order differed,
> only this table (top of the script, `MUSCLES = [...]`) needs to change.
>
> These three files are the **upper-limb** run (5 muscles). The **lower-limb**
> run (Rectus femoris, Vastus lateralis, Vastus medialis) is a separate session;
> the same script handles it by editing the `MUSCLES` list.

---

## 3. Pre-processing (applied identically to every muscle and every file)

For each muscle:

1. **Bipolar derivation** — subtract the two electrode channels (removes the
   common-mode signal shared by the pair).
2. **DC removal** — subtract the mean (the raw channels carry a large electrode
   offset).
3. **Band-pass filter** — 4th-order Butterworth, **20–450 Hz**, applied
   zero-phase (`filtfilt`, no time shift). This is the standard surface-EMG
   band (SENIAM).
4. **Notch filter** — **60 Hz** (mains), Q = 30, also zero-phase.

> **Note on these simulation files:** their energy is concentrated below ~20 Hz
> (real surface EMG peaks at 50–150 Hz), so the band-pass removes most of their
> power — expected for synthetic test signals. The pipeline is nonetheless the
> correct one for the real EMG data. Every filter parameter is a one-line change
> at the top of the script if you want to compare against an unfiltered
> (DC-removed only) version.

---

## 4. The three analyses

### 4.1 MVC peaks (file 1)
For each muscle, a **moving-RMS envelope** (250 ms sliding window) is computed
over the entire MVC recording, and its **maximum** is taken as that muscle's MVC
reference. Because each muscle reaches its own maximum during its own effort,
the global peak per channel is the MVC value — no trigger/segmentation is
needed. (The raw rectified peak is also reported for reference.)

### 4.2 Dynamic exercise (file 2)
The signal is split into **6 equal-length segments**; the **RMS** of each
segment is computed. This shows how activation evolves across the movement.

### 4.3 Isometric hold (file 3)
The signal is split into **3 equal-length segments** (initial / central /
final); the **RMS** of each is computed, to compare activation at the start,
middle, and end of the hold. (As noted in the email, the recording need not be
exactly 30 s — the split into three is set in code.)

### 4.4 Normalisation to MVC
Each segment RMS is also expressed as a percentage of that muscle's MVC peak:

```
% MVC = 100 × (segment RMS) / (MVC peak RMS for that muscle)
```

`% MVC` is the recommended headline metric: it is **unit-independent** and
comparable across muscles and across participants.

> **Units.** Amplitudes are reported in **device units (a.u.)**. An absolute
> microvolt conversion was *not* applied because the file does not document the
> full-scale→µV factor. This does **not** affect `% MVC` (the per-channel scale
> cancels), and it does not affect any within-muscle comparison.

---

## 5. Outputs (in `output/`)

| File | Contents |
|------|----------|
| `EMG_results.xlsx` | All tables in one workbook (summary, parameters, MVC peaks, dynamic, isometric, %MVC pivots) |
| `00_recording_summary.csv` | Per-file sampling rate / duration / channels |
| `01_MVC_peaks.csv` | MVC peak per muscle |
| `02_dynamic_6segments.csv` | RMS + %MVC for the 6 dynamic segments |
| `03_isometric_3segments.csv` | RMS + %MVC for the 3 isometric segments |
| `figures/mvc_peaks.png` | Bar chart of MVC peaks |
| `figures/dynamic_trend.png` | %MVC across the 6 dynamic segments |
| `figures/isometric_trend.png` | %MVC for initial / central / final |

---

## 6. Ready-to-paste methods paragraph

> Surface EMG was recorded with a Deymed TruScan system at 4096 Hz. For each
> muscle, the bipolar derivation was computed and band-pass filtered (20–450 Hz,
> 4th-order zero-phase Butterworth) with a 60 Hz notch. The maximal voluntary
> contraction (MVC) reference for each muscle was defined as the peak of a 250 ms
> moving-RMS envelope across the MVC acquisition. For the dynamic task the signal
> was divided into six equal segments and for the isometric task into three equal
> segments (initial, central, final); the RMS of each segment was computed and
> expressed as a percentage of the muscle's MVC.
