# Contract assumptions

The supplied workspace did not include `CONTRACT.md`. The attached ShiftWatch build plan and data prompt define the current implementation.

- `vib`: mm/s, 1.5–9, higher risk is worse.
- `pm`: overdue days, 0–30, higher is worse.
- `cover`: stock-cover hours, 2–48, lower is worse.
- `delay`: supplier delay hours, 0–24, higher is worse.
- `defect`: percentage, 0.5–8, higher is worse.
- `att`: attendance percentage, 65–100, lower is worse.
- `change`: schedule-change percentage, 0–40, higher is worse.
- `notes`: relevant issue count in the previous 24 hours, 0–6, higher is worse.

The proposed label horizon is the next 8-hour shift. The data generator uses noisy probabilistic sampling. It does not make disruption a deterministic threshold outcome.
