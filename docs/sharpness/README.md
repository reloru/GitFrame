# Sharpness, reimagined

Status: in progress. Concepts are filled in as the measurements behind them
land; see [process.md](process.md) for how each was reached.

Today every captured frame gets one whole-picture blur score (Crété et al.
2007) as it is captured, shown as a number on its tile, and the gallery can
sort by it. This folder works out what the feature could become instead.

## Concepts

Each concept is a real option, written to the same template:

- **What the user sees**
- **When grading happens**: at capture, from a scan before capture, or
  deferred and relative to other frames
- **Method** and the measurement it rests on
- **Decoder, memory and cost**
- **Fit with the app's rules** (frame-centre times, duplicates, caps, iOS
  wake, nothing stored)
- **Build plan and tests**
- **Risks and how it degrades**

1. *(pending)*

## Experiments

See [experiments/README.md](experiments/README.md).
