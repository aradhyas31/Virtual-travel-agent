# Virtual Travel Assistant

A Streamlit-based AI travel agent that helps you compare flight and hotel prices across Indian travel websites (MakeMyTrip, Goibibo, Yatra, EaseMyTrip, Cleartrip).

## Features

- 🤖 AI-powered travel assistant using Google Gemini
- 💬 Chat interface with persistent conversation history
- 📊 Price comparison tables for flights and hotels
- 🗂️ Sidebar with saved chat sessions
- 🔄 Automatic model fallback (tries multiple Gemini models)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set Up API Keys

Create a `.env` file in the project root:

```bash
# Required: Google Gemini API
GOOGLE_API_KEY=your_gemini_api_key_here

# Optional: Override default model
# GEMINI_MODEL=gemini-2.0-flash

# Optional: For REAL flight prices (recommended)
# Get free credentials at https://developers.amadeus.com/register
# AMADEUS_CLIENT_ID=your_amadeus_client_id
# AMADEUS_CLIENT_SECRET=your_amadeus_client_secret
```

**Get Gemini API Key:** Visit [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

### 3. Run the App

```bash
streamlit run app.py
```

## How It Works

### Price Data Sources

The app tries to fetch prices in this order:

1. **Amadeus API** (if credentials are set)
   - Provides REAL, live flight prices
   - Free tier: 2,000 requests/month
   - Sign up at [developers.amadeus.com](https://developers.amadeus.com/register)
   - Set `AMADEUS_CLIENT_ID` and `AMADEUS_CLIENT_SECRET` in `.env`

2. **Web Search** (fallback)
   - Uses DuckDuckGo to search Indian travel sites
   - Returns snippets and links, but **rarely includes actual prices**
   - Good for finding booking links, but not live pricing

### Why You're Not Seeing Exact Prices

**Web search results are limited:** Search engines return brief text snippets from pages, which don't usually contain the actual price numbers. To get real prices, you need:

#### Option 1: Set Up Amadeus API (Recommended)

1. Go to [developers.amadeus.com/register](https://developers.amadeus.com/register)
2. Create a free account (no credit card needed)
3. Create a new Self-Service app and get your API credentials (Client ID and Secret)
4. Add them to your `.env` file:
   ```
   AMADEUS_CLIENT_ID=your_id_here
   AMADEUS_CLIENT_SECRET=your_secret_here
   AMADEUS_HOSTNAME=test
   ```
   **Note:** New Amadeus apps start in "test" mode. Use `AMADEUS_HOSTNAME=test`. When you move to production, change it to `AMADEUS_HOSTNAME=production`.
5. Restart the app

With Amadeus set up, you'll get:
- Real-time flight prices
- Airline names
- Available dates and times
- Direct booking options

#### Option 2: Use the Booking Links

Without Amadeus, the app will:
- Provide a comparison table with booking links
- Direct you to MakeMyTrip, Goibibo, Yatra, etc.
- Let you check live prices on those sites manually

## Usage Examples

```
Find me the cheapest flight from Delhi to Jaipur
```

```
Compare hotel prices in Mumbai
```

```
What's the best time to visit Goa?
```

## Chat History

- All conversations are saved locally in `chat_history/`
- Click "➕ New chat" in the sidebar to start fresh
- Previous chats appear in the sidebar (newest first)
- Chat titles are auto-generated from your first message

## Troubleshooting

### "API key required"
- Make sure `GOOGLE_API_KEY` is set in `.env`
- Restart the app after adding the key

### "Quota exceeded"
- You've hit the free tier limit for Gemini API
- Wait a few minutes or try a different model
- Create a new API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

### "I couldn't find specific prices"
- Web search rarely returns actual prices
- Set up Amadeus API for real prices (see above)
- **Important:** New Amadeus accounts use test credentials - make sure you set `AMADEUS_HOSTNAME=test` in `.env`
- Run `python test_amadeus.py` to verify your credentials work
- Or use the provided booking links to check prices directly

## Tech Stack

- **LangGraph** + **LangChain**: Agent orchestration
- **Google Gemini**: LLM (gemini-2.0-flash, gemini-2.5-flash, gemini-1.5-flash)
- **Streamlit**: Web interface
- **Amadeus API**: Real flight/hotel data (optional)
- **DuckDuckGo**: Web search fallback
- **Python 3.11+**

## Project Structure

```
virtual-travel-agent/
├── app.py                    # Streamlit UI
├── chat_history.py          # Chat persistence
├── agent/
│   ├── graph.py             # LangGraph workflow
│   ├── prompts.py           # System prompts
│   ├── state.py             # State definitions
│   ├── tools.py             # Web search tool
│   └── flight_api.py        # Amadeus API client
├── requirements.txt
├── .env.example
└── README.md
```

## License

MIT
