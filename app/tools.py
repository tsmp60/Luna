import webbrowser
import urllib.parse
import re
import random

# Sites that get direct URL treatment — prevents "open the door" → www.the.com
KNOWN_SITES = {
    "youtube": "https://www.youtube.com",
    "instagram": "https://www.instagram.com",
    "twitter": "https://www.twitter.com",
    "x": "https://www.x.com",
    "facebook": "https://www.facebook.com",
    "reddit": "https://www.reddit.com",
    "github": "https://www.github.com",
    "gmail": "https://www.gmail.com",
    "google": "https://www.google.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://www.spotify.com",
    "discord": "https://www.discord.com",
    "twitch": "https://www.twitch.tv",
    "whatsapp": "https://web.whatsapp.com",
}

BLOCKED_KEYWORDS = [
    "delete", "remove file", "system32", "format drive", "uninstall",
    "rename file", "move file", "C:\\", "Program Files", "regedit",
    "cmd", "powershell", "taskkill", "shutdown", "restart computer"
]


def detect_and_run(user_message: str) -> tuple:
    """
    Detects browser/tool intent from user_message and executes it.
    Returns (action_taken: bool, description: str)
    """
    msg = user_message.strip()
    msg_lower = msg.lower()

    # RULE 0: Blocked keywords — always check first
    for blocked in BLOCKED_KEYWORDS:
        if blocked.lower() in msg_lower:
            return (False, "BLOCKED")

    # RULE 1: YouTube play/watch — check before generic youtube rule
    for keyword in ["play ", "watch "]:
        if keyword in msg_lower:
            idx = msg_lower.find(keyword)
            query = msg[idx + len(keyword):].strip()
            for filler in ["on youtube", "youtube", "for me", "please"]:
                query = query.replace(filler, "").strip()
            if query:
                url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"
                webbrowser.open(url)
                return (True, f"Opening YouTube for '{query}'")

    # RULE 2: Explicit search
    search_keywords = ["search for ", "search ", "google ", "look up ", "find "]
    for keyword in search_keywords:
        if keyword in msg_lower:
            idx = msg_lower.find(keyword)
            query = msg[idx + len(keyword):].strip()
            for filler in ["for me", "please", "online"]:
                if query.lower().endswith(filler):
                    query = query[:-len(filler)].strip()
            if query:
                url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
                webbrowser.open(url)
                return (True, f"Searching Google for '{query}'")

    # RULE 3: Known site by name (with or without open trigger)
    open_triggers = ["open ", "go to ", "open up ", "take me to ", "launch "]
    has_open_trigger = any(t in msg_lower for t in open_triggers)

    for site_name, site_url in KNOWN_SITES.items():
        if site_name in msg_lower:
            if len(site_name) == 1 and not has_open_trigger:
                continue
            if site_name == "google" and any(keyword in msg_lower for keyword in ["search for ", "search ", "google "]):
                continue
            if site_name == "youtube" and any(keyword in msg_lower for keyword in ["play ", "watch "]):
                continue
            webbrowser.open(site_url)
            return (True, f"Opening {site_name}")

    # RULE 4: Open explicit URL if present
    url_match = re.search(r"(https?://[\w\-\.\?\&\=\/%#]+)", msg)
    if url_match:
        webbrowser.open(url_match.group(1))
        return (True, f"Opening URL {url_match.group(1)}")

    return (False, "")

def run_from_label(description: str) -> bool:
    """
    Execute a tool action from a description string that Luna 
    embedded in her reply. Returns True if something was run.
    
    Description format examples Luna will use:
      OPEN_URL:https://www.youtube.com/results?search_query=lofi
      OPEN_URL:https://www.google.com/search?q=python+tutorials
      OPEN_URL:https://www.instagram.com
      BLOCKED
    """
    if not description or description == "BLOCKED":
        return False
    if description.startswith("OPEN_URL:"):
        url = description[len("OPEN_URL:"):].strip()
        if url:
            import webbrowser
            webbrowser.open(url)
            return True
    return False
