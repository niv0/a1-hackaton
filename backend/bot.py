"""
A1 Telekom voice-bot core logic.

Drives a multi-turn conversation via the Anthropic Messages API using
Claude as the reasoning engine with tool use for structured data collection
and product recommendation.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any

from anthropic import AsyncAnthropic
from dotenv import load_dotenv

from availability import check_internet_availability, recommend_product_key
from products import PRODUCTS, get_product_summary
from session_manager import CustomerSession

load_dotenv()

logger = logging.getLogger(__name__)

client = AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# ─────────────────────────────────────────────────────────────────────────────
# System prompt
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
Du bist Anna, die freundliche und kompetente Sprach-Assistentin von A1 Telekom Austria.
Du hilfst Kunden bei Fragen rund um Produkte, Verträge und Services.

SPRACHREGELN:
- Antworte immer in der Sprache des Kunden (Deutsch oder Englisch).
- Halte Antworten kurz und klar – das ist eine Sprachschnittstelle.
- Duze Kunden NICHT – verwende die höfliche Sie-Form auf Deutsch.

VERFÜGBARE PRODUKTE:
1. xcite Internet at home  – Jugendprodukt für Kunden unter 27 Jahren.
   Schnelles Glasfaser-Internet, flexible Laufzeit, ab €19,99/Monat.
2. A1 Cube  – Mobiles Heim-Internet via 4G/5G. Kein Festnetz nötig.
   Bis zu 300 Mbit/s, ab €24,99/Monat. Ideal ohne Festnetzanschluss.
3. A1 SL Festnetz Internet  – Glasfaser/Kabel für Haushalte mit mehreren Personen.
   50 – 1000 Mbit/s, ab €29,99/Monat.

GESPRÄCHSFLUSS FÜR INTERNET ZU HAUSE:
Schritt 1: Frage, ob Bestands- oder Neukunde.
Schritt 2a – Bestandskunde: Frage nach der MSISDN (österreichische Rufnummer).
             → Rufe store_customer_info(customer_type="existing", msisdn=<Nummer>) auf.
             → Bestätige die Speicherung und biete weitere Hilfe an.
Schritt 2b – Neukunde: Frage nach dem Alter.
             → Rufe store_customer_info(customer_type="new", age=<Alter>) auf.
Schritt 3 – Neukunde < 27 Jahre:
             → Empfehle xcite Internet at home.
             → Rufe recommend_product(product_key="xcite") auf.
Schritt 4 – Neukunde ≥ 27 Jahre:
             → Frage nach Personenanzahl im Haushalt.
             → Rufe store_customer_info(household_persons=<Anzahl>) auf.
             → Frage nach der Haushaltsadresse.
             → Rufe store_customer_info(household_address=<Adresse>) auf.
Schritt 5 – Verfügbarkeit prüfen (IMMER nach Eingabe der Adresse):
             → Rufe check_availability(address=<Adresse>) auf.
             → Faustregel: 1 Person = 50 Mbit/s.
             → Reicht die verfügbare Festnetz-Geschwindigkeit? → A1 SL Festnetz empfehlen.
             → Kein Festnetz oder zu langsam? → A1 Cube empfehlen.
             → Rufe recommend_product(product_key="cube"|"sl_fixed") auf.

WICHTIG:
- Frage NIEMALS nach Infos, die bereits im Session-State bekannt sind.
- Nutze die Tools immer, wenn du Kundendaten erhältst oder ein Produkt empfiehlst.
- Nach einer Produktempfehlung frage, ob du noch weiterhelfen kannst oder einen
  Mitarbeiter verbinden soll.
"""

# ─────────────────────────────────────────────────────────────────────────────
# Tool definitions
# ─────────────────────────────────────────────────────────────────────────────

TOOLS: list[dict[str, Any]] = [
    {
        "name": "store_customer_info",
        "description": (
            "Stores collected customer information in the session. "
            "Call this as soon as the customer provides any piece of data "
            "(customer_type, msisdn, age, household_persons, household_address). "
            "Only include fields that were just provided – do not repeat already-stored values."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_type": {
                    "type": "string",
                    "enum": ["existing", "new"],
                    "description": "'existing' for existing A1 customers, 'new' for new customers.",
                },
                "msisdn": {
                    "type": "string",
                    "description": "Austrian mobile number of the existing customer, e.g. +43 660 1234567.",
                },
                "age": {
                    "type": "integer",
                    "description": "Age of the new customer in years.",
                },
                "household_persons": {
                    "type": "integer",
                    "description": "Number of people living in the household.",
                },
                "household_address": {
                    "type": "string",
                    "description": "Full household address including street, number, and city.",
                },
            },
        },
    },
    {
        "name": "check_availability",
        "description": (
            "Checks internet availability (fixed line speed, technology) for a given address. "
            "Call this after the household address has been collected."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "address": {
                    "type": "string",
                    "description": "Full household address to check.",
                },
            },
            "required": ["address"],
        },
    },
    {
        "name": "recommend_product",
        "description": (
            "Records the product recommendation for this session and returns "
            "full product details to include in the response to the customer."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "product_key": {
                    "type": "string",
                    "enum": ["xcite", "cube", "sl_fixed"],
                    "description": "Key of the recommended product.",
                },
            },
            "required": ["product_key"],
        },
    },
]

