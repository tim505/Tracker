# Hypertrophy Workout Tracker — Features & Regression Checklist

Use this checklist to verify every version update before deploying to `tim505/Tracker`. Attach this file alongside `index.html` whenever requesting a new version.

## 1. Non-Negotiable UI & Layout
- [x] **Header Bar (Mobile Stacked):** `.header-top` vertical flex layout so `HYPERTROPHY TRACKER` never clips or collides with the pill row on narrow phone viewports, plus compact subtitle (`Double Progression • v10.13`).
- [x] **Header Pills:** `Ready` / `Xm` / `⏸ Xm` (session clock), `Normal (Push) / Deload (-50% Sets)`, and `Plates` styled as dark rounded `.pill-btn` buttons.
- [x] **Navigation Tabs:** `Workout`, `Progress`, `History & Backup`.
- [x] **Fixed Bottom Rest Timer:** Always visible at the bottom with `60s`, `90s`, `120s`, `180s`, and `×` stop button.

## 2. Core Workout Features
- [x] **Mode Toggle:** `Home Gym | Travel / Band` toggle switching between the 4-day barbell/dumbbell split and the 4-day Bodyweight + Strength Band backup split.
- [x] **Separated Mode History:** Travel/Band sessions tagged with `mode: 'travel'` so Home Gym e1RM charts and volume stay clean.
- [x] **Exercise Swap (`⇄ Swap`):** Button on every exercise card opening a modal with **Swap for Today Only** (`todaySwaps`) and **Swap Permanently**.
- [x] **Inline Exercise History Peek (`📊`):** Button on every exercise card expanding the last 5 logged sessions (with effort tag if saved) right underneath the title.
- [x] **Barbell Toggle, Plate Math & Per-DB Labels:** Clickable `.plate-pill` on barbell exercises (`bar5` ↔ `bar10`) recalculating `[.../side]` breakdown live from owned plate inventory, plus explicit `Per DB` suffix on `db1` exercises.
- [x] **Warm-Up Per-Side Plate Guidance:** `.warmup-pill` displaying warm-up ramp sets (`Bar × 10 [Bar Only]`, `50% × 5 [.../side]`, `75% × 3 [.../side]`) on `primaryCompound: true` lifts, updating live on bar toggle.
- [x] **Dynamic Per-Set Double Progression:** `analyzeProgression()` computes `perSetTargets` so each set pushes `+1` rep from its own previous logged rep (capped at `maxReps`), bumping weight when all sets hit `maxReps`. Unstarted, unedited drafts auto-sync on load and immediately after **Finish & Save** (`draft.manual = true` protects manual edits).
- [x] **Per-Exercise Effort / RIR Tag:** Compact `Easy` / `On Target` / `Grind` pills on each exercise card. Saved to history; if all sets hit `maxReps` with `Grind`, `analyzeProgression()` holds weight (`⏸ Hold (Grind)`) instead of bumping early.
- [x] **Intra-Session Set Adjustment Prompt:** When checking Set 1 `Done` and missing or beating the target by 2+ reps, shows a one-tap banner offering to adjust remaining uncompleted sets by `-1` or `+1` rep.
- [x] **Superset Auto-Jump & Paired Rest:** Completing `Superset A1/B1/C1` starts the exercise's short transition rest (`ex.rest`, typically `15s`) and smoothly scrolls to the paired `A2/B2/C2` card; completing the second exercise starts the full round rest.
- [x] **Active Plateau Actions:** 3-session barbell plateau banner includes one-tap **`Apply +1kg Micro-Load`** and **`Apply -2.5kg Reset`** buttons that update all uncompleted sets and plate/warm-up math.
- [x] **Session Timer Controls:** **Start / Pause / Resume / Cancel (Discard Draft)** inside the Session Workout Timer modal using `sessionElapsedMs` and `sessionPaused`.
- [x] **Local-Time Date Stamping:** `getLocalDateString()` using `getFullYear()` / `getMonth() + 1` / `getDate()`.

## 3. Data Integrity, Remapping & History
- [x] **Non-Destructive Migration:** Bump `APP_VERSION` (`10.13`) and `STORAGE_KEY` (`hypertrophy_tracker_v10_13`), prepend `hypertrophy_tracker_v10_12` to `LEGACY_KEYS`, clear stale uncompleted drafts on migration, and merge legacy `bw_log` entries safely.
- [x] **Permanent Exercise Remaps:**
  - `la4` (`Lower A (Fri)`) → `Seated Leg Extension`
  - `lb4` (`Lower B (Alt)`) → `Lying Leg Curl`
- [x] **Complete Pre-Seeded History:** Retain all historical logs (including all 7 entries from `2026-12-21` Upper A).
- [x] **Body Weight Log:** Manual weigh-in form (`date`, `kg`, `Log`), source tags (`Aria` / `Manual`), 7-day average badge, and delete button. Pre-seeded with `2026-12-22: 73.6 kg` and `2026-12-23: 73.3 kg`.

## 4. Progress Charts & Exports
- [x] **Bodyweight-Adjusted e1RM Fix:** For `Weighted / Bodyweight Chin-Ups` and `Neutral / Overhand Pull-Ups`, `calcE1RM()` uses `(closestBodyWeight + addedWeight) * (1 + bestReps / 30)` across the **e1RM chart**, **Copy Summary**, and **CSV export**.
- [x] **Estimated 1RM (e1RM) Chart:** Interactive SVG line chart with exercise dropdown, PR badge, and clickable point inspector.
- [x] **Session Tonnage & Duration Chart:** Bar chart showing last 6 sessions and average duration.
- [x] **Weekly Working Sets:** Muscle-group volume bars (`6–12` set target) for the latest 7-day window.
- [x] **Body Weight Trend Chart:** Compact SVG trend line on the `Progress` tab.
- [x] **Exports & Backups:** `Copy Summary [4W | 12W | All]`, `Export CSV` (`hypertrophy_history_v10_13.csv`), `Copy JSON`, one-tap **`Download .json`** (`hypertrophy_backup_v10_13.json`), `Import JSON`, and `Last Backup` timestamp.

## 5. Deployment Checklist
- [ ] Tap **Download .json** or **Copy JSON** on phone as a quick backup before updating.
- [ ] Commit updated `index.html` and `FEATURES.md` to `tim505/Tracker`.
- [ ] Bump `CACHE_NAME` in `sw.js` to trigger the PWA cache refresh.
