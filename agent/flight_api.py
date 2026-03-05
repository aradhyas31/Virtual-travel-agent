"""
Real flight and hotel prices via Amadeus APIs.
Set in environment: AMADEUS_CLIENT_ID, AMADEUS_CLIENT_SECRET.
Free tier: https://developers.amadeus.com/
"""

import json
import os
import urllib.request
from datetime import datetime, timedelta
from amadeus import Client


amadeus = Client(
    client_id=os.getenv("AMADEUS_CLIENT_ID"),
    client_secret=os.getenv("AMADEUS_CLIENT_SECRET"),
    hostname=os.getenv("AMADEUS_HOSTNAME", "production")  # or "test" or full URL
)

# Common Indian city/airport names to IATA codes
CITY_TO_IATA = {
    "delhi": "DEL",
    "new delhi": "DEL",
    "mumbai": "BOM",
    "bombay": "BOM",
    "jaipur": "JAI",
    "bangalore": "BLR",
    "bengaluru": "BLR",
    "chennai": "MAA",
    "madras": "MAA",
    "kolkata": "CCU",
    "calcutta": "CCU",
    "hyderabad": "HYD",
    "goa": "GOI",
    "kochi": "COK",
    "cochin": "COK",
    "pune": "PNQ",
    "ahmedabad": "AMD",
    "lucknow": "LKO",
    "chandigarh": "IXC",
    "srinagar": "SXR",
    "guwahati": "GAU",
    "thiruvananthapuram": "TRV",
    "trivandrum": "TRV",
}


