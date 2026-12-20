import json
import os
import smtplib
from datetime import date, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from garminconnect import Garmin

TRACKER_JSON_PATH = Path(os.getenv("TRACKER_JSON_PATH", "data/tracker.json"))
TOKEN_DIR = Path.home() / ".garminconnect"
CARDIO_TARGET_MINS = 90  # Weekly Zone 2 target for your 2027 ramp


def get_garmin_client() -> Garmin:
    email = os.environ["GARMIN_EMAIL"]
    password = os.environ["GARMIN_PASSWORD"]
    if TOKEN_DIR.exists():
        try:
            client = Garmin()
            client.login(str(TOKEN_DIR))
            return client
        except Exception:
            pass
    client = Garmin(email, password)
    client.login(str(TOKEN_DIR))
    return client


def avg(values):
    nums = [v for v in values if v is not None]
    return round(sum(nums) / len(nums), 1) if nums else None


def fmt_delta(curr, prev, invert=False, as_int=False):
    if curr is None or prev is None:
        return "<span style='color:#94a3b8;'>—</span>"
    diff = round(curr - prev) if as_int else round(curr - prev, 1)
    if diff == 0:
        return "<span style='color:#94a3b8;'>0</span>"
    good = diff < 0 if invert else diff > 0
    color = "#10b981" if good else "#f59e0b"
    sign = "+" if diff > 0 else ""
    val = f"{diff:,}" if as_int else f"{diff}"
    return f"<span style='color:{color};font-weight:700;'>{sign}{val}</span>"


def get_merged_weigh_ins(client: Garmin, start: date, end: date) -> dict:
    by_date = {}
    try:
        comp = client.get_body_composition(start.isoformat(), end.isoformat())
        for entry in comp.get("dateWeightList", []):
            d = entry.get("calendarDate")
            grams = entry.get("weight")
            if d and grams:
                by_date[d] = round(grams / 1000.0, 1)
    except Exception as e:
        print(f"Garmin weigh-in pull skipped: {e}")

    if TRACKER_JSON_PATH.exists():
        tracker = json.loads(TRACKER_JSON_PATH.read_text(encoding="utf-8"))
        for w in tracker.get("weighIns", []):
            d, kg = w.get("date"), w.get("weightKg")
            if d and kg and start.isoformat() <= d <= end.isoformat():
                by_date[d] = round(float(kg), 1)

    return dict(sorted(by_date.items()))


def collect_daily_metrics(client: Garmin, start: date, end: date) -> dict:
    act_cals, rhr, steps = [], [], []
    days = (end - start).days + 1
    for i in range(days):
        d_str = (start + timedelta(days=i)).isoformat()
        try:
            summary = client.get_user_summary(d_str)
            if summary.get("activeKilocalories") is not None:
                act_cals.append(summary["activeKilocalories"])
            if summary.get("restingHeartRate") is not None:
                rhr.append(summary["restingHeartRate"])
            if summary.get("totalSteps") is not None:
                steps.append(summary["totalSteps"])
        except Exception:
            pass

    return {
        "active_cal": avg(act_cals),
        "rhr": avg(rhr),
        "steps": round(avg(steps)) if steps else None,
    }


def split_activities(activities: list) -> tuple[int, int, list]:
    strength_sessions, cardio_mins, rows = 0, 0, []
    for a in activities or []:
        t = (a.get("activityType") or {}).get("typeKey", "").lower()
        name = a.get("activityName") or t.replace("_", " ").title()
        dt = (a.get("startTimeLocal") or "")[:10]
        mins = round((a.get("duration") or 0) / 60)
        avg_hr = a.get("averageHR")
        cals = round(a.get("calories") or 0)

        if "strength" in t:
            strength_sessions += 1
            badge = "<span style='background:#064e3b;color:#6ee7b7;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700;'>LIFT</span>"
        elif any(k in t for k in ("running", "cycling", "walking", "elliptical", "rowing", "cardio")):
            cardio_mins += mins
            badge = "<span style='background:#1e3a8a;color:#93c5fd;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700;'>CARDIO</span>"
        else:
            badge = "<span style='background:#334155;color:#cbd5e1;padding:2px 7px;border-radius:999px;font-size:10.5px;font-weight:700;'>OTHER</span>"

        rows.append(f"""
          <tr style="border-bottom:1px solid #f1f5f9;">
            <td style="padding:8px 4px;font-size:12px;color:#475569;white-space:nowrap;">{dt[5:]}</td>
            <td style="padding:8px 6px;font-size:12.5px;font-weight:600;color:#0f172a;">{badge}  {name}</td>
            <td style="padding:8px 4px;font-size:12px;color:#334155;text-align:right;white-space:nowrap;">{mins}m</td>
            <td style="padding:8px 4px;font-size:12px;color:#334155;text-align:right;white-space:nowrap;">{f'{int(avg_hr)} bpm' if avg_hr else '—'}</td>
            <td style="padding:8px 4px;font-size:12px;color:#334155;text-align:right;white-space:nowrap;">{cals} kcal</td>
          </tr>
        """)
    return strength_sessions, cardio_mins, rows


