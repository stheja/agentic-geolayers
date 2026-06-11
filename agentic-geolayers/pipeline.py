import os
import urllib.parse
import requests
import pandas as pd
from bs4 import BeautifulSoup
import json
from datetime import datetime
from pydantic import BaseModel, Field
from typing import List, Optional
from google import genai
from google.genai import types
import config

# === GOOGLE GENAI SDK CLIENT ===
def get_gemini_client():
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY == "your-gemini-api-key-here":
        raise ValueError(
            "GEMINI_API_KEY is not set or is still the default placeholder in .env. "
            "Please configure a valid Gemini API Key."
        )
    return genai.Client(api_key=config.GEMINI_API_KEY)

# ================================

# Pydantic Schemas for Structured JSON Output
class EventModel(BaseModel):
    Title: str = Field(description="The primary name or title of the spatiotemporal event.")
    Timestamp: str = Field(description="ISO-8601 formatted timestamp of when the event occurred (e.g. YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ). Estimate as closely as possible.")
    Latitude: float = Field(description="Latitude coordinate of the event (between -90.0 and 90.0). Use 0.0 only if unknown.")
    Longitude: float = Field(description="Longitude coordinate of the event (between -180.0 and 180.0). Use 0.0 only if unknown.")
    Summary: str = Field(description="A concise 1-2 sentence narrative summarizing what occurred.")
    Source_URLs: List[str] = Field(description="List of original URLs from which this event information was gathered.")
    Confidence: float = Field(description="Confidence rating of the spatiotemporal parameters, from 0.0 (low/guess) to 1.0 (high/verified).")

class EventListModel(BaseModel):
    events: List[EventModel]

# Web Scraping Utilities
def search_google_grounding(client, query: str, log_updater=None) -> tuple[str, List[str]]:
    """Queries Gemini 2.5 Flash using the Google Search tool for grounding information.
    
    Returns:
        tuple: (grounded_response_text, list_of_citation_urls)
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"Search Google and write a highly detailed summary including specific spatiotemporal records (years, dates, precise locations) for: '{query}'",
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.2
            )
        )
        urls = []
        metadata = response.candidates[0].grounding_metadata
        if metadata and metadata.grounding_chunks:
            urls = [c.web.uri for c in metadata.grounding_chunks if c.web]
        return response.text, urls
    except Exception as e:
        err_msg = f"Pipeline: Google search grounding error: {e}"
        print(err_msg)
        if log_updater:
            log_updater(err_msg, 0.0)
        return "", []

def search_duckduckgo(query: str, num_results: int = 3) -> List[str]:
    """Searches DuckDuckGo HTML and retrieves top result URLs."""
    url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    urls = []
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            # Look for standard DuckDuckGo HTML link tags
            for link in soup.find_all("a", class_="result__url"):
                href = link.get("href")
                if href:
                    parsed_href = urllib.parse.urlparse(href)
                    if "duckduckgo.com" in parsed_href.netloc:
                        continue
                    # Clean redirect URLs if present
                    if parsed_href.path == "/l/" and parsed_href.query:
                        qs = urllib.parse.parse_qs(parsed_href.query)
                        if "uddg" in qs:
                            href = qs["uddg"][0]
                    urls.append(href)
                    if len(urls) >= num_results:
                        break
            
            # Fallback parsing strategy
            if not urls:
                for a_tag in soup.find_all("a", class_="result__link"):
                    href = a_tag.get("href")
                    if href:
                        if "duckduckgo.com" in href or href.startswith("/"):
                            continue
                        urls.append(href)
                        if len(urls) >= num_results:
                            break
    except Exception as e:
        print(f"Scraper: DuckDuckGo search error: {e}")
    return urls

def scrape_url_text(url: str) -> str:
    """Fetches text content from the given URL and parses clean paragraphs."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, "html.parser")
            
            # Strip scripting and layout headers/footers
            for element in soup(["script", "style", "nav", "footer", "header"]):
                element.decompose()
                
            text_blocks = []
            for tag in soup.find_all(["p", "h1", "h2", "h3", "h4", "li"]):
                txt = tag.get_text().strip()
                if len(txt) > 25:
                    text_blocks.append(txt)
                    
            combined_text = "\n".join(text_blocks)
            # Clip length to stay within reasonable token budgets (approx 1500 words)
            return combined_text[:6000]
    except Exception as e:
        print(f"Scraper: Error scraping '{url}': {e}")
    return ""

