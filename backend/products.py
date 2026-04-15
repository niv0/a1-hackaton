from dataclasses import dataclass


@dataclass
class Product:
    key: str
    name: str
    description: str
    min_speed_mbit: int
    max_speed_mbit: int
    price_from_eur: float
    target_audience: str
    highlights: list[str]


PRODUCTS: dict[str, Product] = {
    "xcite": Product(
        key="xcite",
        name="xcite Internet at home",
        description=(
            "Das Jugend-Internetprodukt von A1 für Kunden unter 27 Jahren. "
            "Schnelles Glasfaser-Internet mit flexiblen Vertragsoptionen und "
            "besonders günstigen Konditionen für junge Kundinnen und Kunden."
        ),
        min_speed_mbit=50,
        max_speed_mbit=1000,
        price_from_eur=19.99,
        target_audience="Kunden unter 27 Jahren",
        highlights=[
            "Spezielle Jugendkonditionen ab €19,99/Monat",
            "Bis zu 1 Gbit/s Download",
            "Flexible Laufzeit ohne lange Bindung",
            "Inkl. A1 Router",
            "Keine Anschlussgebühr im ersten Jahr",
        ],
    ),
    "cube": Product(
        key="cube",
        name="A1 Cube",
        description=(
            "Mobiles Heim-Internet via 4G/5G LTE-Router – ganz ohne Festnetzanschluss. "
            "Einfach Strom anstecken und sofort lossurfen. Ideal für Gebiete ohne "
            "Glasfaseranschluss oder für Kundinnen und Kunden, die Flexibilität schätzen."
        ),
        min_speed_mbit=10,
        max_speed_mbit=300,
        price_from_eur=24.99,
        target_audience="Haushalte ohne Festnetzanschluss oder mit moderatem Datenbedarf",
        highlights=[
            "Bis zu 300 Mbit/s via 4G/5G",
            "Plug & Play – kein Techniker erforderlich",
            "Kein Festnetzanschluss notwendig",
            "Ab €24,99/Monat",
            "Inkl. A1 Cube Router",
            "Österreichweites Netz",
        ],
    ),
    "sl_fixed": Product(
        key="sl_fixed",
        name="A1 SL Festnetz Internet",
        description=(
            "Zuverlässiges Glasfaser-/Kabelnetz-Internet für Haushalte mit mehreren "
            "Personen und hohem Datenbedarf. Verfügbar in verschiedenen "
            "Geschwindigkeitsstufen – von 50 Mbit/s bis 1 Gbit/s."
        ),
        min_speed_mbit=50,
        max_speed_mbit=1000,
        price_from_eur=29.99,
        target_audience="Haushalte mit mehreren Personen und hohem Datenbedarf",
        highlights=[
            "Verfügbar mit 50 / 100 / 200 / 500 / 1000 Mbit/s",
            "Glasfaser- und Kabelnetzqualität",
            "Ab €29,99/Monat",
            "Inkl. A1 WLAN-Router",
            "Bis zu 5 Geräte gleichzeitig mit Highspeed",
            "24/7 Kundenservice",
        ],
    ),
}


def get_product_summary(key: str) -> str:
    """Return a short, voice-friendly product summary."""
    p = PRODUCTS.get(key)
    if not p:
        return "Produkt nicht gefunden."
    highlights = " | ".join(p.highlights[:3])
    return (
        f"{p.name}: {p.description} "
        f"Highlights: {highlights}. "
        f"Preis ab €{p.price_from_eur:.2f}/Monat."
    )
