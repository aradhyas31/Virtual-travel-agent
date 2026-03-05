from typing import List, Optional, Tuple, TypedDict


class TravelState(TypedDict, total=False):
    """
    This defines everything the Virtual Travel Assistant knows
    and remembers about the trip and the conversation.
    """

    user_input: str
    destination: Optional[str]
    start_date: Optional[str]
    end_date: Optional[str]
    current_city: Optional[str]
    days: Optional[int]
    budget: Optional[str]
    trip_phase: str
    preferences: List[str]
    chat_history: List[Tuple[str, str]]
    plan: Optional[str]