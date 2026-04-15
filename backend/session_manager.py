from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


# Each entry in conversation_history follows the Anthropic messages format:
#   {"role": "user"|"assistant", "content": str | list[dict]}
MessageHistory = list[dict[str, Any]]


@dataclass
class CustomerSession:
    session_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)

    # Collected during conversation
    customer_type: Optional[str] = None       # "existing" | "new"
    msisdn: Optional[str] = None              # existing customers
    age: Optional[int] = None                 # new customers
    household_persons: Optional[int] = None   # new customers >= 27
    household_address: Optional[str] = None   # new customers >= 27
    available_speed_mbit: Optional[int] = None
    recommended_product: Optional[str] = None  # "xcite" | "cube" | "sl_fixed"

    conversation_history: MessageHistory = field(default_factory=list)

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    def state_summary(self) -> str:
        """Return a compact, text description of the current session state.

        Injected into the system prompt so Claude always knows what has
        already been collected and what step to take next.
        """
        lines = ["=== CURRENT SESSION STATE ==="]
        lines.append(f"customer_type : {self.customer_type or 'not yet known'}")
        if self.msisdn:
            lines.append(f"msisdn        : {self.msisdn}  ← already collected, do NOT ask again")
        if self.age is not None:
            lines.append(f"age           : {self.age}  ← already collected, do NOT ask again")
        if self.household_persons is not None:
            lines.append(f"persons       : {self.household_persons}  ← already collected")
        if self.household_address:
            lines.append(f"address       : {self.household_address}  ← already collected")
        if self.available_speed_mbit is not None:
            lines.append(f"avail. speed  : {self.available_speed_mbit} Mbit/s  ← already checked")
        if self.recommended_product:
            lines.append(f"recommended   : {self.recommended_product}  ← already recommended")
        lines.append("=== END STATE ===")
        return "\n".join(lines)


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[str, CustomerSession] = {}

    def create_session(self) -> CustomerSession:
        session_id = str(uuid.uuid4())
        session = CustomerSession(session_id=session_id)
        self._sessions[session_id] = session
        return session

    def get(self, session_id: str) -> Optional[CustomerSession]:
        return self._sessions.get(session_id)

    def delete(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