def generate_sub_queries(client, keyword: str, start_date=None, end_date=None) -> List[str]:
    """Generates 3 distinct search sub-queries to expand search parameters within a date range."""
    date_constraint = ""
    if start_date or end_date:
        date_constraint = " restricted to the date range: "
        if start_date and end_date:
            date_constraint += f"between {start_date} and {end_date}"
        elif start_date:
            date_constraint += f"after {start_date}"
        elif end_date:
            date_constraint += f"before {end_date}"
            
    prompt = (
        f"Generate exactly 3 diverse spatiotemporal search queries in English to find specific historical, environmental, "
        f"or geopolitical events related to the keyword: '{keyword}'{date_constraint}.\n"
        f"Make the queries specific, focusing on dates, timelines, and geo-locations.\n"
        f"Format the output strictly as a JSON list of strings."
    )
    
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2
        )
    )
    
    try:
        queries = json.loads(response.text)
        if isinstance(queries, list):
            # Ensure we take up to 3
            return [str(q) for q in queries[:3]]
    except Exception as e:
        print(f"Pipeline: Failed to parse sub-queries JSON: {e}. Using fallback queries.")
    
    # Fallback queries
    suffix = f" {start_date} {end_date}".strip()
    return [
        f"{keyword} events dates locations{suffix}",
        f"list of major {keyword} incidents history{suffix}",
        f"{keyword} timeline spatiotemporal records{suffix}"
    ]

def extract_events_from_text(client, text: str, source_urls: List[str], log_updater=None, start_date=None, end_date=None) -> List[EventModel]:
    """Uses Gemini 2.5 Flash to parse spatiotemporal events from text into a structured schema within a date range."""
    if not text.strip():
        return []
        
    date_filter = ""
    if start_date or end_date:
        date_filter = " IMPORTANT: Only extract events that occurred within the date range: "
        if start_date and end_date:
            date_filter += f"between {start_date} and {end_date} (inclusive)."
        elif start_date:
            date_filter += f"on or after {start_date}."
        elif end_date:
            date_filter += f"on or before {end_date}."
        date_filter += " Do not extract any events outside this period."
        
    prompt = (
        f"Extract spatiotemporal events from the provided text content.{date_filter}\n"
        f"For each event, construct a detailed record containing Title, Timestamp, Latitude, Longitude, Summary, and Source URLs.\n"
        f"Only extract real, specific events mentioned in the text.\n\n"
        f"Scraped Web Text:\n{text}\n\n"
        f"Associate these source URLs with the events: {source_urls}"
    )
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EventListModel,
                temperature=0.1
            )
        )
        
        parsed = json.loads(response.text)
        events = []
        if "events" in parsed:
            for ev in parsed["events"]:
                # Attach the scraped source URLs if the model didn't fill it correctly
                if not ev.get("Source_URLs"):
                    ev["Source_URLs"] = source_urls
                events.append(EventModel(**ev))
        return events
    except Exception as e:
        err_msg = f"Pipeline: Error parsing events with Gemini: {e}"
        print(err_msg)
        if log_updater:
            log_updater(err_msg, 0.0)
        return []

def cross_reference_event(client, event: EventModel) -> EventModel:
    """Performs cross-referencing verification if spatiotemporal parameters have low confidence."""
    print(f"Pipeline: Cross-referencing low confidence event: '{event.Title}'")
    
    # Run a targeted search query for the specific event coordinate confirmation
    search_query = f"exact coordinates latitude longitude and date for event: {event.Title}"
    grounded_text, search_urls = search_google_grounding(client, search_query)
    
    verification_text = f"Search Grounding Context:\n{grounded_text}\n\n"
    for url in search_urls[:2]:
        # Skip Google Cloud Search grounding redirect URLs to avoid hangs or login blocks
        if "grounding-api-redirect" in url or "vertexaisearch" in url:
            continue
        page_text = scrape_url_text(url)
        if page_text:
            verification_text += f"Web Source ({url}):\n{page_text}\n\n"
        
    if not verification_text.strip():
        # Fallback to direct knowledge check if web data is missing
        verification_text = f"No search results retrieved. Rely on internal historical knowledge."
        
    prompt = (
        f"Verify and refine the coordinates and date for the event described below.\n\n"
        f"Current Event Data:\n"
        f"- Title: {event.Title}\n"
        f"- Current Timestamp: {event.Timestamp}\n"
        f"- Current Latitude: {event.Latitude}\n"
        f"- Current Longitude: {event.Longitude}\n"
        f"- Current Summary: {event.Summary}\n\n"
        f"Verification Reference Text:\n{verification_text}\n\n"
        f"Correct the coordinates (latitude/longitude) and date format (ISO-8601) if necessary. "
        f"Provide the final corrected Event data with high confidence, updating the Confidence metric to reflect this double check."
    )
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=EventModel,
                temperature=0.1
            )
        )
        
        verified_event = EventModel(**json.loads(response.text))
        # Keep original source URLs and append verification URLs if any
        verified_event.Source_URLs = list(set(event.Source_URLs + search_urls))
        return verified_event
    except Exception as e:
        print(f"Pipeline: Cross-reference failed for '{event.Title}': {e}")
        return event

