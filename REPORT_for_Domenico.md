# EMG Processing — Technical Note

**Prepared for:** Domenico Di Fonza
**Purpose:** document how the three recordings (MVC, dynamic, isometric) were read from
the raw Deymed files and processed into the MVC, segmental-RMS, and %MVC measures. This
covers the signal handling only — the computed values are in `output/` for you to interpret.

---

## 1. File format and signal extraction

The recordings are **Deymed TruScan "V3.0"** files (`.EEG` signal + `.EE_`/`.AN30`/`.TMS`
metadata sidecars). There is no off-the-shelf reader for this format, so the binary layout
was decoded directly and cross-checked before any analysis.

Layout the reader uses:
- 16-byte ASCII magic (`V3.0`), then a 32-bit little-endian **data offset** at byte `0x10`
  (= 2773 here);
- the header holds one descriptor block per channel (sampling rate, channel full-scale,
  label);
- the signal section is **float32, little-endian, 13 channels, multiplexed** (one
  interleaved set of all channels per time point), sampled at **4096 Hz**.

Recording lengths recovered from the files: MVC 1,427,692 samples (348.6 s),
dynamic 762,918 (186.3 s), isometric 184,051 (44.9 s).

The extraction was verified three independent ways:
1. **Size arithmetic** — `(file size − 2773) / 4 bytes / 13 channels` returns an integer
   sample count for all three files.
2. **Embedded markers** — those sample counts match the values stored in each `.EE_`
   marker line.
3. **Data type** — float32 (not int16) is confirmed by signal continuity: per-channel
   lag-1 autocorrelation ≈ 1.0 only under the float32 interpretation.

It was also validated against the lab's own code: `conveeg2mat.m` loads a BrainVision
export via EEGLAB (`pop_loadbv`) and assigns six channels in the order
`R_fdi, R_wri, R_bic, L_fdi, L_wri, L_bic`, which matches the montage stored in the `.EE_`
and confirms the channel order used here. (Their route goes through a BrainVision export;
the reader here parses the Deymed file directly, so that export step isn't needed.)

## 2. Channel configuration and muscle derivation

The 12 EMG inputs form six **bipolar derivations** (each muscle = difference of its
electrode pair). Across all three files, EMG_1–EMG_10 carry signal (five active
derivations), the sixth pair (EMG_11–EMG_12) sits at rail (inactive), and the digital
trigger channel is empty (no event markers — hence segmentation is by equal time division).

The five active derivations were assigned, in acquisition order, to the muscle list you
provided:

| # | Derivation | Muscle |
|---|------------|--------|
| 1 | EMG_1 − EMG_2  | Flexor carpi radialis |
| 2 | EMG_3 − EMG_4  | Biceps brachii |
| 3 | EMG_5 − EMG_6  | Deltoid lateralis |
| 4 | EMG_7 − EMG_8  | Deltoid anterior |
| 5 | EMG_9 − EMG_10 | Upper trapezius |

The labels stored in the file are the lab's default TMS template and were overridden. This
positional mapping should be checked against the actual electrode placement — it's a
single line in the script if the order differed.

## 3. Pre-processing

Per muscle, in order:
1. bipolar derivation (electrode-pair difference);
2. mean removal;
3. band-pass: **20–450 Hz**, 4th-order Butterworth, zero-phase (`filtfilt`);
4. notch: **60 Hz** (mains), zero-phase.

## 4. Computed measures

- **MVC (per muscle):** peak of a **250 ms moving-RMS envelope** over the full MVC
  recording.
- **Dynamic:** recording split into **6 equal-length segments**; **RMS** per segment.
- **Isometric:** recording split into **3 equal-length segments** (initial / central /
  final); **RMS** per segment.
- **Normalisation:** each segment RMS expressed as **% MVC** = 100 × segment RMS ÷ that
  muscle's MVC peak.

## 5. Units

Amplitudes are in **device units (a.u.)**; an absolute µV conversion was not applied
because the raw files don't carry the full-scale→µV factor. The per-channel scale **cancels
in % MVC**, so %MVC is exact regardless of calibration. µV could be added later from a
BrainVision `.vhdr` export if needed.

## 6. Scope

These three files are the **upper-limb** run (five muscles). The **lower-limb** set (rectus
femoris, vastus lateralis, vastus medialis) is a separate session and runs through the same
procedure unchanged.

---

## Outputs

- `output/EMG_results.xlsx` — MVC peaks, dynamic (6-segment) and isometric (3-segment) RMS,
  and % MVC tables.
- `output/*.csv` — the same tables as CSV.
- `output/figures/` — % MVC plots.
- `analysis/emg_analysis.py` — the full procedure (re-runs in one command);
  `METHODS.md` — concise reference and reproduction steps.
