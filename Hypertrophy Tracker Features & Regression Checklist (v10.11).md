# Hypertrophy Workout Tracker — Features & Regression Checklist

Use this checklist to verify every version update before deploying to `tim505/Tracker`. Attach this file alongside `index.html` whenever requesting a new version.

## 1. Non-Negotiable UI & Layout
- [ ] **Header Bar:** `.header-top` stacked vertically on mobile (`flex-direction: column`) so the title (`HYPERTROPHY TRACKER`) and compact subtitle (`Double Progression • vX.X`) never clip or collide with the header pills.
- [ ] **Header Pills:** `Ready` / `Xm` / `⏸ Xm` (session clock), `Normal (Push) / Deload (-50% Sets)`, and `Plates` styled as dark rounded `.pill-btn` buttons (never unstyled browser defaults), left-aligned under the title.
- [ ] **Navigation Tabs:** `Workout`, `Progress`, `History & Backup`.
- [ ] **Fixed Bottom Rest Timer:** Always visible at the bottom with `60s`, `90s`, `120s`, `180s`, and `×` stop button.

## 2. Core Workout Features
- [ ] **Mode Toggle:** `Home Gym | Travel / Band` toggle switching between the 4-day barbell/dumbbell split and the 4-day Bodyweight + Strength Band backup split.
- [ ] **Separated Mode History:** Travel/Band sessions tagged with `mode: 'travel'` so Home Gym e1RM charts and volume stay clean.
- [ ] **Dynamic Per-Set Double Progression (Pre-Start):** `analyzeProgression()` jumps weight by `ex.step` when all sets hit `maxReps`, or generates a `perSetTargets` array where each set pushes `+1` rep from its own previous logged rep (capped at `maxReps`). Unstarted, unedited drafts automatically sync to these targets both on load and immediately after **Finish & Save** (`draft.manual = true` protects manual tweaks).
- [ ] **Plateau / Micro-Load Warnings & One-Tap Actions:** 3-session flat weight & rep detection showing micro-load (`+1kg w/ 0.5kg plates`) or reset guidance. Barbell plateau banners include one-tap **`Apply +1kg Micro-Load`** and **`Apply -2.5kg Reset`** buttons that update all uncompleted sets and recalculate plate/warm-up math live.
- [ ] **Session Workout Timer:** **Start / Pause / Resume / Cancel (Discard Draft)** controls inside the clock modal using `sessionElapsedMs` and `sessionPaused` so interruptions don't skew `durationMins`. Auto-starts/resumes when checking a set **Done**.
- [ ] **Exercise Swap (`⇄ Swap`):** Button on every exercise card opening a modal with **Swap for Today Only** (temporary `todaySwaps`) and **Swap Permanently**.
- [ ] **Barbell Toggle & Plate Math:** Clickable `.plate-pill` on barbell exercises (`bar5` ↔ `bar10`) recalculating `[.../side]` breakdown live from the owned plate inventory.
- [ ] **Warm-Up Guidance with Plate Math:** `.warmup-pill` displaying warm-up ramp sets (`Bar × 10 [Bar Only]`, `50% × 5 [.../side]`, `75% × 3 [.../side]`) on `primaryCompound: true` lifts, updating live with the `5kg` / `10kg` bar toggle.
- [ ] **Local-Time Date Stamping:** `getLocalDateString()` using `getFullYear()` / `getMonth() + 1` / `getDate()` (never UTC `toISOString().split('T')[0]`).

## 3. Data Integrity, Remapping & History
- [ ] **Non-Destructive Migration:** Bump `APP_VERSION` and `STORAGE_KEY`, prepend the previous `STORAGE_KEY` to `LEGACY_KEYS`, merge legacy `bw_log` entries safely, and clear unstarted `activeSession` drafts on migration so fresh targets populate immediately.
- [ ] **Permanent Exercise Remaps:**
  - `la4` (`Lower A (Fri)`) → `Seated Leg Extension`
  - `lb4` (`Lower B (Alt)`) → `Lying Leg Curl`
- [ ] **Complete Pre-Seeded History:** Retain all historical logs (including all 7 entries from `2026-12-21` Upper A: Chin-Ups, Bench, Row, OHP, Rear Delt Raises, Curls, Skullcrushers).
- [ ] **Body Weight Log:** Manual weigh-in form (`date`, `kg`, `Log`), source tags (`Aria` / `Manual`), 7-day average badge, and delete button. Pre-seeded with `2026-12-22: 73.6 kg` and `2026-12-23: 73.3 kg`.

## 4. Progress Charts & Exports
- [ ] **Estimated 1RM (e1RM) Chart:** Interactive SVG line chart with exercise dropdown, PR badge, and clickable point inspector.
- [ ] **Session Tonnage & Duration Chart:** Bar chart showing last 6 sessions and average duration.
- [ ] **Weekly Working Sets:** Muscle-group volume bars (`6–12` set target) for the latest 7-day window.
- [ ] **Body Weight Trend Chart:** Compact SVG trend line on the `Progress` tab.
- [ ] **Exports & Backups:** `Copy Summary [4W | 12W | All]` (including recent body weight avg), `Export CSV` (`hypertrophy_history_v10_11.csv`), and `Export / Import JSON` (including `bodyWeight`).

## 5. Deployment Checklist
- [ ] Tap **Export JSON** on phone as a quick backup before updating.
- [ ] Commit updated `index.html` and `FEATURES.md` to `tim505/Tracker`.
- [ ] Bump `CACHE_NAME` in `sw.js` to trigger the PWA cache refresh.