def run_spatiotemporal_pipeline(keyword: str, num_links: int = 3, progress_updater=None, query_depth: int = 1, start_date=None, end_date=None) -> pd.DataFrame:
    """Executes the complete spatiotemporal search pipeline and returns a Pandas DataFrame."""
    client = get_gemini_client()
    
    date_suffix = ""
    if start_date or end_date:
        if start_date and end_date:
            date_suffix = f" between {start_date} and {end_date}"
        elif start_date:
            date_suffix = f" after {start_date}"
        elif end_date:
            date_suffix = f" before {end_date}"
            
    if query_depth > 1:
        if progress_updater:
            progress_updater("1. Expanding search keyword into sub-queries...", 0.1)
        sub_queries = generate_sub_queries(client, keyword, start_date, end_date)[:query_depth]
    else:
        sub_queries = [f"{keyword}{date_suffix}".strip()]
    
    if progress_updater:
        progress_updater(f"Using search queries: {sub_queries}", 0.2)
        
    all_events = []
    
    for idx, query in enumerate(sub_queries):
        if progress_updater:
            progress_updater(f"2. Searching Google & scraping web results for: '{query}'...", 0.3 + (idx * 0.15))
            
        grounded_text, urls = search_google_grounding(client, query, log_updater=progress_updater)
        urls = urls[:num_links]
        
        scraped_content = f"Search Grounding Context:\n{grounded_text}\n\n"
        
        if urls:
            if progress_updater:
                progress_updater(f"Scraping text from top search citations...", 0.35 + (idx * 0.15))
            for url in urls:
                # Skip Google Cloud Search grounding redirect URLs to avoid hangs or login blocks
                if "grounding-api-redirect" in url or "vertexaisearch" in url:
                    continue
                page_text = scrape_url_text(url)
                if page_text:
                    scraped_content += f"Web Source ({url}):\n{page_text}\n\n"
            
        if progress_updater:
            progress_updater(f"Extracting structured spatiotemporal records...", 0.45 + (idx * 0.15))
            
        events = extract_events_from_text(client, scraped_content, urls, log_updater=progress_updater, start_date=start_date, end_date=end_date)
        all_events.extend(events)
        
    # Deduplicate events based on Title and Timestamp
    unique_events = {}
    for ev in all_events:
        # Ignore coordinate-less records
        if ev.Latitude == 0.0 and ev.Longitude == 0.0:
            continue
        key = (ev.Title.strip().lower(), ev.Timestamp.strip())
        if key not in unique_events or ev.Confidence > unique_events[key].Confidence:
            unique_events[key] = ev
            
    filtered_events = list(unique_events.values())
    
    # Skip cross-referencing by default to preserve API quota
    final_events = filtered_events
            
    # Convert list of Pydantic models to Pandas DataFrame
    records = []
    for ev in final_events:
        records.append({
            "Title": ev.Title,
            "Timestamp": ev.Timestamp,
            "Latitude": ev.Latitude,
            "Longitude": ev.Longitude,
            "Summary": ev.Summary,
            "Source_URLs": ", ".join(ev.Source_URLs),
            "Ingested_At": datetime.utcnow().isoformat() + "Z"
        })
        
    df = pd.DataFrame(records)
    if progress_updater:
        progress_updater(f"Pipeline execution completed. {len(df)} records compiled.", 1.0)
    return df

# KML Generation Utility
def compile_kml_string(df: pd.DataFrame) -> str:
    """Formats DataFrame records into a standard KML map file string."""
    kml_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        '  <Document>',
        '    <name>Agentic Spatiotemporal Records</name>',
        '    <description>Dynamically generated spatiotemporal markers.</description>',
        '    <Style id="eventPin">',
        '      <IconStyle>',
        '        <Icon>',
        '          <href>https://maps.google.com/mapfiles/kml/paddle/red-circle.png</href>',
        '        </Icon>',
        '        <scale>1.1</scale>',
        '      </IconStyle>',
        '    </Style>'
    ]
    
    for _, row in df.iterrows():
        title = row.get("Title", "Event")
        summary = row.get("Summary", "")
        timestamp = row.get("Timestamp", "")
        lat = row.get("Latitude", 0.0)
        lon = row.get("Longitude", 0.0)
        sources = row.get("Source_URLs", "")
        
        # Build description text with safe entities
        desc_html = f"Date: {timestamp}<br/><br/>{summary}<br/><br/>Sources: {sources}"
        
        placemark = (
            f"    <Placemark>\n"
            f"      <name>{title}</name>\n"
            f"      <description><![CDATA[{desc_html}]]></description>\n"
            f"      <styleUrl>#eventPin</styleUrl>\n"
            f"      <Point>\n"
            f"        <coordinates>{lon},{lat},0</coordinates>\n"
            f"      </Point>\n"
            f"    </Placemark>"
        )
        kml_parts.append(placemark)
        
    kml_parts.append('  </Document>')
    kml_parts.append('</kml>')
    
    return "\n".join(kml_parts)
