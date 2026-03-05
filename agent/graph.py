# agent/graph.py
import os
from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from agent.flight_api import (
    fetch_flight_offers,
    fetch_hotel_offers,
    format_flight_offers_as_table,
    format_hotel_offers_as_table,
)
from agent.tools import web_search


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


INDIAN_TRAVEL_SITES = ("MakeMyTrip", "Goibibo", "Yatra", "EaseMyTrip", "Cleartrip")


def _is_price_comparison_query(text: str) -> bool:
    """True if user is asking to compare prices for flights or hotels across sites."""
    if not text or not isinstance(text, str):
        return False
    lower = text.lower()
    return any(
        kw in lower
        for kw in (
            "flight",
            "flights",
            "hotel",
            "hotels",
            "stay",
            "accommodation",
            "price",
            "prices",
            "cheapest",
            "compare",
            "comparison",
            "makemytrip",
            "goibibo",
            "yatra",
            "easemytrip",
            "cleartrip",
            "booking",
        )
    )


def _parse_route(user_text: str) -> tuple[str, str]:
    """Extract origin and destination from phrases like 'from X to Y'. Default Delhi–Jaipur."""
    text = (user_text or "").strip().lower()
    origin, dest = "Delhi", "Jaipur"
    if " from " in text and " to " in text:
        parts = text.split(" to ", 1)
        if len(parts) == 2:
            from_part = parts[0].split(" from ")[-1].strip()
            to_part = parts[1].split(" ")[0].strip()
            if from_part and to_part:
                origin = from_part.replace("new ", "").strip()[:20]
                dest = to_part[:20]
    return origin, dest


def _parse_hotel_location(user_text: str) -> str:
    """Extract city/location for hotel search: 'hotels in X', 'stay in X', 'X hotel'."""
    text = (user_text or "").strip().lower()
    for sep in (" in ", " at ", " for "):
        if sep in text:
            after = text.split(sep, 1)[1].strip().split()[0][:25]
            if after and len(after) > 1:
                return after
    if " to " in text:
        return text.split(" to ", 1)[1].strip().split()[0][:25] or "Jaipur"
    return "Jaipur"


def _build_search_queries(user_text: str) -> list[str]:
    """Build targeted search queries for flight and/or hotel price comparison across
    Indian travel sites. Returns a list of short, site-specific queries.
    """
    text = (user_text or "").strip().lower()
    wants_flight = any(w in text for w in ("flight", "fly", "airline", "air "))
    wants_hotel = any(w in text for w in ("hotel", "stay", "accommodation", "lodging"))
    if not wants_flight and not wants_hotel:
        wants_flight = wants_hotel = True

    queries = []
    if wants_flight:
        origin, dest = _parse_route(user_text)
        route = f"{origin} {dest}"
        for site in INDIAN_TRAVEL_SITES[:4]:
            queries.append(f"{route} flight price {site}")
        queries.append(f"{route} cheapest flight India")
        queries.append(f"{route} flight IndiGo Air India SpiceJet price")
    if wants_hotel:
        city = _parse_hotel_location(user_text)
        for site in INDIAN_TRAVEL_SITES[:4]:
            queries.append(f"{city} hotel price {site}")
        queries.append(f"{city} cheapest hotel booking India")

    return queries[:8]