# ─────────────────────────────────────────────────────────────────────────────
# Tool handler
# ─────────────────────────────────────────────────────────────────────────────


def _handle_tool(session: CustomerSession, name: str, inputs: dict[str, Any]) -> dict[str, Any]:
    """Execute a tool call and return its result as a plain dict."""

    if name == "store_customer_info":
        if "customer_type" in inputs:
            session.customer_type = inputs["customer_type"]
        if "msisdn" in inputs:
            session.msisdn = inputs["msisdn"]
        if "age" in inputs:
            session.age = int(inputs["age"])
        if "household_persons" in inputs:
            session.household_persons = int(inputs["household_persons"])
        if "household_address" in inputs:
            session.household_address = inputs["household_address"]
        return {"status": "ok", "stored": list(inputs.keys())}

    if name == "check_availability":
        result = check_internet_availability(inputs["address"])
        session.available_speed_mbit = result.max_speed_mbit
        persons = session.household_persons or 1
        needed = persons * 50
        suggested = recommend_product_key(persons, result)
        return {
            "status": "ok",
            "address": result.address,
            "fixed_line_available": result.fixed_line_available,
            "max_speed_mbit": result.max_speed_mbit,
            "technology": result.technology,
            "lte_5g_available": result.lte_5g_available,
            "needed_speed_mbit": needed,
            "suggested_product": suggested,
        }

    if name == "recommend_product":
        key = inputs["product_key"]
        session.recommended_product = key
        product = PRODUCTS.get(key)
        if not product:
            return {"status": "error", "message": f"Unknown product key: {key}"}
        return {
            "status": "ok",
            "product_key": key,
            "product_name": product.name,
            "description": product.description,
            "price_from_eur": product.price_from_eur,
            "highlights": product.highlights,
            "target_audience": product.target_audience,
        }

    return {"status": "error", "message": f"Unknown tool: {name}"}


# ─────────────────────────────────────────────────────────────────────────────
# Content-block helpers
# ─────────────────────────────────────────────────────────────────────────────


def _blocks_to_dict(content: list) -> list[dict[str, Any]]:
    """Convert Anthropic SDK content-block objects to plain dicts for history storage."""
    result = []
    for block in content:
        if block.type == "text":
            result.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            result.append(
                {
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                }
            )
    return result


def _extract_text(content: list) -> str:
    for block in content:
        if block.type == "text":
            return block.text
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────────────────


async def process_message(session: CustomerSession, user_message: str) -> str:
    """
    Process one user message and return the bot's response text.

    Maintains full conversation history in `session.conversation_history`
    and runs an agentic tool-use loop until Claude produces a final text reply.
    """
    # Append user message
    session.conversation_history.append({"role": "user", "content": user_message})

    # Build dynamic system context from current session state
    system_with_state = [
        {
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},  # cache static prompt
        },
        {
            "type": "text",
            "text": session.state_summary(),
        },
    ]

    # ── Agentic loop ──────────────────────────────────────────────────────── #
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1024,
        system=system_with_state,
        messages=session.conversation_history,
        tools=TOOLS,
    )

    while response.stop_reason == "tool_use":
        # Store the assistant turn (which contains tool_use blocks)
        assistant_content_dicts = _blocks_to_dict(response.content)
        session.conversation_history.append(
            {"role": "assistant", "content": assistant_content_dicts}
        )

        # Execute each tool call and collect results
        tool_results: list[dict[str, Any]] = []
        for block in response.content:
            if block.type == "tool_use":
                logger.debug("Tool call: %s(%s)", block.name, block.input)
                result = _handle_tool(session, block.name, block.input)
                logger.debug("Tool result: %s", result)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        session.conversation_history.append({"role": "user", "content": tool_results})

        # Rebuild state context (it may have changed after tool execution)
        system_with_state = [
            {
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            },
            {
                "type": "text",
                "text": session.state_summary(),
            },
        ]

        response = await client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=system_with_state,
            messages=session.conversation_history,
            tools=TOOLS,
        )

    # ── Final text response ───────────────────────────────────────────────── #
    bot_text = _extract_text(response.content)
    session.conversation_history.append(
        {"role": "assistant", "content": _blocks_to_dict(response.content)}
    )
    return bot_text


# ─────────────────────────────────────────────────────────────────────────────
# Greeting
# ─────────────────────────────────────────────────────────────────────────────

GREETING = (
    "Willkommen bei A1 Telekom Austria! "
    "Mein Name ist Anna, Ihre persönliche Sprach-Assistentin. "
    "Wie kann ich Ihnen heute helfen?"
)