def build_trend_row(label: str, vals: list, as_int=False) -> str:
    clean = [v for v in vals if v is not None]
    avg_val = (round(sum(clean) / len(clean)) if as_int else round(sum(clean) / len(clean), 1)) if clean else None

    def fmt(v):
        if v is None:
            return "—"
        return f"{v:,}" if as_int else f"{v}"

    cells = []
    for i, v in enumerate(vals):
        is_curr = i == len(vals) - 1
        style = "color:#0f172a;font-weight:700;" if is_curr else "color:#64748b;"
        cells.append(f"<td style='padding:7px 3px;text-align:right;font-size:12px;white-space:nowrap;{style}'>{fmt(v)}</td>")

    avg_cell = f"<td style='padding:7px 3px;text-align:right;font-size:12px;font-weight:700;color:#0284c7;white-space:nowrap;'>{fmt(avg_val)}</td>"
    return f"""
      <tr style="border-bottom:1px solid #f1f5f9;">
        <td style="padding:7px 4px;font-size:12px;font-weight:600;color:#0f172a;">{label}</td>
        {''.join(cells)}
        {avg_cell}
      </tr>
    """
def compute_macro_guidance(str_this, card_this, steps_this, rhr_jump, avg_w_this, avg_w_last) -> dict:
    # Base periodized targets for a cut / lean recomp at ~140g protein
    lift_kcal = 2500
    rest_kcal = 1950
    protein_g = 140
    headline = "Steady Cut Deficit"
    rationale = "Activity and recovery look balanced—keep your standard lift/rest calorie split."

    w_diff = round(avg_w_this - avg_w_last, 2) if (avg_w_this and avg_w_last) else None

    if rhr_jump >= 4:
        lift_kcal, rest_kcal = 2600, 2100
        headline = "Recovery Hold (+100–150 kcal)"
        rationale = f"Resting HR is up +{rhr_jump:.1f} bpm vs last week. Eat slightly closer to maintenance to protect lifting quality and recovery."
    elif w_diff is not None and w_diff < -0.7:
        lift_kcal, rest_kcal = 2650, 2050
        headline = "Protect Strength (+150 kcal Lift Days)"
        rationale = f"Weight dropped {w_diff:+.2f} kg this week (>0.7 kg/wk). Add ~150 kcal of carbs on lift days to hold Upper/Lower output."
    elif w_diff is not None and w_diff >= 0.0 and card_this < 45:
        rest_kcal = 1850
        headline = "Nudge Deficit (-100 kcal Rest Days)"
        rationale = "Weight trend is flat/up with low cardio. Trim ~100 kcal on rest days (or add one 25m Zone 2 walk) to restart the drop."
    elif steps_this and steps_this < 7000 and str_this <= 2:
        rest_kcal = 1850
        headline = "Lower-Output Week (-100 kcal Rest Days)"
        rationale = f"Lighter week ({str_this} lifts, {steps_this:,} steps/day). Shave ~100 kcal on rest days to keep your weekly deficit intact."

    lift_days = min(4, max(2, str_this if str_this >= 2 else 3))
    rest_days = 7 - lift_days
    weekly_avg = round((lift_days * lift_kcal + rest_days * rest_kcal) / 7)

    return {
        "headline": headline,
        "rationale": rationale,
        "lift_kcal": lift_kcal,
        "rest_kcal": rest_kcal,
        "protein_g": protein_g,
        "lift_days": lift_days,
        "rest_days": rest_days,
        "weekly_avg": weekly_avg,
    }

