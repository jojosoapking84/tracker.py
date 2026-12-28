import os
import requests
from datetime import datetime

# Load credentials from environment variables
API_KEY = os.environ.get("FOOTBALL_API_KEY")
PHONE_NUMBER = os.environ.get("WHATSAPP_PHONE") # Format: 27821234567 (no + sign)
WA_API_KEY = os.environ.get("WHATSAPP_API_KEY")

HEADERS = {
    "x-rapidapi-host": "v3.football.api-sports.io",
    "x-rapidapi-key": API_KEY
}

# Target Leagues (Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Eredivisie, PSL)
TARGET_LEAGUES = [39, 140, 78, 135, 61, 88, 288]
TODAY = datetime.utcnow().strftime("%Y-%m-%d")

def get_todays_fixtures():
    url = f"https://api-sports.io{TODAY}"
    res = requests.get(url, headers=HEADERS).json()
    fixtures = res.get("response", [])
    # Filter only for our target leagues
    return [f for f in fixtures if f["league"]["id"] in TARGET_LEAGUES]

def get_over_25_probability(fixture_id):
    url = f"https://api-sports.io{fixture_id}&bet=5" # Bet ID 5 = Goals Over/Under
    res = requests.get(url, headers=HEADERS).json()
    try:
        bookmakers = res["response"][0]["bookmakers"]
        values = bookmakers[0]["bets"][0]["values"]
        for val in values:
            if val["value"] == "Over 2.5":
                odd = float(val["odd"])
                return round((1 / odd) * 100, 1)
    except (IndexError, KeyError):
        return 0.0
    return 0.0

def get_league_standings(league_id, season):
    url = f"https://api-sports.io{league_id}&season={season}"
    res = requests.get(url, headers=HEADERS).json()
    try:
        table = res["response"][0]["league"]["standings"][0]
        return {team["team"]["id"]: team["rank"] for team in table}, len(table)
    except (IndexError, KeyError):
        return {}, 0

def send_whatsapp(message):
    encoded_msg = requests.utils.quote(message)
    url = f"https://callmebot.com{PHONE_NUMBER}&text={encoded_msg}&apikey={WA_API_KEY}"
    requests.get(url)

def main():
    fixtures = get_todays_fixtures()
    if not fixtures:
        print("No target fixtures today.")
        return

    goal_candidates = []
    mismatch_candidates = []
    standings_cache = {}

    for match in fixtures:
        f_id = match["fixture"]["id"]
        league_id = match["league"]["id"]
        season = match["league"]["season"]
        home = match["teams"]["home"]
        away = match["teams"]["away"]
        match_name = f"{home['name']} vs {away['name']} ({match['league']['name']})"

        # 1. Check Goal Probability
        prob = get_over_25_probability(f_id)
        if prob > 0:
            goal_candidates.append((prob, match_name))

        # 2. Check Top 3 vs Bottom 3
        if league_id not in standings_cache:
            standings_cache[league_id] = get_league_standings(league_id, season)
        
        ranks, total_teams = standings_cache[league_id]
        home_rank = ranks.get(home["id"])
        away_rank = ranks.get(away["id"])

        if home_rank and away_rank and total_teams >= 6:
            is_mismatch = (home_rank <= 3 and away_rank >= total_teams - 2) or \
                          (away_rank <= 3 and home_rank >= total_teams - 2)
            if is_mismatch:
                gap = abs(home_rank - away_rank)
                mismatch_candidates.append((gap, f"{match_name} [#{home_rank} vs #{away_rank}]"))

    # Sort and slice top 2 for each
    top_goals = sorted(goal_candidates, key=lambda x: x[0], reverse=True)[:2]
    top_mismatches = sorted(mismatch_candidates, key=lambda x: x[0], reverse=True)[:2]

    # Build WhatsApp Message
    msg = f"⚽ *Daily Soccer Tracker ({TODAY})*\n\n"
    msg += "🔥 *Top 2 High-Scoring Picks (Over 2.5):*\n"
    if top_goals:
        for prob, name in top_goals:
            msg += f"• {name} — *{prob}%*\n"
    else:
        msg += "• None found today\n"

    msg += "\n📊 *Top 2 Table Mismatches (Top 3 vs Bottom 3):*\n"
    if top_mismatches:
        for _, name in top_mismatches:
            msg += f"• {name}\n"
    else:
        msg += "• None found today\n"

    send_whatsapp(msg)
    print("Alert sent successfully!")

if __name__ == "__main__":
    main()
