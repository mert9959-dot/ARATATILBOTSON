"""Agri (AJI) -> Istanbul (IST/SAW) ucus takip botu. Sonuclari Telegram'a yollar."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from fast_flights import FlightQuery, Passengers, create_query, get_flights

ORIGIN = "AJI"
DESTS = ["IST", "SAW"]
DATES = ["2027-01-22", "2027-01-23"]
CURRENCY = "TRY"
TOP_N = 8  # her tarih icin en fazla kac ucus gosterilsin


def fetch(date: str, dest: str):
    q = create_query(
        flights=[FlightQuery(date=date, from_airport=ORIGIN, to_airport=dest)],
        seat="economy",
        trip="one-way",
        passengers=Passengers(adults=1),
        language="tr",
        currency=CURRENCY,
    )
    return list(get_flights(q))


def fmt_time(dt) -> str:
    return f"{dt.time[0]:02d}:{dt.time[1]:02d}"


def fmt_duration(total_min: int) -> str:
    return f"{total_min // 60}s {total_min % 60:02d}dk"


def fmt_flight(dest: str, f) -> str:
    segs = f.flights
    first, last = segs[0], segs[-1]
    total = sum(s.duration for s in segs)
    stops = "direkt" if len(segs) == 1 else f"{len(segs) - 1} aktarma"
    airline = ", ".join(dict.fromkeys(f.airlines)) or "?"
    price = f"{f.price:,}".replace(",", ".") + " ₺" if f.price else "fiyat yok"
    return (
        f"• {fmt_time(first.departure)} → {fmt_time(last.arrival)} ({last.to_airport.code}) "
        f"| {airline} | {fmt_duration(total)} | {stops} | {price}"
    )


def build_message() -> str:
    now = datetime.now(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")
    lines = [f"✈️ Ağrı → İstanbul ({now})"]
    for date in DATES:
        rows, errors = [], []
        for dest in DESTS:
            try:
                for f in fetch(date, dest):
                    rows.append((f.price or 10**12, dest, f))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{dest}: {type(e).__name__}")
        d = datetime.strptime(date, "%Y-%m-%d").strftime("%d.%m.%Y")
        lines.append(f"\n📅 {d}")
        if not rows:
            lines.append("Uçuş bulunamadı" + (f" ({', '.join(errors)})" if errors else ""))
            continue
        rows.sort(key=lambda r: r[0])
        for _, dest, f in rows[:TOP_N]:
            lines.append(fmt_flight(dest, f))
        if errors:
            lines.append(f"⚠️ Hata: {', '.join(errors)}")
    return "\n".join(lines)


def send(text: str):
    token = os.environ["TELEGRAM_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    r = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat_id, "text": text[:4000]},
        timeout=30,
    )
    r.raise_for_status()


if __name__ == "__main__":
    msg = build_message()
    print(msg)
    if "--dry" not in sys.argv:
        send(msg)
