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


def get_merged_weigh_ins(client: Garmin, start: date, end: date) -> dict:
    by_date = {}

    # 1. Auto-pull from Garmin Connect (Aria -> Garmin)
    try:
        comp = client.get_body_composition(start.isoformat(), end.isoformat())
        for entry in comp.get("dateWeightList", []):
            d = entry.get("calendarDate")
            grams = entry.get("weight")
            if d and grams:
                by_date[d] = round(grams / 1000.0, 1)
    except Exception as e:
        print(f"Garmin weigh-in pull skipped: {e}")

    # 2. Merge manual weigh-ins from Hypertrophy Tracker JSON (overrides same date)
    if TRACKER_JSON_PATH.exists():
        tracker = json.loads(TRACKER_JSON_PATH.read_text(encoding="utf-8"))
        for w in tracker.get("weighIns", []):
            d, kg = w.get("date"), w.get("weightKg")
            if d and kg and start.isoformat() <= d <= end.isoformat():
                by_date[d] = round(float(kg), 1)

    return dict(sorted(by_date.items()))


def build_brief_html() -> tuple[str, str]:
    client = get_garmin_client()
    today = date.today()
    this_week_start = today - timedelta(days=6)
    last_week_start = today - timedelta(days=13)

    weigh_ins = get_merged_weigh_ins(client, last_week_start, today)
    w_this = [v for d, v in weigh_ins.items() if d >= this_week_start.isoformat()]
    w_last = [v for d, v in weigh_ins.items() if d < this_week_start.isoformat()]
    avg_w_this = avg(w_this)
    avg_w_last = avg(w_last)

    act_cals_this, rhr_this, hrv_this = [], [], []
    for i in range(7):
        d_str = (this_week_start + timedelta(days=i)).isoformat()
        try:
            summary = client.get_user_summary(d_str)
            if summary.get("activeKilocalories") is not None:
                act_cals_this.append(summary["activeKilocalories"])
            if summary.get("restingHeartRate") is not None:
                rhr_this.append(summary["restingHeartRate"])
        except Exception:
            pass
        try:
            hrv = client.get_hrv_data(d_str)
            val = (hrv or {}).get("hrvSummary", {}).get("lastNightAvg")
            if val is not None:
                hrv_this.append(val)
        except Exception:
            pass

    avg_cal = avg(act_cals_this)
    avg_rhr = avg(rhr_this)
    avg_hrv = avg(hrv_this)

    activities = client.get_activities_by_date(this_week_start.isoformat(), today.isoformat())
    strength_sessions, cardio_mins = 0, 0
    for a in activities or []:
        t = (a.get("activityType") or {}).get("typeKey", "").lower()
        mins = round((a.get("duration") or 0) / 60)
        if "strength" in t:
            strength_sessions += 1
        elif any(k in t for k in ("running", "cycling", "walking", "elliptical", "rowing", "cardio")):
            cardio_mins += mins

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
        prompts.append("Only 0–1 weigh-in captured this week—log 2–3 mornings in the Tracker or check Aria sync for a cleaner average.")
    if cardio_mins < 45:
        prompts.append(f"Cardio is at {cardio_mins} min this week. Aim to add 15–20 easy Zone 2 minutes away from leg days.")
    else:
        prompts.append(f"Cardio hit {cardio_mins} min this week—nice momentum.")

    subject = f"Weekly Training & Recovery Brief — {today.strftime('%d %b %Y')}"
    weight_line = f"{avg_w_this} kg ({len(w_this)} weigh-in{'s' if len(w_this)!=1 else ''})" if avg_w_this else "No data"
    prompt_items = "".join(f"<li style='margin-bottom:6px;'>{p}</li>" for p in prompts)

    html = f"""
    <div style="font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:560px;margin:0 auto;color:#1c1917;">
      <h2 style="margin-bottom:4px;">Weekly Training & Recovery Brief</h2>
      <p style="color:#78716c;margin-top:0;font-size:13px;">{this_week_start.strftime('%d %b')} – {today.strftime('%d %b %Y')}</p>

      <table style="width:100%;border-collapse:collapse;font-size:14px;margin:16px 0;">
        <tr style="border-bottom:1px solid #e7e5e4;">
          <td style="padding:8px 0;"><strong>Strength Sessions (Garmin)</strong></td>
          <td style="padding:8px 0;text-align:right;">{strength_sessions}</td>
        </tr>
        <tr style="border-bottom:1px solid #e7e5e4;">
          <td style="padding:8px 0;"><strong>Cardio Volume</strong></td>
          <td style="padding:8px 0;text-align:right;">{cardio_mins} min</td>
        </tr>
        <tr style="border-bottom:1px solid #e7e5e4;">
          <td style="padding:8px 0;"><strong>Avg Body Weight (7d)</strong></td>
          <td style="padding:8px 0;text-align:right;">{weight_line}</td>
        </tr>
        <tr style="border-bottom:1px solid #e7e5e4;">
          <td style="padding:8px 0;"><strong>Avg Active Calories / Day</strong></td>
          <td style="padding:8px 0;text-align:right;">{f'{int(avg_cal)} kcal' if avg_cal else '—'}</td>
        </tr>
        <tr style="border-bottom:1px solid #e7e5e4;">
          <td style="padding:8px 0;"><strong>Avg 7-Day HRV</strong></td>
          <td style="padding:8px 0;text-align:right;">{f'{avg_hrv} ms' if avg_hrv else '—'}</td>
        </tr>
        <tr>
          <td style="padding:8px 0;"><strong>Avg Resting HR</strong></td>
          <td style="padding:8px 0;text-align:right;">{f'{avg_rhr} bpm' if avg_rhr else '—'}</td>
        </tr>
      </table>

      <h3 style="margin-bottom:6px;">Prompts for Next Week</h3>
      <ul style="padding-left:18px;font-size:14px;line-height:1.45;">
        {prompt_items}
      </ul>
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