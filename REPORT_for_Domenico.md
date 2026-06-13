# EMG Analysis — Plain-Language Report

**For:** Domenico Di Fonza
**What this is:** a step-by-step, non-technical explanation of how the three EMG
recordings were read, cleaned, and turned into the results — and what the results say.

---

## In one paragraph

You sent three recordings of muscle electrical activity (EMG) from five arm/shoulder
muscles: one where each muscle pushed as hard as it could (the "maximum" test), one
during a moving exercise, and one during a ~30-second static hold. I opened the files,
cleaned up the signals, measured how strongly each muscle was working, and expressed
everything as a **percentage of each muscle's own maximum** so the five muscles can be
compared fairly. All the numbers, tables, and charts are in the `output` folder.

---

## A few words you'll see (kept simple)

- **EMG** – the tiny electrical signal a muscle produces when it contracts. Bigger
  signal = harder the muscle is working.
- **The five muscles** (in the order they were recorded):
  1. Flexor carpi radialis (a forearm muscle)
  2. Biceps brachii (front of the upper arm)
  3. Deltoid lateralis (side of the shoulder)
  4. Deltoid anterior (front of the shoulder)
  5. Upper trapezius (top of the shoulder/neck)
- **"Activation level"** – how strongly a muscle is working at a given moment. We measure
  it as the *average size of the EMG wiggles* over a stretch of time (the technical name
  is **RMS** — think of it as the signal's "loudness").
- **MVC** – *Maximum Voluntary Contraction*: the strongest a muscle can push. We use each
  muscle's own maximum as its **100% reference**.
- **% MVC** – activation expressed as a percentage of that muscle's maximum. This is the
  main number to read: 50% MVC means "the muscle was working at half of its maximum."

---

## How it was done — step by step

### Step 1 — Opening the recordings
The files come from the lab's Deymed machine in a special format that ordinary programs
can't open directly. I wrote a small reader that decodes them. From the files themselves
I confirmed:
- the machine recorded **4096 measurements per second**, and
- there were **5 muscles** actually connected (the recording slots for a 6th muscle pair
  were empty, and there were no event-marker pulses).

So nothing was assumed — the muscle count, the speed, and the durations were all read
straight out of the files.

### Step 2 — Building each muscle's signal
Each muscle is measured by **two electrodes**, and the muscle's true signal is the
*difference* between them (this is standard — it cancels out interference picked up by
both electrodes equally). I computed that difference for each of the five muscles.

### Step 3 — Cleaning the signal
Raw EMG carries some unwanted content: a slow "baseline drift," and electrical hum from
the mains power. I removed both with standard filters, leaving only the genuine muscle
activity. (Technical note for the record: a 20–450 Hz band-pass plus a 60 Hz notch — the
standard surface-EMG settings.)

### Step 4 — Measuring activation
For every muscle I measured its **activation level** (the average size of the EMG, i.e.
RMS). This single number captures "how hard the muscle was working."

### Step 5 — The three analyses you asked for
- **Maximum test (MVC):** for each muscle I found its **highest activation** across the
  whole recording — that becomes the muscle's personal 100%.
- **Dynamic exercise:** I split the recording into **6 equal time slices** and measured
  activation in each, so you can see how it changes from the start to the end of the
  movement.
- **Static hold (isometric):** I split the recording into **3 equal parts — beginning,
  middle, end** — to see whether activation rises or falls as the hold goes on.

### Step 6 — Making muscles comparable
Finally I divided each activation value by that muscle's maximum and multiplied by 100,
giving **% MVC**. Now a forearm muscle and a shoulder muscle can be compared on the same
0–100% scale.

---

## The results

### 1) Maximum test — each muscle's peak (its personal 100%)
This is the reference each muscle is measured against; the actual numbers matter less than
the fact that every muscle reached a clear maximum.

| Muscle | Reached a clear maximum? |
|---|---|
| Flexor carpi radialis | yes |
| Biceps brachii | yes |
| Deltoid lateralis | yes |
| Deltoid anterior | yes |
| Upper trapezius | yes |

### 2) Dynamic exercise — activation across the movement (% of each muscle's max)

| Muscle | Slice 1 | 2 | 3 | 4 | 5 | 6 |
|---|--:|--:|--:|--:|--:|--:|
| Flexor carpi radialis | 6 | 11 | 13 | 15 | 12 | 14 |
| Biceps brachii | 13 | 16 | 11 | 13 | 10 | 18 |
| Deltoid lateralis | 13 | 24 | 33 | 21 | 32 | 20 |
| Deltoid anterior | 5 | 18 | 17 | 16 | 16 | 15 |
| Upper trapezius | 14 | 18 | 26 | 25 | 27 | 24 |

*What it shows:* the shoulder muscles (deltoid lateralis, upper trapezius) work hardest;
activation is lowest at the very start and rises once the movement is underway. Chart:
`output/figures/dynamic_trend.png`.

### 3) Static hold — beginning vs middle vs end (% of each muscle's max)

| Muscle | Beginning | Middle | End |
|---|--:|--:|--:|
| Flexor carpi radialis | 16 | 14 | 17 |
| Biceps brachii | 16 | 12 | 14 |
| Deltoid anterior | 31 | 44 | 46 |
| Deltoid lateralis | 52 | 61 | 67 |
| Upper trapezius | 56 | 66 | 71 |

*What it shows:* the shoulder muscles (deltoids, trapezius) climb steadily from beginning
to end — the classic sign of a muscle working harder to keep going during a sustained
hold — while the forearm and biceps stay low and steady. Chart:
`output/figures/isometric_trend.png`.

---

## A few honest notes (please read)

1. **Muscle order — please confirm.** The machine's files store the lab's old default
   labels (for a different study), so I ignored them and assigned your five muscles **in
   the order you listed them in the email**. If the electrodes were actually connected in
   a different order, just tell me and I'll relabel — it's a one-line change, no
   reprocessing needed.
2. **These are the "simulation" files.** They behave like a rehearsal of the protocol
   rather than real muscle data, exactly as you described. The important thing is that the
   *method* is correct and ready for the real recordings with the children.
3. **Upper limb only.** These three files contain the five **upper-limb** muscles. The
   three **lower-limb** muscles (rectus femoris, vastus lateralis, vastus medialis) are a
   separate session — send those files and the same procedure runs on them unchanged.
4. **Units.** Results are given as **% of maximum**, which is the right way to compare
   muscles and participants and needs no special calibration. (Absolute microvolts aren't
   necessary for any of this; if you ever need them, one extra export file from the Deymed
   software would let me add them.)

---

## Where everything is

- **Results to open in Excel:** `output/EMG_results.xlsx`
- **Charts:** `output/figures/`
- **Same tables as plain CSV:** `output/01_…`, `02_…`, `03_…`
- **The exact recipe (for your records / a methods section):** `METHODS.md`
- **The program that produced it all:** `analysis/emg_analysis.py` (re-runs in one step)
