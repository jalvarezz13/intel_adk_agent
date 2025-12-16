import time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta

import requests
import feedparser
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm


def get_latest_cyber_news(feed_url="https://feeds.feedburner.com/TheHackersNews", hours=24):
    articles = []
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)

    feed = feedparser.parse(feed_url)
    session = requests.Session()

    for entry in feed.entries:
        title = entry.get("title")
        link = entry.get("link")
        summary = entry.get("summary") or entry.get("description")

        # Try feedparser's published_parsed first, fallback to parsed string
        published_dt = None
        if entry.get("published_parsed"):
            try:
                published_dt = datetime.fromtimestamp(time.mktime(entry.published_parsed), tz=timezone.utc)
            except Exception:
                published_dt = None

        if not published_dt and entry.get("published"):
            try:
                published_dt = parsedate_to_datetime(entry["published"])
                if published_dt.tzinfo is None:
                    published_dt = published_dt.replace(tzinfo=timezone.utc)
                else:
                    published_dt = published_dt.astimezone(timezone.utc)
            except Exception:
                published_dt = None

        # Skip if missing essential fields or outside the time window
        if not (title and link and summary and published_dt and published_dt >= cutoff):
            continue

        # Fetch article content (lightweight: timeout + error handling)
        try:
            resp = session.get(link, timeout=5)
            if resp.status_code != 200 or not resp.text:
                continue
        except requests.RequestException:
            continue

        print(f"Found article: {title}")
        articles.append(
            {
                "title": title,
                "link": link,
                "summary": summary,
                # "content": resp.text,
                "published": published_dt.isoformat(),
            }
        )

    if not articles:
        return {"status": "error", "report": "No new articles found."}

    return {"status": "success", "articles": articles}


system_instruction = """
You are a Senior Cyber Threat Intelligence Analyst.
Your objective is to process raw news items provided via the `get_latest_cyber_news` tool and generate a daily executive briefing.

Follow exactly this structure in your reply:

1. **EXECUTIVE SUMMARY**
   A dense, high-level paragraph summarizing the key threat patterns observed today.

2. **THREAT ANALYSIS**
   - Identify whether there are any of the following present: active APT operations, new ransomware campaigns, published exploit PoCs, or critical vulnerabilities (CVEs).
   - For any items you judge to be **CRITICAL**, flag them with the 🚨 emoji and briefly explain their potential impact.

3. **NEWS ITEMS**
   - Provide a list of every relevant news item found today.
   - Use this format for each entry:
     * **Title** (Source – Date)
     * *Short description*
     * [Original link]

Ensure your briefing is concise, professional, and suitable for executive-level consumption.
Take care to not duplicate information due to the use of multiple RSS feeds covering similar topics.
"""

root_agent = Agent(
    name="cyber_threat_intel_agent",
    model=LiteLlm(model="openai/gpt-5-mini"),
    description="An agent that generates daily cyber threat intelligence briefings from RSS feed news items.",
    instruction=system_instruction,
    tools=[get_latest_cyber_news],
)
