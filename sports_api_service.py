#!/usr/bin/env python3
"""
Sports API Service - Unified Data Integration
============================================

Unified service for fetching sports data from multiple APIs:
- TheSportsDB (unlimited, free) - Team info, badges, venue details
- API-Football (100 req/day) - Live fixtures, scores, lineups

Author: Assistant
Version: 1.0.0
"""

import requests
import logging
import time
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Any, Tuple
import json
import os
from functools import wraps
from dotenv import load_dotenv
load_dotenv()

# Import our data models
from sports_data_models import (
    Match, Team, League, Venue, Player, Lineup, 
    MatchScore, Score, StreamLink, MatchStatus, PlayerPosition
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class APIRateLimiter:
    """Simple rate limiter for API requests."""
    
    def __init__(self, max_requests: int, time_window: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum requests allowed
            time_window: Time window in seconds
        """
        self.max_requests = max_requests
        self.time_window = time_window
        self.requests = []
    
    def can_make_request(self) -> bool:
        """Check if we can make a request without exceeding limits."""
        now = time.time()
        # Remove old requests outside the time window
        self.requests = [req_time for req_time in self.requests if now - req_time < self.time_window]
        
        return len(self.requests) < self.max_requests
    
    def record_request(self):
        """Record that a request was made."""
        self.requests.append(time.time())
    
    def wait_time(self) -> float:
        """Get wait time before next request can be made."""
        if self.can_make_request():
            return 0.0
        
        oldest_request = min(self.requests)
        return self.time_window - (time.time() - oldest_request)

def rate_limited(limiter_func):
    """Decorator to apply rate limiting to API calls."""
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get the actual limiter from the instance
            limiter = limiter_func(self)
            
            if not limiter.can_make_request():
                wait_time = limiter.wait_time()
                logger.warning(f"Rate limit reached, waiting {wait_time:.1f} seconds...")
                time.sleep(wait_time)
            
            limiter.record_request()
            return func(self, *args, **kwargs)
        return wrapper
    return decorator

class SportsAPIService:
    """Unified sports data service combining multiple APIs."""
    
    def __init__(self, api_football_key: Optional[str] = None):
        """
        Initialize the sports API service.
        
        Args:
            api_football_key: API-Football API key (optional)
        """
        # API endpoints
        self.thesportsdb_base = "https://www.thesportsdb.com/api/v1/json"
        self.apifootball_base = "https://v3.football.api-sports.io"
        
        # API-Football configuration
        self.api_football_key = api_football_key or os.getenv('API_FOOTBALL_KEY')
        self.apifootball_headers = {
            "X-RapidAPI-Key": self.api_football_key or "YOUR_API_KEY_HERE",
            "X-RapidAPI-Host": "v3.football.api-sports.io"
        } if self.api_football_key else None
        
        # Rate limiters
        self.apifootball_limiter = APIRateLimiter(max_requests=90, time_window=86400)  # 90/day (save 10 for safety)
        self.thesportsdb_limiter = APIRateLimiter(max_requests=100, time_window=60)  # Be respectful
        
        # Cache for team data (TheSportsDB is unlimited, so we can cache longer)
        self.team_cache = {}
        self.league_cache = {}
        
        # Session for connection pooling
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'FootballStreamApp/1.0.0',
            'Accept': 'application/json'
        })
        
        logger.info("SportsAPIService initialized")
        if not self.api_football_key:
            logger.warning("API-Football key not provided - limited functionality")
    
    def _make_request(self, url: str, headers: Optional[Dict] = None, params: Optional[Dict] = None, timeout: int = 10) -> Optional[requests.Response]:
        """
        Make HTTP request with error handling.
        
        Args:
            url: Request URL
            headers: Optional headers
            params: Optional query parameters
            timeout: Request timeout
            
        Returns:
            Response object or None if failed
        """
        try:
            response = self.session.get(url, headers=headers, params=params, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {url}: {str(e)}")
            return None
    
    # TheSportsDB Methods (Unlimited, Free)
    
    @rate_limited(lambda self: self.thesportsdb_limiter)
    def _fetch_thesportsdb_teams(self, league_name: str) -> List[Team]:
        """
        Fetch teams from TheSportsDB for a specific league.
        
        Args:
            league_name: Name of the league (e.g., "English Premier League")
            
        Returns:
            List of Team objects
        """
        cache_key = f"thesportsdb_teams_{league_name}"
        if cache_key in self.team_cache:
            return self.team_cache[cache_key]
        
        url = f"{self.thesportsdb_base}/3/search_all_teams.php"
        params = {'l': league_name}
        
        response = self._make_request(url, params=params)
        if not response:
            return []
        
        try:
            data = response.json()
            teams_data = data.get('teams', [])
            
            teams = []
            for team_data in teams_data:
                venue = None
                if team_data.get('strStadium'):
                    venue = Venue(
                        name=team_data.get('strStadium'),
                        city=team_data.get('strStadiumLocation'),
                        capacity=self._safe_int(team_data.get('intStadiumCapacity'))
                    )
                
                team = Team(
                    id=team_data.get('idTeam'),
                    name=team_data.get('strTeam'),
                    short_name=team_data.get('strTeamShort'),
                    logo=team_data.get('strTeamLogo'),
                    badge=team_data.get('strTeamBadge'),
                    founded=self._safe_int(team_data.get('intFormedYear')),
                    venue=venue,
                    country=team_data.get('strCountry'),
                    description=team_data.get('strDescriptionEN'),
                    website=team_data.get('strWebsite'),
                    facebook=team_data.get('strFacebook'),
                    twitter=team_data.get('strTwitter'),
                    instagram=team_data.get('strInstagram'),
                    youtube=team_data.get('strYoutube'),
                    source_apis=['thesportsdb']
                )
                
                teams.append(team)
            
            # Cache the results
            self.team_cache[cache_key] = teams
            logger.info(f"Fetched {len(teams)} teams from TheSportsDB for {league_name}")
            
            return teams
            
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error parsing TheSportsDB teams response: {str(e)}")
            return []
    
    def get_team_by_name(self, team_name: str, league_name: str = "English Premier League") -> Optional[Team]:
        """
        Get team information by name from TheSportsDB.
        
        Args:
            team_name: Name of the team
            league_name: League to search in
            
        Returns:
            Team object or None
        """
        teams = self._fetch_thesportsdb_teams(league_name)
        
        # Try exact match first
        for team in teams:
            if team.name and team.name.lower() == team_name.lower():
                return team
        
        # Try partial match
        for team in teams:
            if team.name and team_name.lower() in team.name.lower():
                return team
            if team.short_name and team_name.lower() in team.short_name.lower():
                return team
        
        return None
    
    # API-Football Methods (100 requests/day)
    
    @rate_limited(lambda self: self.apifootball_limiter)
    def _fetch_apifootball_fixtures(self, date: Optional[str] = None, league_id: Optional[str] = None, live: bool = False) -> List[Match]:
        """
        Fetch fixtures from API-Football.
        
        Args:
            date: Date in YYYY-MM-DD format (default: today)
            league_id: Specific league ID to filter
            live: Whether to get only live matches
            
        Returns:
            List of Match objects
        """
        if not self.apifootball_headers:
            logger.warning("API-Football key not available")
            return []
        
        url = f"{self.apifootball_base}/fixtures"
        params = {}
        
        if live:
            params['live'] = 'all'
        elif date:
            params['date'] = date
        else:
            params['date'] = datetime.now().strftime('%Y-%m-%d')
        
        if league_id:
            params['league'] = league_id
        
        response = self._make_request(url, headers=self.apifootball_headers, params=params)
        if not response:
            return []
        
        try:
            data = response.json()
            fixtures = data.get('response', [])
            
            matches = []
            for fixture_data in fixtures:
                match = self._parse_apifootball_fixture(fixture_data)
                if match:
                    matches.append(match)
            
            logger.info(f"Fetched {len(matches)} fixtures from API-Football")
            return matches
            
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error parsing API-Football fixtures response: {str(e)}")
            return []
    
    def _parse_apifootball_fixture(self, fixture_data: Dict[str, Any]) -> Optional[Match]:
        """Parse API-Football fixture data into Match object."""
        try:
            fixture = fixture_data.get('fixture', {})
            league_data = fixture_data.get('league', {})
            teams_data = fixture_data.get('teams', {})
            goals_data = fixture_data.get('goals', {})
            score_data = fixture_data.get('score', {})
            
            # Parse teams
            home_team = self._parse_apifootball_team(teams_data.get('home', {}))
            away_team = self._parse_apifootball_team(teams_data.get('away', {}))
            
            # Parse venue
            venue_data = fixture.get('venue', {})
            venue = Venue(
                id=str(venue_data.get('id', '')),
                name=venue_data.get('name'),
                city=venue_data.get('city')
            ) if venue_data.get('name') else None
            
            # Parse league
            league = League(
                id=str(league_data.get('id', '')),
                name=league_data.get('name'),
                country=league_data.get('country'),
                logo=league_data.get('logo'),
                country_flag=league_data.get('flag'),
                season=league_data.get('season')
            )
            
            # Parse status
            status_data = fixture.get('status', {})
            status = self._parse_match_status(status_data.get('short', 'NS'))
            
            # Parse datetime
            date_str = fixture.get('date')
            date = datetime.fromisoformat(date_str.replace('Z', '+00:00')) if date_str else None
            
            # Parse scores
            goals = Score(home=goals_data.get('home'), away=goals_data.get('away'))
            
            match_score = MatchScore()
            if score_data.get('halftime'):
                match_score.halftime = Score(
                    home=score_data['halftime'].get('home'),
                    away=score_data['halftime'].get('away')
                )
            if score_data.get('fulltime'):
                match_score.fulltime = Score(
                    home=score_data['fulltime'].get('home'),
                    away=score_data['fulltime'].get('away')
                )
            if score_data.get('extratime'):
                match_score.extratime = Score(
                    home=score_data['extratime'].get('home'),
                    away=score_data['extratime'].get('away')
                )
            if score_data.get('penalty'):
                match_score.penalty = Score(
                    home=score_data['penalty'].get('home'),
                    away=score_data['penalty'].get('away')
                )
            
            # Create match object
            match = Match(
                id=str(fixture.get('id', '')),
                date=date,
                timestamp=fixture.get('timestamp'),
                timezone=fixture.get('timezone', 'UTC'),
                home_team=home_team,
                away_team=away_team,
                venue=venue,
                league=league,
                season=league_data.get('season'),
                round=league_data.get('round'),
                status=status,
                status_long=status_data.get('long'),
                elapsed=status_data.get('elapsed'),
                referee=fixture.get('referee'),
                score=match_score,
                goals=goals,
                api_sources={'apifootball': str(fixture.get('id', ''))}
            )
            
            return match
            
        except Exception as e:
            logger.error(f"Error parsing API-Football fixture: {str(e)}")
            return None
    
    def _parse_apifootball_team(self, team_data: Dict[str, Any]) -> Team:
        """Parse API-Football team data into Team object."""
        return Team(
            id=str(team_data.get('id', '')),
            name=team_data.get('name'),
            logo=team_data.get('logo'),
            source_apis=['apifootball']
        )
    
    def _parse_match_status(self, status_short: str) -> MatchStatus:
        """Parse match status from API-Football short status."""
        status_map = {
            'NS': MatchStatus.SCHEDULED,
            'LIVE': MatchStatus.LIVE,
            '1H': MatchStatus.LIVE,
            '2H': MatchStatus.LIVE,
            'HT': MatchStatus.HALFTIME,
            'FT': MatchStatus.FINISHED,
            'AET': MatchStatus.FINISHED,
            'PEN': MatchStatus.FINISHED,
            'PST': MatchStatus.POSTPONED,
            'CANC': MatchStatus.CANCELLED,
            'SUSP': MatchStatus.SUSPENDED
        }
        return status_map.get(status_short, MatchStatus.SCHEDULED)
    
    @rate_limited(lambda self: self.apifootball_limiter)
    def get_match_lineups(self, fixture_id: str) -> List[Lineup]:
        """
        Get lineups for a specific match from API-Football.
        
        Args:
            fixture_id: API-Football fixture ID
            
        Returns:
            List of Lineup objects
        """
        if not self.apifootball_headers:
            logger.warning("API-Football key not available for lineups")
            return []
        
        url = f"{self.apifootball_base}/fixtures/lineups"
        params = {'fixture': fixture_id}
        
        response = self._make_request(url, headers=self.apifootball_headers, params=params)
        if not response:
            return []
        
        try:
            data = response.json()
            lineups_data = data.get('response', [])
            
            lineups = []
            for lineup_data in lineups_data:
                lineup = self._parse_apifootball_lineup(lineup_data)
                if lineup:
                    lineups.append(lineup)
            
            logger.info(f"Fetched lineups for fixture {fixture_id}")
            return lineups
            
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error parsing lineups response: {str(e)}")
            return []
    
    def _parse_apifootball_lineup(self, lineup_data: Dict[str, Any]) -> Optional[Lineup]:
        """Parse API-Football lineup data."""
        try:
            team_data = lineup_data.get('team', {})
            team = Team(
                id=str(team_data.get('id', '')),
                name=team_data.get('name'),
                logo=team_data.get('logo'),
                colors=team_data.get('colors', {}),
                source_apis=['apifootball']
            )
            
            formation = lineup_data.get('formation')
            coach_data = lineup_data.get('coach', {})
            coach = coach_data.get('name') if coach_data else None
            
            # Parse starting XI
            starting_xi = []
            for player_data in lineup_data.get('startXI', []):
                player = self._parse_apifootball_player(player_data.get('player', {}))
                if player:
                    starting_xi.append(player)
            
            # Parse substitutes
            substitutes = []
            for player_data in lineup_data.get('substitutes', []):
                player = self._parse_apifootball_player(player_data.get('player', {}))
                if player:
                    player.substitute = True
                    substitutes.append(player)
            
            return Lineup(
                team=team,
                formation=formation,
                coach=coach,
                starting_xi=starting_xi,
                substitutes=substitutes
            )
            
        except Exception as e:
            logger.error(f"Error parsing lineup: {str(e)}")
            return None
    
    def _parse_apifootball_player(self, player_data: Dict[str, Any]) -> Optional[Player]:
        """Parse API-Football player data."""
        try:
            position_map = {'G': PlayerPosition.GOALKEEPER, 'D': PlayerPosition.DEFENDER, 
                          'M': PlayerPosition.MIDFIELDER, 'F': PlayerPosition.FORWARD}
            
            pos = player_data.get('pos')
            position = position_map.get(pos) if pos else None
            
            return Player(
                id=str(player_data.get('id', '')),
                name=player_data.get('name'),
                number=player_data.get('number'),
                position=position,
                grid=player_data.get('grid')
            )
        except Exception as e:
            logger.error(f"Error parsing player: {str(e)}")
            return None
    
    # Unified Methods
    
    def get_live_matches(self) -> List[Match]:
        """
        Get all live matches with enhanced team information.
        
        Returns:
            List of Match objects with comprehensive data
        """
        matches = []
        
        # Get live matches from API-Football
        if self.apifootball_headers:
            api_matches = self._fetch_apifootball_fixtures(live=True)
            matches.extend(api_matches)
        
        # Enhance with TheSportsDB team data
        for match in matches:
            if match.home_team:
                enhanced_home = self.get_team_by_name(match.home_team.name)
                if enhanced_home:
                    # Merge data, keeping API-Football as primary
                    match.home_team.badge = enhanced_home.badge or match.home_team.logo
                    match.home_team.venue = enhanced_home.venue
                    match.home_team.founded = enhanced_home.founded
                    match.home_team.description = enhanced_home.description
            
            if match.away_team:
                enhanced_away = self.get_team_by_name(match.away_team.name)
                if enhanced_away:
                    match.away_team.badge = enhanced_away.badge or match.away_team.logo
                    match.away_team.venue = enhanced_away.venue
                    match.away_team.founded = enhanced_away.founded
                    match.away_team.description = enhanced_away.description
        
        logger.info(f"Retrieved {len(matches)} live matches with enhanced data")
        return matches
    
    def get_todays_matches(self) -> List[Match]:
        """
        Get all matches for today with enhanced team information.
        
        Returns:
            List of Match objects
        """
        today = datetime.now().strftime('%Y-%m-%d')
        matches = self._fetch_apifootball_fixtures(date=today)
        
        # Enhance with team data (similar to live matches)
        # ... (same enhancement logic as get_live_matches)
        
        return matches
    
    def get_enhanced_match(self, match_id: str) -> Optional[Match]:
        """
        Get a specific match with all available data including lineups.
        
        Args:
            match_id: API-Football fixture ID
            
        Returns:
            Enhanced Match object or None
        """
        # This would fetch the specific match and add lineups
        # Implementation would be similar to above methods
        pass
    
    # Utility methods
    
    def _safe_int(self, value: Any) -> Optional[int]:
        """Safely convert value to int."""
        try:
            return int(value) if value else None
        except (ValueError, TypeError):
            return None
    
    def get_api_usage_stats(self) -> Dict[str, Any]:
        """Get API usage statistics."""
        return {
            'api_football': {
                'requests_made': len(self.apifootball_limiter.requests),
                'requests_remaining': self.apifootball_limiter.max_requests - len(self.apifootball_limiter.requests),
                'rate_limit': f"{self.apifootball_limiter.max_requests}/day"
            },
            'thesportsdb': {
                'requests_made': len(self.thesportsdb_limiter.requests),
                'rate_limit': f"{self.thesportsdb_limiter.max_requests}/min"
            },
            'team_cache_size': len(self.team_cache)
        }

def main():
    """Test the sports API service."""
    print("🧪 Testing Sports API Service...")
    
    # Initialize service
    service = SportsAPIService()
    
    # Test TheSportsDB teams
    print("\n📋 Testing TheSportsDB teams...")
    teams = service._fetch_thesportsdb_teams("English Premier League")
    if teams:
        print(f"✅ Found {len(teams)} Premier League teams")
        sample_team = teams[0]
        print(f"   Sample: {sample_team.name} - {sample_team.badge}")
    
    # Test team lookup
    man_utd = service.get_team_by_name("Manchester United")
    if man_utd:
        print(f"✅ Found team: {man_utd.name}")
        print(f"   Badge: {man_utd.badge}")
        print(f"   Stadium: {man_utd.venue.name if man_utd.venue else 'N/A'}")
    
    # Show API usage
    stats = service.get_api_usage_stats()
    print(f"\n📊 API Usage: {stats}")
    
    print("\n✅ Sports API Service test complete!")

if __name__ == "__main__":
    main()