def build_brief_html() -> tuple[str, str]:
    client = get_garmin_client()
    today = date.today()

    # Build 4 weekly windows: [Wk -3, Wk -2, Wk -1, This Wk]
    weeks = []
    for w in (3, 2, 1, 0):
        w_end = today - timedelta(days=w * 7)
        w_start = w_end - timedelta(days=6)
        m = collect_daily_metrics(client, w_start, w_end)
        acts = client.get_activities_by_date(w_start.isoformat(), w_end.isoformat())
        s_cnt, c_min, s_rows = split_activities(acts)
        weeks.append({
            "start": w_start,
            "end": w_end,
            "metrics": m,
            "strength": s_cnt,
            "cardio": c_min,
            "rows": s_rows,
        })

    this_wk = weeks[-1]
    last_wk = weeks[-2]
    this_start = this_wk["start"]
    m_this = this_wk["metrics"]
    m_last = last_wk["metrics"]
    str_this, card_this, session_rows = this_wk["strength"], this_wk["cardio"], this_wk["rows"]
    str_last, card_last = last_wk["strength"], last_wk["cardio"]

    # Weigh-ins (14-day window)
    weigh_ins = get_merged_weigh_ins(client, last_wk["start"], today)
    w_this = [v for d, v in weigh_ins.items() if d >= this_start.isoformat()]
    w_last = [v for d, v in weigh_ins.items() if d < this_start.isoformat()]
    avg_w_this = avg(w_this)
    avg_w_last = avg(w_last)

    # Readiness status (based on daytime RHR since watch isn't worn overnight)
    rhr_jump = (m_this["rhr"] - m_last["rhr"]) if (m_this["rhr"] and m_last["rhr"]) else 0
    amber = rhr_jump >= 4
    macros = compute_macro_guidance(str_this, card_this, m_this["steps"], rhr_jump, avg_w_this, avg_w_last)
    status_bg = "#fef3c7" if amber else "#d1fae5"
    status_fg = "#92400e" if amber else "#065f46"
    status_label = "● AMBER — Watch Fatigue" if amber else "● GREEN — Good to Push"

    # Cardio progress bar
    pct = min(100, round((card_this / CARDIO_TARGET_MINS) * 100)) if CARDIO_TARGET_MINS else 0

    # 4-Week Trend rows
    trend_rows = "".join([
        build_trend_row("Lifts", [w["strength"] for w in weeks], as_int=True),
        build_trend_row("Cardio (m)", [w["cardio"] for w in weeks], as_int=True),
        build_trend_row("Steps", [w["metrics"]["steps"] for w in weeks], as_int=True),
        build_trend_row("RHR (bpm)", [w["metrics"]["rhr"] for w in weeks], as_int=False),
    ])

    # Prompts
    prompts = []
    if avg_w_this and avg_w_last:
        diff = round(avg_w_this - avg_w_last, 2)
        if diff < -0.7:
            prompts.append("Weight dropped quickly (>0.7 kg/wk). Keep an eye on Lower A/B strength and consider adding ~150 kcal on lifting days.")
        elif diff > 0.4:
            prompts.append("Weight trended up faster than maintenance. Consider adding one extra 25–30m Zone 2 session this week.")
        else:
            prompts.append(f"Weight trend steady ({diff:+.2f} kg vs last week). Solid pace.")
    if len(w_this) < 2:
        prompts.append("Only 0–1 weigh-in captured this week—log 2–3 mornings in the Tracker or check Aria sync for a cleaner 7-day average.")
    if card_this < 45:
        prompts.append(f"Cardio is at {card_this} min this week. Aim to add 15–20 easy Zone 2 minutes (115–134 bpm) away from leg days (e.g., Wed or Sat).")
    else:
        prompts.append(f"Cardio hit {card_this} min this week—strong momentum toward your {CARDIO_TARGET_MINS} min target.")
    if str_this < 3:
        prompts.append(f"{str_this} strength session(s) recorded on Garmin this week—keep your 4-day Upper/Lower cadence rolling.")
    if amber:
        prompts.append(f"Resting HR is up +{rhr_jump:.1f} bpm vs last week. Consider trimming 1 set off accessory lifts if legs or energy feel flat.")

    prompt_html = "".join(f"<li style='margin-bottom:8px;line-height:1.45;'>{p}</li>" for p in prompts)
    sessions_html = "".join(session_rows) if session_rows else (
        "<tr><td colspan='5' style='padding:12px;text-align:center;color:#94a3b8;font-size:12.5px;'>No Garmin activities logged in this 7-day window.</td></tr>"
    )

    subject = f"Weekly Training & Recovery Brief — {today.strftime('%d %b %Y')}"

    html = f"""
    <div style="background:#f8fafc;padding:18px 10px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
      <div style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:14px;overflow:hidden;border:1px solid #e2e8f0;box-shadow:0 4px 14px rgba(15,23,42,0.06);">

        <!-- Dark Header Banner -->
        <div style="background:#0f172a;color:#ffffff;padding:20px 22px;">
          <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.08em;color:#34d399;font-weight:700;margin-bottom:4px;">Hypertrophy + Garmin</div>
          <h1 style="margin:0;font-size:21px;font-weight:800;">Weekly Training & Recovery Brief</h1>
          <div style="font-size:12.5px;color:#cbd5e1;margin-top:4px;">{this_start.strftime('%d %b')} – {today.strftime('%d %b %Y')}</div>
          <div style="display:inline-block;margin-top:12px;background:{status_bg};color:{status_fg};font-size:12px;font-weight:800;padding:5px 12px;border-radius:999px;">
            {status_label}
          </div>
        </div>

        <div style="padding:20px 22px;">

          <!-- 1. Weekly Snapshot Table -->
          <h2 style="font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:#64748b;margin:0 0 10px;">1. Weekly Snapshot (vs Last Week)</h2>
          <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:20px;">
            <thead>
              <tr style="border-bottom:2px solid #e2e8f0;color:#64748b;font-size:11px;text-transform:uppercase;">
                <th style="text-align:left;padding:6px 4px;">Metric</th>
                <th style="text-align:right;padding:6px 4px;white-space:nowrap;">This Wk</th>
                <th style="text-align:right;padding:6px 4px;white-space:nowrap;">Last Wk</th>
                <th style="text-align:right;padding:6px 4px;white-space:nowrap;">Δ</th>
              </tr>
            </thead>
            <tbody>
              <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Strength Sessions</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{str_this}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{str_last}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(str_this, str_last, as_int=True)}</td>
              </tr>
              <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Cardio Volume (min)</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{card_this}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{card_last}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(card_this, card_last, as_int=True)}</td>
              </tr>
              <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Avg Body Weight (kg)</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{avg_w_this if avg_w_this else '—'}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{avg_w_last if avg_w_last else '—'}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(avg_w_this, avg_w_last, invert=True)}</td>
              </tr>
              <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Active Cal / Day (kcal)</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{round(m_this['active_cal']) if m_this['active_cal'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{round(m_last['active_cal']) if m_last['active_cal'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(m_this['active_cal'], m_last['active_cal'], as_int=True)}</td>
              </tr>
              <tr style="border-bottom:1px solid #f1f5f9;">
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Avg Daily Steps</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{f"{m_this['steps']:,}" if m_this['steps'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{f"{m_last['steps']:,}" if m_last['steps'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(m_this['steps'], m_last['steps'], as_int=True)}</td>
              </tr>
              <tr>
                <td style="padding:9px 4px;font-weight:600;color:#0f172a;">Avg Resting HR (bpm)</td>
                <td style="padding:9px 4px;text-align:right;font-weight:700;white-space:nowrap;">{m_this['rhr'] if m_this['rhr'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;color:#64748b;white-space:nowrap;">{m_last['rhr'] if m_last['rhr'] else '—'}</td>
                <td style="padding:9px 4px;text-align:right;white-space:nowrap;">{fmt_delta(m_this['rhr'], m_last['rhr'], invert=True)}</td>
              </tr>
            </tbody>
          </table>

          <!-- 2. 4-Week Trend Block -->
          <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;margin-bottom:20px;">
            <div style="font-size:11.5px;text-transform:uppercase;letter-spacing:0.05em;color:#64748b;font-weight:700;margin-bottom:8px;">4-Week Trend</div>
            <table style="width:100%;border-collapse:collapse;">
              <thead>
                <tr style="border-bottom:1px solid #cbd5e1;color:#64748b;font-size:10.5px;text-transform:uppercase;">
                  <th style="text-align:left;padding:4px 4px;">Metric</th>
                  <th style="text-align:right;padding:4px 3px;">-3w</th>
                  <th style="text-align:right;padding:4px 3px;">-2w</th>
                  <th style="text-align:right;padding:4px 3px;">-1w</th>
                  <th style="text-align:right;padding:4px 3px;color:#0f172a;">Now</th>
                  <th style="text-align:right;padding:4px 3px;color:#0284c7;">Avg</th>
                </tr>
              </thead>
              <tbody>
                {trend_rows}
              </tbody>
            </table>
          </div>

          <!-- 3. Cardio Ramp Bar -->
          <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px;margin-bottom:20px;">
            <div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:#0f172a;margin-bottom:6px;">
              <span>Zone 2 Cardio Ramp</span>
              <span style="color:#0284c7;">{card_this} / {CARDIO_TARGET_MINS} min ({pct}%)</span>
            </div>
            <div style="background:#e2e8f0;height:9px;border-radius:999px;overflow:hidden;">
              <div style="background:#0ea5e9;width:{pct}%;height:100%;border-radius:999px;"></div>
            </div>
          </div>
<!-- 3b. Dynamic Calorie & Macro Guidance -->
          <div style="background:#f8fafc;border:1px solid #cbd5e1;border-left:4px solid #0ea5e9;border-radius:10px;padding:13px 15px;margin-bottom:20px;">
            <div style="font-size:11.5px;text-transform:uppercase;letter-spacing:0.05em;color:#0369a1;font-weight:800;margin-bottom:4px;">Next Week Targets — {macros['headline']}</div>
            <div style="font-size:12.5px;color:#334155;margin-bottom:10px;line-height:1.4;">{macros['rationale']}</div>
            <table style="width:100%;border-collapse:collapse;font-size:12.5px;">
              <tr>
                <td style="padding:4px 0;color:#475569;"><strong>Lift Days ({macros['lift_days']}×/wk)</strong></td>
                <td style="padding:4px 0;text-align:right;font-weight:700;color:#0f172a;">{macros['lift_kcal']:,} kcal • {macros['protein_g']}g P</td>
              </tr>
              <tr>
                <td style="padding:4px 0;color:#475569;"><strong>Rest / Z2 Days ({macros['rest_days']}×/wk)</strong></td>
                <td style="padding:4px 0;text-align:right;font-weight:700;color:#0f172a;">{macros['rest_kcal']:,} kcal • {macros['protein_g']}g P</td>
              </tr>
              <tr style="border-top:1px solid #e2e8f0;">
                <td style="padding:6px 0 0;color:#64748b;">Implied 7-Day Average</td>
                <td style="padding:6px 0 0;text-align:right;font-weight:700;color:#0284c7;">~{macros['weekly_avg']:,} kcal / day</td>
              </tr>
            </table>
          </div>
          <!-- 4. Session Breakdown -->
          <h2 style="font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:#64748b;margin:0 0 8px;">2. Sessions Logged This Week</h2>
          <table style="width:100%;border-collapse:collapse;margin-bottom:20px;">
            <tbody>
              {sessions_html}
            </tbody>
          </table>

          <!-- 5. Action Plan / Prompts -->
          <div style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:14px 16px;">
            <h3 style="margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:0.05em;color:#065f46;">3. Action Plan for Next Week</h3>
            <ul style="margin:0;padding-left:18px;font-size:13px;color:#064e3b;">
              {prompt_html}
            </ul>
          </div>

        </div>
      </div>
    </div>
    """
    return subject, html


def send_email(subject: str, html: str):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = os.environ["SMTP_USERNAME"]
    msg["To"] = os.environ["BRIEF_EMAIL_TO"]
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_APP_PASSWORD"])
        server.send_message(msg)


if __name__ == "__main__":
    subj, body = build_brief_html()
    send_email(subj, body)
    print("Weekly brief sent successfully.")