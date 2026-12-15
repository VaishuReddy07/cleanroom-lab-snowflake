"""Generate a reproducible travel-booking sample dataset (fictional people only).

Provider: an online travel agency with customers and bookings.
Partner : a hotel group with its own guest list. A known share of guests are also
          provider customers (same email), which is what the overlap analysis measures.
"""
from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

FIRST = ["Alex", "Sam", "Jordan", "Taylor", "Morgan", "Robin", "Camille", "Noah", "Lina", "Hugo",
         "Ines", "Leo", "Maya", "Omar", "Priya", "Arjun", "Sofia", "Lucas", "Emma", "Yuki"]
LAST = ["Martin", "Bernard", "Dubois", "Moreau", "Laurent", "Garcia", "Rossi", "Muller", "Kumar",
        "Reddy", "Silva", "Novak", "Jensen", "Kowalski", "Haddad", "Nguyen", "Tanaka", "Smith"]
COUNTRIES = {"FR": "EMEA", "DE": "EMEA", "ES": "EMEA", "IT": "EMEA", "GB": "EMEA",
             "US": "AMER", "CA": "AMER", "BR": "AMER", "IN": "APAC", "JP": "APAC"}
CITIES = ["Paris", "Barcelona", "Rome", "Lisbon", "London", "New York", "Tokyo", "Dubai",
          "Bangkok", "Marrakesh", "Berlin", "Amsterdam"]
TIERS = ["Basic", "Silver", "Gold", "Platinum"]
TIER_WEIGHTS = [0.55, 0.25, 0.15, 0.05]
PRODUCTS = ["FLIGHT", "HOTEL", "PACKAGE"]
CHANNELS = ["WEB", "APP", "AGENT"]
PARTNER_SEGMENTS = ["LEISURE", "BUSINESS", "FAMILY"]


def generate(n_customers: int = 5000, n_bookings: int = 20000, n_guests: int = 3000,
             overlap_rate: float = 0.40, seed: int = 42) -> dict[str, pd.DataFrame]:
    if not 0 <= overlap_rate <= 1:
        raise ValueError("overlap_rate must be between 0 and 1")
    if n_guests * overlap_rate > n_customers:
        raise ValueError("not enough provider customers for the requested overlap")
    rng = random.Random(seed)
    start = date(2025, 1, 1)

    customers = []
    for i in range(1, n_customers + 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        country = rng.choice(list(COUNTRIES))
        customers.append({
            "CUSTOMER_ID": i,
            "FULL_NAME": f"{first} {last}",
            "EMAIL": f"{first}.{last}.{i}@example.com".lower(),
            "PHONE": f"+33 6{rng.randint(10_000_000, 99_999_999)}",
            "COUNTRY": country,
            "REGION": COUNTRIES[country],
            "LOYALTY_TIER": rng.choices(TIERS, TIER_WEIGHTS)[0],
            "SIGNUP_DATE": start - timedelta(days=rng.randint(0, 1500)),
        })
    customers_df = pd.DataFrame(customers)

    bookings = []
    for b in range(1, n_bookings + 1):
        c = customers[rng.randrange(n_customers)]
        booked = start + timedelta(days=rng.randint(0, 600))
        product = rng.choice(PRODUCTS)
        base = {"FLIGHT": 320, "HOTEL": 450, "PACKAGE": 1200}[product]
        bookings.append({
            "BOOKING_ID": b,
            "CUSTOMER_ID": c["CUSTOMER_ID"],
            "BOOKING_DATE": booked,
            "TRAVEL_DATE": booked + timedelta(days=rng.randint(3, 180)),
            "DESTINATION_CITY": rng.choice(CITIES),
            "PRODUCT": product,
            "CHANNEL": rng.choice(CHANNELS),
            "REGION": c["REGION"],
            "AMOUNT_EUR": round(base * rng.uniform(0.6, 1.8), 2),
        })
    bookings_df = pd.DataFrame(bookings)

    n_shared = int(n_guests * overlap_rate)
    shared = rng.sample(customers, n_shared)
    guests = []
    for g, c in enumerate(shared, start=1):
        email = c["EMAIL"]
        # Real-world lists differ in case and whitespace; normalisation must still match them.
        if g % 3 == 0:
            email = f"  {email.upper()} "
        guests.append({"GUEST_ID": g, "FULL_NAME": c["FULL_NAME"], "EMAIL": email,
                       "PARTNER_SEGMENT": rng.choice(PARTNER_SEGMENTS)})
    for g in range(n_shared + 1, n_guests + 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        guests.append({"GUEST_ID": g, "FULL_NAME": f"{first} {last}",
                       "EMAIL": f"{first}.{last}.h{g}@example.org".lower(),
                       "PARTNER_SEGMENT": rng.choice(PARTNER_SEGMENTS)})
    guests_df = pd.DataFrame(guests)

    return {"provider_customers": customers_df, "provider_bookings": bookings_df,
            "partner_guests": guests_df}


def write(out_dir: str | Path, **kwargs) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, df in generate(**kwargs).items():
        paths[name] = out / f"{name}.csv"
        df.to_csv(paths[name], index=False)
    return paths


def main() -> None:
    p = argparse.ArgumentParser(description="Generate the CleanRoom Lab sample data")
    p.add_argument("--out", default="data")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    for name, path in write(args.out, seed=args.seed).items():
        print(f"{name}: {path} ({sum(1 for _ in open(path)) - 1} rows)")


if __name__ == "__main__":
    main()
