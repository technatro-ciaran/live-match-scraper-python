#!/usr/bin/env python3
"""
Sports Data Models - Comprehensive Data Structures
=================================================

Data models for football/soccer information from multiple API sources.
Supports TheSportsDB, API-Football, and web scraping integration.

Author: Assistant
Version: 1.0.0
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Union
from datetime import datetime, timezone
from enum import Enum
import json

class MatchStatus(Enum):
    """Match status enumeration."""
    SCHEDULED = "scheduled"
    LIVE = "live"
    HALFTIME = "halftime"
    FINISHED = "finished"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"
    SUSPENDED = "suspended"

class PlayerPosition(Enum):
    """Player position enumeration."""
    GOALKEEPER = "G"
    DEFENDER = "D"
    MIDFIELDER = "M"
    FORWARD = "F"
    SUBSTITUTE = "S"

@dataclass
class Venue:
    """Stadium/venue information."""
    id: Optional[str] = None
    name: Optional[str] = None
    city: Optional[str] = None
    country: Optional[str] = None
    capacity: Optional[int] = None
    surface: Optional[str] = None
    image: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'city': self.city,
            'country': self.country,
            'capacity': self.capacity,
            'surface': self.surface,
            'image': self.image
        }

@dataclass
class Team:
    """Football team/club information."""
    id: Optional[str] = None
    name: Optional[str] = None
    short_name: Optional[str] = None
    code: Optional[str] = None
    logo: Optional[str] = None
    badge: Optional[str] = None
    colors: Dict[str, str] = field(default_factory=dict)
    founded: Optional[int] = None
    venue: Optional[Venue] = None
    country: Optional[str] = None
    national: bool = False
    
    # Additional info from TheSportsDB
    description: Optional[str] = None
    website: Optional[str] = None
    facebook: Optional[str] = None
    twitter: Optional[str] = None
    instagram: Optional[str] = None
    youtube: Optional[str] = None
    
    # API source tracking
    source_apis: List[str] = field(default_factory=list)
    last_updated: Optional[datetime] = None
    
    def __post_init__(self):
        """Post-initialization processing."""
        if self.last_updated is None:
            self.last_updated = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'short_name': self.short_name,
            'code': self.code,
            'logo': self.logo,
            'badge': self.badge,
            'colors': self.colors,
            'founded': self.founded,
            'venue': self.venue.to_dict() if self.venue else None,
            'country': self.country,
            'national': self.national,
            'description': self.description,
            'website': self.website,
            'social_media': {
                'facebook': self.facebook,
                'twitter': self.twitter,
                'instagram': self.instagram,
                'youtube': self.youtube
            },
            'source_apis': self.source_apis,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }

@dataclass
class League:
    """Football league/competition information."""
    id: Optional[str] = None
    name: Optional[str] = None
    type: Optional[str] = None
    logo: Optional[str] = None
    country: Optional[str] = None
    country_flag: Optional[str] = None
    season: Optional[int] = None
    current: bool = True
    
    # Coverage info
    fixtures: bool = True
    live_scores: bool = True
    standings: bool = True
    players: bool = True
    top_scorers: bool = True
    predictions: bool = False
    odds: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'type': self.type,
            'logo': self.logo,
            'country': self.country,
            'country_flag': self.country_flag,
            'season': self.season,
            'current': self.current,
            'coverage': {
                'fixtures': self.fixtures,
                'live_scores': self.live_scores,
                'standings': self.standings,
                'players': self.players,
                'top_scorers': self.top_scorers,
                'predictions': self.predictions,
                'odds': self.odds
            }
        }

@dataclass
class Player:
    """Player information for lineups."""
    id: Optional[str] = None
    name: Optional[str] = None
    number: Optional[int] = None
    position: Optional[PlayerPosition] = None
    grid: Optional[str] = None  # Formation position (e.g., "1:1")
    captain: bool = False
    substitute: bool = False
    
    # Additional player info
    age: Optional[int] = None
    nationality: Optional[str] = None
    photo: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'id': self.id,
            'name': self.name,
            'number': self.number,
            'position': self.position.value if self.position else None,
            'grid': self.grid,
            'captain': self.captain,
            'substitute': self.substitute,
            'age': self.age,
            'nationality': self.nationality,
            'photo': self.photo
        }

@dataclass
class Lineup:
    """Team lineup and formation."""
    team: Team
    formation: Optional[str] = None
    coach: Optional[str] = None
    
    starting_xi: List[Player] = field(default_factory=list)
    substitutes: List[Player] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'team': self.team.to_dict(),
            'formation': self.formation,
            'coach': self.coach,
            'starting_xi': [player.to_dict() for player in self.starting_xi],
            'substitutes': [player.to_dict() for player in self.substitutes]
        }

@dataclass
class Score:
    """Match score information."""
    home: Optional[int] = None
    away: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'home': self.home,
            'away': self.away
        }

@dataclass
class MatchScore:
    """Complete match scoring information."""
    halftime: Optional[Score] = None
    fulltime: Optional[Score] = None
    extratime: Optional[Score] = None
    penalty: Optional[Score] = None
    
    def __post_init__(self):
        """Initialize score objects if None."""
        if self.halftime is None:
            self.halftime = Score()
        if self.fulltime is None:
            self.fulltime = Score()
        if self.extratime is None:
            self.extratime = Score()
        if self.penalty is None:
            self.penalty = Score()
    
    @property
    def current_score(self) -> Score:
        """Get the current/final score."""
        if self.penalty and (self.penalty.home is not None or self.penalty.away is not None):
            return self.penalty
        elif self.extratime and (self.extratime.home is not None or self.extratime.away is not None):
            return self.extratime
        elif self.fulltime and (self.fulltime.home is not None or self.fulltime.away is not None):
            return self.fulltime
        elif self.halftime:
            return self.halftime
        else:
            return Score()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'halftime': self.halftime.to_dict() if self.halftime else None,
            'fulltime': self.fulltime.to_dict() if self.fulltime else None,
            'extratime': self.extratime.to_dict() if self.extratime else None,
            'penalty': self.penalty.to_dict() if self.penalty else None,
            'current': self.current_score.to_dict()
        }

@dataclass
class StreamLink:
    """Streaming link information."""
    url: Optional[str] = None
    embed_url: Optional[str] = None
    quality: Optional[str] = None
    language: Optional[str] = None
    source: Optional[str] = None
    working: bool = True
    last_checked: Optional[datetime] = None
    
    def __post_init__(self):
        """Set default last_checked time."""
        if self.last_checked is None:
            self.last_checked = datetime.now(timezone.utc)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'url': self.url,
            'embed_url': self.embed_url,
            'quality': self.quality,
            'language': self.language,
            'source': self.source,
            'working': self.working,
            'last_checked': self.last_checked.isoformat() if self.last_checked else None
        }

@dataclass
class Match:
    """Complete football match information."""
    # Basic match info
    id: Optional[str] = None
    date: Optional[datetime] = None
    timestamp: Optional[int] = None
    timezone: str = "UTC"
    
    # Teams and venue
    home_team: Optional[Team] = None
    away_team: Optional[Team] = None
    venue: Optional[Venue] = None
    
    # League and competition
    league: Optional[League] = None
    season: Optional[int] = None
    round: Optional[str] = None
    
    # Match status and officials
    status: MatchStatus = MatchStatus.SCHEDULED
    status_long: Optional[str] = None
    elapsed: Optional[int] = None
    referee: Optional[str] = None
    
    # Scoring
    score: Optional[MatchScore] = None
    goals: Optional[Score] = None  # Simple current goals
    
    # Lineups and formations
    lineups: List[Lineup] = field(default_factory=list)
    
    # Streaming information
    stream_links: List[StreamLink] = field(default_factory=list)
    
    # Data source tracking
    api_sources: Dict[str, str] = field(default_factory=dict)  # {'apifootball': 'fixture_id', 'thesportsdb': 'event_id'}
    scraped_from: Optional[str] = None
    last_updated: Optional[datetime] = None
    
    def __post_init__(self):
        """Post-initialization processing."""
        if self.last_updated is None:
            self.last_updated = datetime.now(timezone.utc)
        
        if self.score is None:
            self.score = MatchScore()
        
        if self.goals is None:
            self.goals = Score()
    
    @property
    def is_live(self) -> bool:
        """Check if match is currently live."""
        return self.status in [MatchStatus.LIVE, MatchStatus.HALFTIME]
    
    @property
    def is_finished(self) -> bool:
        """Check if match is finished."""
        return self.status == MatchStatus.FINISHED
    
    @property
    def is_scheduled(self) -> bool:
        """Check if match is scheduled (future)."""
        return self.status == MatchStatus.SCHEDULED
    
    @property
    def has_streams(self) -> bool:
        """Check if match has available streams."""
        return len(self.stream_links) > 0 and any(link.working for link in self.stream_links)
    
    @property
    def display_name(self) -> str:
        """Get formatted match display name."""
        home = self.home_team.name if self.home_team else "TBD"
        away = self.away_team.name if self.away_team else "TBD"
        return f"{home} vs {away}"
    
    @property
    def kickoff_time(self) -> Optional[str]:
        """Get formatted kickoff time."""
        if self.date:
            return self.date.strftime("%H:%M")
        return None
    
    def add_stream_link(self, url: str, embed_url: Optional[str] = None, source: Optional[str] = None):
        """Add a streaming link to the match."""
        stream = StreamLink(
            url=url,
            embed_url=embed_url,
            source=source
        )
        self.stream_links.append(stream)
    
    def get_working_streams(self) -> List[StreamLink]:
        """Get list of working stream links."""
        return [link for link in self.stream_links if link.working]
    
    def get_best_stream(self) -> Optional[StreamLink]:
        """Get the best available stream link."""
        working_streams = self.get_working_streams()
        if not working_streams:
            return None
        
        # Prioritize by quality or source
        return working_streams[0]  # For now, return first working stream
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'date': self.date.isoformat() if self.date else None,
            'timestamp': self.timestamp,
            'timezone': self.timezone,
            'display_name': self.display_name,
            'kickoff_time': self.kickoff_time,
            
            # Teams and venue
            'home_team': self.home_team.to_dict() if self.home_team else None,
            'away_team': self.away_team.to_dict() if self.away_team else None,
            'venue': self.venue.to_dict() if self.venue else None,
            
            # League info
            'league': self.league.to_dict() if self.league else None,
            'season': self.season,
            'round': self.round,
            
            # Match status
            'status': self.status.value,
            'status_long': self.status_long,
            'elapsed': self.elapsed,
            'referee': self.referee,
            
            # Scoring
            'score': self.score.to_dict() if self.score else None,
            'goals': self.goals.to_dict() if self.goals else None,
            
            # Lineups
            'lineups': [lineup.to_dict() for lineup in self.lineups],
            
            # Streaming
            'stream_links': [link.to_dict() for link in self.stream_links],
            'has_streams': self.has_streams,
            
            # Status flags
            'is_live': self.is_live,
            'is_finished': self.is_finished,
            'is_scheduled': self.is_scheduled,
            
            # Metadata
            'api_sources': self.api_sources,
            'scraped_from': self.scraped_from,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }

@dataclass
class LeagueStanding:
    """League table standing for a team."""
    position: int
    team: Team
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    goal_difference: int = 0
    points: int = 0
    form: Optional[str] = None  # e.g., "WWDLW"
    
    @property
    def win_percentage(self) -> float:
        """Calculate win percentage."""
        if self.played == 0:
            return 0.0
        return (self.won / self.played) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'position': self.position,
            'team': self.team.to_dict(),
            'played': self.played,
            'won': self.won,
            'drawn': self.drawn,
            'lost': self.lost,
            'goals_for': self.goals_for,
            'goals_against': self.goals_against,
            'goal_difference': self.goal_difference,
            'points': self.points,
            'form': self.form,
            'win_percentage': round(self.win_percentage, 1)
        }

def create_sample_match() -> Match:
    """Create a sample match for testing."""
    # Sample teams
    home_team = Team(
        id="33",
        name="Manchester United", 
        short_name="Man United",
        code="MUN",
        logo="https://media.api-sports.io/football/teams/33.png",
        colors={"primary": "#CC0000", "secondary": "#FFFFFF"}
    )
    
    away_team = Team(
        id="34",
        name="Newcastle United",
        short_name="Newcastle", 
        code="NEW",
        logo="https://media.api-sports.io/football/teams/34.png",
        colors={"primary": "#000000", "secondary": "#FFFFFF"}
    )
    
    # Sample venue
    venue = Venue(
        id="494",
        name="Old Trafford",
        city="Manchester",
        country="England",
        capacity=74879
    )
    
    # Sample league
    league = League(
        id="39",
        name="Premier League",
        country="England",
        logo="https://media.api-sports.io/football/leagues/39.png",
        season=2024
    )
    
    # Create match
    match = Match(
        id="715316",
        date=datetime.now(timezone.utc),
        home_team=home_team,
        away_team=away_team,
        venue=venue,
        league=league,
        status=MatchStatus.LIVE,
        elapsed=45,
        referee="Mike Dean"
    )
    
    # Add some goals
    match.goals = Score(home=1, away=0)
    if match.score:
        match.score.halftime = Score(home=1, away=0)
    
    # Add a stream link
    match.add_stream_link(
        url="https://socceronline.me/match-page", 
        embed_url="https://embedsports.me/stream-1",
        source="socceronline"
    )
    
    return match

if __name__ == "__main__":
    # Test the data models
    print("🧪 Testing Sports Data Models...")
    
    # Create sample match
    sample_match = create_sample_match()
    
    # Convert to JSON
    match_json = json.dumps(sample_match.to_dict(), indent=2)
    print("\n📋 Sample Match JSON:")
    print(match_json)
    
    print(f"\n✅ Match: {sample_match.display_name}")
    print(f"⏰ Kickoff: {sample_match.kickoff_time}")
    print(f"🔴 Status: {sample_match.status.value}")
    print(f"📺 Has streams: {sample_match.has_streams}")
    if sample_match.venue:
        print(f"🏟️ Venue: {sample_match.venue.name}")
    
    print("\n✅ Data models working correctly!")