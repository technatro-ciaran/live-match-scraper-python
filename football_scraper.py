#!/usr/bin/env python3
"""
Football Stream Scraper - Core Module (Fixed)
==============================================

This module handles scraping football streaming links from socceronline.me
and extracting embed links for live streams.

Author: Assistant
Version: 1.0.1 (Fixed Type Issues)
"""

import requests
from bs4 import BeautifulSoup, Tag
import re
import time
import logging
from typing import List, Dict, Optional, Any, Union
from dataclasses import dataclass
from datetime import datetime, timedelta
import json

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class StreamLink:
    """Represents a streaming link with its embed URL."""
    link: str
    embed_link: Optional[str] = None


@dataclass
class Match:
    """Represents a football match with streaming information."""
    title: str
    kick_off_time: str
    url: str
    stream_links: List[StreamLink]
    timestamp: float
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert match to dictionary for JSON serialization."""
        return {
            'title': self.title,
            'kick_off_time': self.kick_off_time,
            'url': self.url,
            'stream_links': [
                {
                    'link': sl.link,
                    'embed_link': sl.embed_link
                } for sl in self.stream_links
            ],
            'timestamp': self.timestamp
        }


class FootballStreamScraper:
    """
    Main scraper class for fetching football streaming links.
    
    This class handles:
    - Fetching match listings from the main page
    - Extracting embed links from individual match pages
    - Caching and managing match data
    - Error handling and retries
    """
    
    def __init__(self, base_url: str = "https://socceronline.me"):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL for the streaming site
        """
        self.base_url = base_url
        self.matches_cache: List[Match] = []
        self.session = requests.Session()
        
        # Set headers to mimic a real browser
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        })
        
        # Request timeout settings
        self.timeout = 30
        self.max_retries = 3
    
    def _make_request(self, url: str, retries: int = 0) -> Optional[requests.Response]:
        """
        Make HTTP request with error handling and retries.
        
        Args:
            url: URL to fetch
            retries: Current retry count
            
        Returns:
            Response object or None if failed
        """
        try:
            logger.info(f"Fetching URL: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            return response
            
        except requests.exceptions.Timeout:
            logger.error(f"Timeout occurred for URL: {url}")
            
        except requests.exceptions.ConnectionError:
            logger.error(f"Connection error for URL: {url}")
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error {e.response.status_code} for URL: {url}")
            
        except Exception as e:
            logger.error(f"Unexpected error fetching {url}: {str(e)}")
        
        # Retry logic
        if retries < self.max_retries:
            wait_time = 2 ** retries  # Exponential backoff
            logger.info(f"Retrying in {wait_time} seconds... (attempt {retries + 1}/{self.max_retries})")
            time.sleep(wait_time)
            return self._make_request(url, retries + 1)
        
        logger.error(f"Failed to fetch {url} after {self.max_retries} retries")
        return None
    
    def _fetch_embed_link(self, stream_url: str) -> Optional[str]:
        """
        Extract embed link from a stream page.
        
        Args:
            stream_url: URL of the stream page
            
        Returns:
            Embed link URL or None if not found
        """
        try:
            response = self._make_request(stream_url)
            if not response:
                return None
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Look for textarea with form-control class
            textarea = soup.find('textarea', class_='form-control')
            if textarea and textarea.text:
                textarea_content = textarea.text.strip()
                
                # Extract src URL from iframe code
                match = re.search(r"src='(https://[^']+)'", textarea_content)
                if match:
                    embed_url = match.group(1)
                    logger.info(f"Found embed link: {embed_url}")
                    return embed_url
            
            # Fallback: look for direct iframe elements
            iframes = soup.find_all('iframe')
            for iframe in iframes:
                if isinstance(iframe, Tag):  # Type safety check
                    src = iframe.get('src')
                    if src and isinstance(src, str) and src.startswith('http'):
                        logger.info(f"Found fallback embed link: {src}")
                        return src
            
            logger.warning(f"No embed link found for: {stream_url}")
            return None
            
        except Exception as e:
            logger.error(f"Error fetching embed link from {stream_url}: {str(e)}")
            return None
    
    def fetch_matches(self, force_refresh: bool = False) -> List[Match]:
        """
        Fetch all available matches with streaming links.
        
        Args:
            force_refresh: Whether to force refresh even if cache is valid
            
        Returns:
            List of Match objects
        """
        # Clear old matches (older than 15 minutes)
        if not force_refresh:
            self._clear_old_matches()
            if self.matches_cache:
                logger.info(f"Returning {len(self.matches_cache)} cached matches")
                return self.matches_cache
        
        try:
            matches_url = f"{self.base_url}/football-streams"
            response = self._make_request(matches_url)
            
            if not response:
                logger.error("Failed to fetch matches page")
                return self.matches_cache  # Return cached data if available
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Find match elements
            match_elements = soup.find_all('a', class_='mb-1 btn btn-secondary col-12 text-start')
            
            if not match_elements:
                logger.warning("No match elements found on the page")
                return []
            
            new_matches = []
            existing_urls = {match.url for match in self.matches_cache}
            
            logger.info(f"Found {len(match_elements)} potential matches")
            
            # First pass: Create matches without embed links for faster initial response
            for element in match_elements:
                try:
                    # Type safety check for BeautifulSoup element
                    if not isinstance(element, Tag):
                        continue
                    
                    # Extract match information with safe attribute access
                    title_attr = element.get('title')
                    title = title_attr.strip() if isinstance(title_attr, str) else ''
                    
                    # Extract kick-off time
                    span_element = element.find('span')
                    kick_off_time = ''
                    if span_element and hasattr(span_element, 'text'):
                        kick_off_time = span_element.text.strip()
                    
                    # Extract match URL with safe attribute access
                    href_attr = element.get('href')
                    if not href_attr or not isinstance(href_attr, str):
                        continue
                        
                    full_url = f"{self.base_url}{href_attr}"
                    
                    # Skip if already processed
                    if full_url in existing_urls:
                        continue
                    
                    # Create stream link without embed link initially
                    stream_link = StreamLink(link=str(href_attr), embed_link=None)
                    
                    # Create match object
                    match = Match(
                        title=title,
                        kick_off_time=kick_off_time,
                        url=full_url,
                        stream_links=[stream_link],
                        timestamp=time.time()
                    )
                    
                    new_matches.append(match)
                    logger.info(f"Added match: {title} (Embed: pending)")
                    
                except Exception as e:
                    logger.error(f"Error processing match element: {str(e)}")
                    continue
            
            # Update cache with basic match info
            self.matches_cache.extend(new_matches)
            
            logger.info(f"Successfully fetched {len(new_matches)} new matches")
            
            # Fetch embed links for first 25 matches immediately (for instant availability)
            logger.info("Fetching embed links for first 25 matches...")
            for i, match in enumerate(new_matches[:25]):
                if match.stream_links:
                    embed_link = self._fetch_embed_link(match.url)
                    if embed_link:
                        match.stream_links[0].embed_link = embed_link
                        logger.info(f"Got embed for {match.title}")

            # Fetch remaining embed links in background
            if len(new_matches) > 25:
                self._fetch_embed_links_async(new_matches[25:40])

            return self.matches_cache
            
        except Exception as e:
            logger.error(f"Error in fetch_matches: {str(e)}")
            return self.matches_cache  # Return cached data if available
    
    def _fetch_embed_links_async(self, matches: List[Match]) -> None:
        """
        Fetch embed links for matches asynchronously in the background.
        
        Args:
            matches: List of matches to fetch embed links for
        """
        import threading
        
        def fetch_embed_for_match(match: Match):
            try:
                logger.info(f"Fetching embed for: {match.title}")
                embed_link = self._fetch_embed_link(match.url)
                if embed_link and match.stream_links:
                    match.stream_links[0].embed_link = embed_link
                    logger.info(f"Updated embed for {match.title}")
                time.sleep(0.5)  # Reduced delay for better performance
            except Exception as e:
                logger.error(f"Error fetching embed for {match.title}: {str(e)}")
        
        # Process in background thread to not block the main response
        def background_process():
            for match in matches:
                fetch_embed_for_match(match)
        
        thread = threading.Thread(target=background_process, daemon=True)
        thread.start()
    
    def _clear_old_matches(self) -> None:
        """Remove matches older than 15 minutes from cache."""
        fifteen_minutes_ago = time.time() - (15 * 60)
        initial_count = len(self.matches_cache)
        
        self.matches_cache = [
            match for match in self.matches_cache
            if match.timestamp > fifteen_minutes_ago
        ]
        
        removed_count = initial_count - len(self.matches_cache)
        if removed_count > 0:
            logger.info(f"Removed {removed_count} old matches from cache")
    
    def get_match_by_url(self, url: str) -> Optional[Match]:
        """
        Get a specific match by its URL.
        
        Args:
            url: Match URL to search for
            
        Returns:
            Match object or None if not found
        """
        for match in self.matches_cache:
            if match.url == url:
                return match
        return None
    
    def get_matches_json(self) -> str:
        """
        Get all matches as JSON string.
        
        Returns:
            JSON string representation of matches
        """
        matches_data = [match.to_dict() for match in self.matches_cache]
        return json.dumps(matches_data, indent=2)
    
    def refresh_embed_link(self, match_url: str) -> Optional[str]:
        """
        Refresh the embed link for a specific match.
        
        Args:
            match_url: URL of the match to refresh
            
        Returns:
            New embed link or None if failed
        """
        match = self.get_match_by_url(match_url)
        if not match:
            logger.error(f"Match not found: {match_url}")
            return None
        
        logger.info(f"Refreshing embed link for: {match.title}")
        new_embed_link = self._fetch_embed_link(match_url)
        
        if new_embed_link and match.stream_links:
            match.stream_links[0].embed_link = new_embed_link
            logger.info(f"Updated embed link for {match.title}")
        
        return new_embed_link


def main():
    """Example usage of the FootballStreamScraper."""
    scraper = FootballStreamScraper()
    
    print("🏈 Football Stream Scraper")
    print("=" * 50)
    
    print("Fetching matches...")
    matches = scraper.fetch_matches()
    
    if not matches:
        print("❌ No matches found!")
        return
    
    print(f"✅ Found {len(matches)} matches:")
    print()
    
    for i, match in enumerate(matches, 1):
        embed_status = "✅" if match.stream_links and match.stream_links[0].embed_link else "❌"
        print(f"{i}. {match.title}")
        print(f"   ⏰ Kick-off: {match.kick_off_time}")
        print(f"   🔗 Stream: {embed_status}")
        print(f"   📍 URL: {match.url}")
        print()
    
    # Export to JSON
    json_output = scraper.get_matches_json()
    with open('matches.json', 'w', encoding='utf-8') as f:
        f.write(json_output)
    print("📄 Matches exported to 'matches.json'")


if __name__ == "__main__":
    main()