def _get_token() -> str | None:
    client_id = os.environ.get("AMADEUS_CLIENT_ID")
    client_secret = os.environ.get("AMADEUS_CLIENT_SECRET")
    hostname = os.environ.get("AMADEUS_HOSTNAME", "https://api.amadeus.com")
    if hostname == "test":
        hostname = "https://test.api.amadeus.com"
    elif hostname == "production":
        hostname = "https://api.amadeus.com"
    if not client_id or not client_secret:
        return None
    try:
        body = (
            f"grant_type=client_credentials&client_id={client_id}&client_secret={client_secret}"
        )
        req = urllib.request.Request(
            f"{hostname}/v1/security/oauth2/token",
            data=body.encode(),
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            return data.get("access_token")
    except Exception:
        return None


def _city_to_iata(city: str) -> str | None:
    if not city:
        return None
    key = city.strip().lower()[:30]
    return CITY_TO_IATA.get(key) or CITY_TO_IATA.get(key.replace(" ", ""))


# Common Indian airline codes to names (subset)
CARRIER_NAMES = {
    "6E": "IndiGo",
    "AI": "Air India",
    "UK": "Vistara",
    "SG": "SpiceJet",
    "G8": "Go First",
    "AK": "AirAsia India",
    "I5": "AirAsia India",
    "9W": "Jet Airways",
    "QP": "Akasa Air",
}


def fetch_flight_offers(
    origin: str, destination: str, departure_date: str | None = None
) -> list[dict]:
    """
    Fetch real flight offers from Amadeus. Returns list of dicts with keys:
    price, currency, price_inr (approx), airline, route, source.
    Returns [] if credentials missing or API fails.
    """
    import sys
    
    token = _get_token()
    if not token:
        print("[AMADEUS] No token obtained - credentials missing or invalid", file=sys.stderr)
        return []

    origin_code = _city_to_iata(origin) if isinstance(origin, str) else None
    dest_code = _city_to_iata(destination) if isinstance(destination, str) else None
    
    print(f"[AMADEUS] City mapping: {origin} -> {origin_code}, {destination} -> {dest_code}", file=sys.stderr)
    
    if not origin_code or not dest_code:
        print(f"[AMADEUS] City mapping failed for {origin} or {destination}", file=sys.stderr)
        return []

    if not departure_date or len(departure_date) < 10:
        d = datetime.utcnow() + timedelta(days=7)
        departure_date = d.strftime("%Y-%m-%d")

    hostname = os.environ.get("AMADEUS_HOSTNAME", "https://api.amadeus.com")
    if hostname == "test":
        hostname = "https://test.api.amadeus.com"
    elif hostname == "production":
        hostname = "https://api.amadeus.com"
    
    print(f"[AMADEUS] Using hostname: {hostname}", file=sys.stderr)

    try:
        params = (
            f"originLocationCode={origin_code}&destinationLocationCode={dest_code}"
            f"&departureDate={departure_date}&adults=1&max=10"
        )
        req = urllib.request.Request(
            f"{hostname}/v2/shopping/flight-offers?{params}",
            method="GET",
            headers={"Authorization": f"Bearer {token}"},
        )
        print(f"[AMADEUS] Requesting flight offers: {origin_code} -> {dest_code} on {departure_date}", file=sys.stderr)
        
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception as e:
        print(f"[AMADEUS] API request failed: {e}", file=sys.stderr)
        return []

    offers = data.get("data") or []
    print(f"[AMADEUS] Got {len(offers)} offers from API", file=sys.stderr)
    out = []
    # Approximate conversion to INR for display (update as needed)
    currency_to_inr = {"EUR": 90, "USD": 83, "INR": 1, "GBP": 105}

    for offer in offers[:15]:
        price_obj = offer.get("price") or {}
        total = price_obj.get("grandTotal") or "0"
        currency = price_obj.get("currency", "EUR")
        try:
            price_val = float(total)
        except (TypeError, ValueError):
            continue
        price_inr = price_val * currency_to_inr.get(currency, 90) if currency != "INR" else price_val

        segments = []
        for it in offer.get("itineraries") or []:
            for seg in it.get("segments") or []:
                carrier = seg.get("carrierCode", "")
                segments.append(carrier)
        airline = ", ".join(
            CARRIER_NAMES.get(c, c) for c in segments[:2]
        ) or "—"

        out.append({
            "source": "Amadeus (live)",
            "route": f"{origin_code} → {dest_code}",
            "price": total,
            "currency": currency,
            "price_inr": round(price_inr, 0),
            "airline": airline,
            "notes": "Live price",
        })

    out.sort(key=lambda x: x["price_inr"])
    return out


def format_flight_offers_as_table(offers: list[dict]) -> str:
    """Format flight offers as markdown table: Source/Website | Route | Price (INR) | Airlines | Notes."""
    if not offers:
        return ""

    lines = [
        "| Source/Website | Route | Price (INR) | Airlines | Notes |",
        "| --- | --- | --- | --- | --- |",
    ]
    for o in offers:
        price_display = str(int(o["price_inr"]))
        if o.get("currency") and o["currency"] != "INR":
            price_display += f" (from {o['price']} {o['currency']})"
        lines.append(
            f"| {o.get('source', '—')} | {o.get('route', '—')} | {price_display} | {o.get('airline', '—')} | {o.get('notes', '')} |"
        )
    return "\n".join(lines)


# ---------- Hotel API (same Amadeus credentials) ----------

def _fetch_hotel_list(token: str, city_code: str) -> list[dict]:
    """GET hotel list by IATA city code. Returns list of {hotelId, name, ...}."""
    hostname = os.environ.get("AMADEUS_HOSTNAME", "https://api.amadeus.com")
    if hostname == "test":
        hostname = "https://test.api.amadeus.com"
    elif hostname == "production":
        hostname = "https://api.amadeus.com"
    try:
        req = urllib.request.Request(
            f"{hostname}/v1/reference-data/locations/hotels/by-city?cityCode={city_code}",
            method="GET",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return []
    raw = data.get("data") if isinstance(data, dict) else []
    if not isinstance(raw, list):
        return []
    out = []
    for h in raw[:10]:
        if isinstance(h, dict):
            hotel_obj = h.get("hotel") or h
            hid = hotel_obj.get("hotelId") or hotel_obj.get("id") or h.get("hotelId") or h.get("id")
            name = hotel_obj.get("name") or h.get("name") or "Hotel"
        else:
            continue
        if hid:
            out.append({"hotelId": str(hid).strip()[:20], "name": str(name)[:80]})
    return out


def _fetch_hotel_offers(
    token: str, hotel_ids: list[str], check_in: str, check_out: str
) -> list[dict]:
    """GET hotel offers for given hotel IDs and dates. Returns list of offers with price."""
    if not hotel_ids:
        return []
    hostname = os.environ.get("AMADEUS_HOSTNAME", "https://api.amadeus.com")
    if hostname == "test":
        hostname = "https://test.api.amadeus.com"
    elif hostname == "production":
        hostname = "https://api.amadeus.com"
    ids_param = "&".join(f"hotelIds={h}" for h in hotel_ids[:5])
    try:
        url = (
            f"{hostname}/v3/shopping/hotel-offers?"
            f"{ids_param}&adults=1&checkInDate={check_in}&checkOutDate={check_out}"
        )
        req = urllib.request.Request(
            url,
            method="GET",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode())
    except Exception:
        return []
    # Response: { data: [ { type: 'hotel-offers', hotel: { hotelId, name }, offers: [ { price: { total, currency }, ... } ] } ] }
    raw = data.get("data") if isinstance(data, dict) else []
    if not isinstance(raw, list):
        return []
    out = []
    currency_to_inr = {"EUR": 90, "USD": 83, "INR": 1, "GBP": 105}
    for ho in raw:
        hotel = ho.get("hotel") or {}
        name = hotel.get("name") or "Hotel"
        hid = hotel.get("hotelId") or ""
        for off in (ho.get("offers") or [])[:2]:
            price_obj = off.get("price") or {}
            total = price_obj.get("total") or price_obj.get("totalAmount") or "0"
            currency = price_obj.get("currency", "EUR")
            try:
                price_val = float(total)
            except (TypeError, ValueError):
                continue
            price_inr = price_val * currency_to_inr.get(currency, 90) if currency != "INR" else price_val
            out.append({
                "source": "Amadeus (live)",
                "hotel": str(name)[:60],
                "location": hid[:12] if hid else "—",
                "price": total,
                "currency": currency,
                "price_inr": round(price_inr, 0),
                "notes": "Live price",
            })
    out.sort(key=lambda x: x["price_inr"])
    return out


def fetch_hotel_offers(city_name: str, check_in: str | None = None, check_out: str | None = None) -> list[dict]:
    """
    Fetch real hotel offers from Amadeus for a city. Returns list of dicts with keys:
    source, hotel, location, price_inr, notes. Uses same AMADEUS_CLIENT_ID/SECRET.
    """
    token = _get_token()
    if not token:
        return []
    city_code = _city_to_iata(city_name)
    if not city_code:
        return []
    if not check_in or len(check_in) < 10:
        d = datetime.utcnow() + timedelta(days=14)
        check_in = d.strftime("%Y-%m-%d")
    if not check_out or len(check_out) < 10:
        d = datetime.utcnow() + timedelta(days=16)
        check_out = d.strftime("%Y-%m-%d")
    hotels = _fetch_hotel_list(token, city_code)
    if not hotels:
        return []
    ids = [h["hotelId"] for h in hotels]
    return _fetch_hotel_offers(token, ids, check_in, check_out)


def format_hotel_offers_as_table(offers: list[dict]) -> str:
    """Format hotel offers as markdown: Source/Website | Hotel/Location | Price (INR) | Rating/Notes."""
    if not offers:
        return ""
    lines = [
        "| Source/Website | Hotel/Location | Price (INR) | Rating/Notes |",
        "| --- | --- | --- | --- |",
    ]
    for o in offers:
        price_display = str(int(o["price_inr"]))
        if o.get("currency") and o["currency"] != "INR":
            price_display += f" (from {o['price']} {o['currency']})"
        lines.append(
            f"| {o.get('source', '—')} | {o.get('hotel', '—')} | {price_display} | {o.get('notes', '')} |"
        )
    return "\n".join(lines)