def travel_agent_node(state: AgentState):
    messages: Sequence[BaseMessage] = state["messages"]
    if not messages:
        return {"messages": [AIMessage(content="I didn't receive any message.")]}

    last_msg = messages[-1]
    if not isinstance(last_msg, HumanMessage) or not getattr(last_msg, "content", None):
        return {"messages": [AIMessage(content="Please ask a travel-related question.")]}

    user_text = last_msg.content if isinstance(last_msg.content, str) else str(last_msg.content)
    messages_to_send = list(messages)

    if _is_price_comparison_query(user_text):
        wants_flight = any(
            w in user_text.lower() for w in ("flight", "fly", "airline", "air ")
        )
        wants_hotel = any(
            w in user_text.lower() for w in ("hotel", "stay", "accommodation")
        )
        if not wants_hotel:
            wants_flight = True

        real_flight_table = ""
        real_hotel_table = ""
        if wants_flight:
            origin, dest = _parse_route(user_text)
            print(f"[DEBUG] Fetching flights: {origin} -> {dest}")
            offers = fetch_flight_offers(origin, dest)
            print(f"[DEBUG] Got {len(offers)} flight offers")
            if offers:
                real_flight_table = format_flight_offers_as_table(offers)
                print(f"[DEBUG] Flight table created, length: {len(real_flight_table)}")
        if wants_hotel:
            city = _parse_hotel_location(user_text)
            hotel_offers = fetch_hotel_offers(city)
            if hotel_offers:
                real_hotel_table = format_hotel_offers_as_table(hotel_offers)

        if real_flight_table or real_hotel_table:
            parts = []
            intro_text = "Here are the cheapest flight options I found for you from live Amadeus data:\n\n"
            
            if real_flight_table:
                parts.append(
                    f"{real_flight_table}"
                )
                intro_text = "Here are the cheapest flight options I found for you from live Amadeus data:\n\n"
            if real_hotel_table:
                parts.append(
                    f"{real_hotel_table}"
                )
                if real_flight_table:
                    intro_text = "Here are the cheapest options I found for you from live Amadeus data:\n\n"
                else:
                    intro_text = "Here are the cheapest hotel options I found for you from live Amadeus data:\n\n"
            
            inject = (
                f"IMPORTANT: The user asked for price comparison. Below is REAL live pricing data from Amadeus API.\n\n"
                f"YOUR RESPONSE MUST:\n"
                f"1. Start with: \"{intro_text}\"\n"
                f"2. Copy the table(s) below EXACTLY as provided - do not modify, truncate, or add placeholder text\n"
                f"3. After the complete table(s), add this note: \"These are live prices from Amadeus. You can also check MakeMyTrip, Goibibo, Yatra, or Cleartrip for more options.\"\n\n"
                f"DATA TO DISPLAY:\n\n"
                + "\n\n".join(parts)
            )
            messages_to_send.append(HumanMessage(content=inject))
        else:
            try:
                all_results = []
                queries = _build_search_queries(user_text)[:3]
                for q in queries:
                    out = web_search.invoke({"query": q})
                    if out and "No results found" not in out and "Search failed" not in out:
                        all_results.append(f"Query: {q}\n{out}")
                    if len(all_results) >= 2:
                        break
                if all_results:
                    combined = "\n\n---\n\n".join(all_results)
                    inject = (
                        "IMPORTANT: The user asked to compare flight/hotel prices. "
                        "Web search returned limited information (snippets only, usually no actual prices).\n\n"
                        "YOUR RESPONSE MUST:\n"
                        "1. Explain: \"I found information from Indian travel websites, but web search typically doesn't show actual prices. Here's what I can provide:\"\n\n"
                        "2. Create a markdown table:\n"
                        "   - For FLIGHTS: Source/Website | Route | Price (INR) | Airlines | Notes\n"
                        "   - For HOTELS: Source/Website | Hotel/Location | Price (INR) | Rating/Notes\n"
                        "   - Extract any prices from the snippets if available (rare)\n"
                        "   - If no price found: use 'Check website' in Price column\n"
                        "   - Add the URL in the Notes column as a clickable link\n"
                        "   - For Airlines: extract from snippets OR use 'IndiGo, Air India, SpiceJet, Vistara' for Indian routes\n\n"
                        "3. After the table, add: \"💡 **For real-time prices**: Set up Amadeus API credentials (free at developers.amadeus.com) or visit these booking sites directly.\"\n\n"
                        f"Search results:\n{combined}"
                    )
                    messages_to_send.append(HumanMessage(content=inject))
                else:
                    origin, dest = _parse_route(user_text)
                    route_display = f"{origin} to {dest}"
                    messages_to_send.append(
                        HumanMessage(
                            content="Web search returned no results. Reply with a SHORT message and ONE markdown table.\n\n"
                            "Message: 'Live prices could not be loaded right now. For real prices and airline details, set AMADEUS_CLIENT_ID and AMADEUS_CLIENT_SECRET in your environment (free at developers.amadeus.com), or check the sites below directly.'\n\n"
                            "Table format—use EXACTLY these columns: Source/Website | Route | Price (INR) | Airlines | Notes\n\n"
                            "Table content: one row per site. Route = '" + route_display + "'. "
                            "Price = '—'. Airlines = 'IndiGo, Air India, SpiceJet, Vistara (verify on site)'. "
                            "Notes = 'Check site for live fares'. "
                            "Sites: MakeMyTrip, Goibibo, Yatra, EaseMyTrip, Cleartrip.\n\n"
                            "Then add: 'Verify latest prices on MakeMyTrip, Goibibo, Yatra, or Cleartrip.'"
                        )
                    )
            except Exception as e:
                origin, dest = _parse_route(user_text)
                route_display = f"{origin} to {dest}"
                messages_to_send.append(
                    HumanMessage(
                        content=f"Web search failed. Reply briefly, then ONE table. Columns: Source/Website | Route | Price (INR) | Airlines | Notes. "
                        "Rows: MakeMyTrip, Goibibo, Yatra, Cleartrip. Route = '" + route_display + "'. Price = '—'. Airlines = 'IndiGo, Air India, SpiceJet, Vistara (verify on site)'. Notes = 'Check site for live fares'. "
                        "Add: 'For real prices, set AMADEUS_CLIENT_ID and AMADEUS_CLIENT_SECRET (developers.amadeus.com) or visit the sites above.'"
                    )
                )

    model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
    fallback_models = ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-1.5-flash"]
    models_to_try = [model_name] + [m for m in fallback_models if m != model_name]
    last_error = None
    for m in models_to_try:
        try:
            llm = ChatGoogleGenerativeAI(
                model=m,
                temperature=0.3,
                convert_system_message_to_human=True,
            )
            response = llm.invoke(messages_to_send)
            return {"messages": [response]}
        except Exception as e:
            err_str = str(e)
            not_found = "NOT_FOUND" in err_str or "404" in err_str or "not found" in err_str.lower()
            quota_exhausted = "RESOURCE_EXHAUSTED" in err_str or "429" in err_str
            if not_found or quota_exhausted:
                last_error = e
                continue
            raise
    err_str = str(last_error) if last_error else ""
    if "RESOURCE_EXHAUSTED" in err_str or "429" in err_str:
        err_msg = (
            "All Gemini models hit quota (429). Wait a few minutes or try again later. "
            "Tried: " + ", ".join(models_to_try) + "."
        )
    else:
        err_msg = (
            "No Gemini model available. Tried: " + ", ".join(models_to_try) + ". "
            "Check your API key at aistudio.google.com and ensure generateContent is enabled."
        )
    raise RuntimeError(err_msg) from last_error


def build_travel_agent():
    graph = StateGraph(AgentState)
    graph.add_node("agent", travel_agent_node)
    graph.set_entry_point("agent")
    graph.add_edge("agent", END)
    return graph.compile()