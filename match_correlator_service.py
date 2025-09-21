#!/usr/bin/env python3
"""
Match Correlator - API Data & Stream Matching Service
===================================================

Intelligent matching service that correlates sports data from APIs
with streaming links from web scraping sources.

Key Features:
- Fuzzy team name matching with common variations
- Time-based correlation with timezone handling  
- League/competition verification
- Confidence scoring for matches
- Manual override mappings for edge cases

Author: Assistant
Version: 1.0.0
"""

import logging
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass
from difflib import SequenceMatcher
import json

# Import our data models
from sports_data_models import Match, Team, StreamLink, MatchStatus

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class MatchCorrelation:
    """Represents a correlation between API match and scraped match."""
    api_match: Match
    scraped_match: Optional[Match] = None
    confidence_score: float = 0.0
    correlation_factors: Optional[Dict[str, float]] = None
    reasoning: Optional[List[str]] = None
    
    def __post_init__(self):
        if self.correlation_factors is None:
            self.correlation_factors = {}
        if self.reasoning is None:
            self.reasoning = []

class TeamNameMatcher:
    """Advanced team name matching with common variations."""
    
    def __init__(self):
        """Initialize with common team name mappings."""
        # Common team name variations (scraped_name: [api_names])
        self.name_mappings = {
            # Premier League variations
            "man united": ["manchester united", "man utd", "manchester utd"],
            "man city": ["manchester city", "man city", "mcfc"],
            "tottenham": ["tottenham hotspur", "spurs", "tottenham"],
            "newcastle": ["newcastle united", "newcastle", "nufc"],
            "west ham": ["west ham united", "west ham", "whu"],
            "brighton": ["brighton & hove albion", "brighton", "brighton and hove albion"],
            "wolves": ["wolverhampton wanderers", "wolverhampton", "wolves"],
            "leicester": ["leicester city", "leicester", "lcfc"],
            "crystal palace": ["crystal palace", "palace", "cpfc"],
            "aston villa": ["aston villa", "villa", "avfc"],
            "nottm forest": ["nottingham forest", "nottm forest", "nffc"],
            
            # La Liga variations
            "real madrid": ["real madrid", "real madrid cf", "madrid"],
            "barcelona": ["fc barcelona", "barcelona", "barca"],
            "atletico madrid": ["atletico madrid", "atletico de madrid", "atletico"],
            "athletic bilbao": ["athletic club", "athletic bilbao", "athletic"],
            "real sociedad": ["real sociedad", "r. sociedad", "sociedad"],
            "real betis": ["real betis", "betis", "r. betis"],
            
            # Bundesliga variations
            "bayern munich": ["fc bayern munich", "bayern munich", "bayern", "fcb"],
            "borussia dortmund": ["bv borussia dortmund", "dortmund", "bvb"],
            "rb leipzig": ["rasenballsport leipzig", "leipzig", "rbl"],
            "bayer leverkusen": ["bayer 04 leverkusen", "leverkusen", "b04"],
            
            # Serie A variations
            "juventus": ["juventus fc", "juventus", "juve"],
            "ac milan": ["ac milan", "milan", "acm"],
            "inter milan": ["fc internazionale milano", "inter", "internazionale"],
            "as roma": ["as roma", "roma", "asr"],
            "napoli": ["ssc napoli", "napoli", "ssn"],
            
            # International variations
            "usa": ["united states", "usmnt", "usa"],
            "england": ["england", "eng", "three lions"],
            "spain": ["spain", "esp", "la roja"],
            "germany": ["germany", "ger", "die mannschaft"],
            "france": ["france", "fra", "les bleus"],
        }
        
        # Build reverse mapping for faster lookups
        self.reverse_mappings = {}
        for scraped_name, api_names in self.name_mappings.items():
            for api_name in api_names:
                self.reverse_mappings[api_name.lower()] = scraped_name.lower()
    
    def normalize_team_name(self, name: str) -> str:
        """Normalize team name for comparison."""
        if not name:
            return ""
        
        # Convert to lowercase and remove common suffixes/prefixes
        normalized = name.lower().strip()
        
        # Remove common prefixes and suffixes
        prefixes_to_remove = ["fc ", "cf ", "ac ", "as ", "rc ", "sc ", "bv ", "sv "]
        suffixes_to_remove = [" fc", " cf", " ac", " as", " rc", " sc", " united", " city", " town", 
                            " rovers", " wanderers", " athletic", " club", " hotspur"]
        
        for prefix in prefixes_to_remove:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):]
                break
        
        for suffix in suffixes_to_remove:
            if normalized.endswith(suffix):
                normalized = normalized[:-len(suffix)]
                break
        
        # Remove special characters and extra spaces
        normalized = re.sub(r'[^\w\s]', '', normalized)
        normalized = re.sub(r'\s+', ' ', normalized).strip()
        
        return normalized
    
    def calculate_similarity(self, name1: str, name2: str) -> float:
        """Calculate similarity score between two team names."""
        if not name1 or not name2:
            return 0.0
        
        # Normalize names
        norm1 = self.normalize_team_name(name1)
        norm2 = self.normalize_team_name(name2)
        
        # Exact match after normalization
        if norm1 == norm2:
            return 1.0
        
        # Check predefined mappings
        if norm1 in self.reverse_mappings and self.reverse_mappings[norm1] == norm2:
            return 0.95
        if norm2 in self.reverse_mappings and self.reverse_mappings[norm2] == norm1:
            return 0.95
        
        # Substring matching
        if norm1 in norm2 or norm2 in norm1:
            return 0.8
        
        # Fuzzy string matching
        similarity = SequenceMatcher(None, norm1, norm2).ratio()
        
        # Boost score for common words
        common_words = set(norm1.split()) & set(norm2.split())
        if common_words:
            word_boost = len(common_words) * 0.1
            similarity = min(1.0, similarity + word_boost)
        
        return similarity
    
    def find_best_match(self, target_name: str, candidate_names: List[str]) -> Tuple[Optional[str], float]:
        """Find the best matching team name from candidates."""
        best_match = None
        best_score = 0.0
        
        for candidate in candidate_names:
            score = self.calculate_similarity(target_name, candidate)
            if score > best_score:
                best_score = score
                best_match = candidate
        
        return best_match, best_score

class MatchCorrelationService:
    """Service for correlating API matches with scraped streaming data."""
    
    def __init__(self):
        """Initialize the correlation service."""
        self.team_matcher = TeamNameMatcher()
        
        # Correlation thresholds
        self.min_confidence_threshold = 0.6
        self.high_confidence_threshold = 0.8
        
        # Time correlation settings
        self.max_time_difference = timedelta(minutes=30)  # Max allowed time difference
        
        # Manual correlation overrides (for edge cases)
        self.manual_overrides = {}
        
        logger.info("MatchCorrelationService initialized")
    
    def correlate_matches(self, api_matches: List[Match], scraped_matches: List[Match]) -> List[MatchCorrelation]:
        """
        Correlate API matches with scraped matches to find streaming links.
        
        Args:
            api_matches: Matches from sports APIs
            scraped_matches: Matches from web scraping
            
        Returns:
            List of match correlations with confidence scores
        """
        correlations = []
        
        for api_match in api_matches:
            correlation = self._find_best_correlation(api_match, scraped_matches)
            correlations.append(correlation)
        
        # Log correlation statistics
        successful_correlations = [c for c in correlations if c.confidence_score >= self.min_confidence_threshold]
        logger.info(f"Correlated {len(successful_correlations)}/{len(api_matches)} matches "
                   f"(min confidence: {self.min_confidence_threshold})")
        
        return correlations
    
    def _find_best_correlation(self, api_match: Match, scraped_matches: List[Match]) -> MatchCorrelation:
        """Find the best correlation for a single API match."""
        best_correlation = MatchCorrelation(api_match=api_match)
        
        for scraped_match in scraped_matches:
            correlation = self._calculate_correlation(api_match, scraped_match)
            
            if correlation.confidence_score > best_correlation.confidence_score:
                best_correlation = correlation
        
        return best_correlation
    
    def _calculate_correlation(self, api_match: Match, scraped_match: Match) -> MatchCorrelation:
        """Calculate correlation score between an API match and scraped match."""
        factors = {}
        reasoning = []
        
        # 1. Team name matching (40% weight)
        home_similarity = self._calculate_team_similarity(api_match.home_team, scraped_match.home_team)
        away_similarity = self._calculate_team_similarity(api_match.away_team, scraped_match.away_team)
        
        # Check for potential team swap (sometimes home/away is different)
        home_away_swap_home = self._calculate_team_similarity(api_match.home_team, scraped_match.away_team)
        home_away_swap_away = self._calculate_team_similarity(api_match.away_team, scraped_match.home_team)
        
        team_score = max(
            (home_similarity + away_similarity) / 2,  # Normal order
            (home_away_swap_home + home_away_swap_away) / 2  # Swapped order
        )
        
        factors['team_similarity'] = team_score
        if team_score > 0.8:
            reasoning.append(f"Strong team name match ({team_score:.2f})")
        elif team_score > 0.6:
            reasoning.append(f"Good team name match ({team_score:.2f})")
        elif team_score > 0.4:
            reasoning.append(f"Partial team name match ({team_score:.2f})")
        
        # 2. Time correlation (30% weight)
        time_score = self._calculate_time_correlation(api_match, scraped_match)
        factors['time_correlation'] = time_score
        
        if time_score > 0.8:
            reasoning.append("Excellent time match")
        elif time_score > 0.6:
            reasoning.append("Good time correlation")
        elif time_score > 0.3:
            reasoning.append("Acceptable time difference")
        else:
            reasoning.append("Poor time correlation")
        
        # 3. League/competition matching (20% weight)
        league_score = self._calculate_league_correlation(api_match, scraped_match)
        factors['league_correlation'] = league_score
        
        if league_score > 0.5:
            reasoning.append("League information matches")
        
        # 4. Status correlation (10% weight)
        status_score = self._calculate_status_correlation(api_match, scraped_match)
        factors['status_correlation'] = status_score
        
        # Calculate weighted confidence score
        confidence = (
            team_score * 0.4 +
            time_score * 0.3 +
            league_score * 0.2 +
            status_score * 0.1
        )
        
        # Bonus for having stream links
        if scraped_match.has_streams:
            confidence += 0.05
            reasoning.append("Has available streams")
        
        # Penalty for very old scraped data
        if scraped_match.last_updated:
            hours_old = (datetime.now(timezone.utc) - scraped_match.last_updated).total_seconds() / 3600
            if hours_old > 6:
                confidence -= 0.1
                reasoning.append(f"Scraped data is {hours_old:.1f} hours old")
        
        return MatchCorrelation(
            api_match=api_match,
            scraped_match=scraped_match,
            confidence_score=min(1.0, max(0.0, confidence)),
            correlation_factors=factors,
            reasoning=reasoning
        )
    
    def _calculate_team_similarity(self, api_team: Optional[Team], scraped_team: Optional[Team]) -> float:
        """Calculate similarity between API team and scraped team."""
        if not api_team or not scraped_team:
            return 0.0
        
        if not api_team.name or not scraped_team.name:
            return 0.0
        
        return self.team_matcher.calculate_similarity(api_team.name, scraped_team.name)
    
    def _calculate_time_correlation(self, api_match: Match, scraped_match: Match) -> float:
        """Calculate time correlation between matches."""
        if not api_match.date or not scraped_match.date:
            return 0.5  # Neutral score if time data is missing
        
        # Calculate time difference
        time_diff = abs(api_match.date - scraped_match.date)
        
        if time_diff <= timedelta(minutes=5):
            return 1.0
        elif time_diff <= timedelta(minutes=15):
            return 0.8
        elif time_diff <= timedelta(minutes=30):
            return 0.6
        elif time_diff <= timedelta(hours=1):
            return 0.4
        elif time_diff <= timedelta(hours=3):
            return 0.2
        else:
            return 0.0
    
    def _calculate_league_correlation(self, api_match: Match, scraped_match: Match) -> float:
        """Calculate league/competition correlation."""
        if not api_match.league or not scraped_match.league:
            return 0.5  # Neutral score if league data is missing
        
        if not api_match.league.name or not scraped_match.league.name:
            return 0.5
        
        # Simple string similarity for league names
        similarity = SequenceMatcher(None, 
                                   api_match.league.name.lower(), 
                                   scraped_match.league.name.lower()).ratio()
        
        return similarity
    
    def _calculate_status_correlation(self, api_match: Match, scraped_match: Match) -> float:
        """Calculate status correlation between matches."""
        # Both live
        if api_match.is_live and scraped_match.is_live:
            return 1.0
        
        # Both finished
        if api_match.is_finished and scraped_match.is_finished:
            return 0.8
        
        # Both scheduled
        if api_match.is_scheduled and scraped_match.is_scheduled:
            return 0.7
        
        # Different statuses
        return 0.3
    
    def merge_match_data(self, correlation: MatchCorrelation) -> Match:
        """
        Merge API match data with scraped stream data.
        
        Args:
            correlation: Match correlation with both API and scraped data
            
        Returns:
            Enhanced match with comprehensive data and stream links
        """
        api_match = correlation.api_match
        scraped_match = correlation.scraped_match
        
        if not scraped_match:
            # No scraped match found, return API match as-is
            return api_match
        
        # Create enhanced match starting with API data (more comprehensive)
        enhanced_match = Match(
            # Use API data as primary source
            id=api_match.id,
            date=api_match.date,
            timestamp=api_match.timestamp,
            timezone=api_match.timezone,
            home_team=api_match.home_team,
            away_team=api_match.away_team,
            venue=api_match.venue,
            league=api_match.league,
            season=api_match.season,
            round=api_match.round,
            status=api_match.status,
            status_long=api_match.status_long,
            elapsed=api_match.elapsed,
            referee=api_match.referee,
            score=api_match.score,
            goals=api_match.goals,
            lineups=api_match.lineups,
            
            # Add stream data from scraped match
            stream_links=scraped_match.stream_links,
            
            # Merge API sources
            api_sources={**api_match.api_sources, **scraped_match.api_sources},
            scraped_from=scraped_match.scraped_from,
            last_updated=datetime.now(timezone.utc)
        )
        
        # Add correlation metadata
        enhanced_match.api_sources['correlation_confidence'] = str(correlation.confidence_score)
        enhanced_match.api_sources['correlation_factors'] = json.dumps(correlation.correlation_factors)
        
        return enhanced_match
    
    def get_correlation_stats(self, correlations: List[MatchCorrelation]) -> Dict[str, Any]:
        """Generate statistics about correlation results."""
        total = len(correlations)
        if total == 0:
            return {}
        
        successful = [c for c in correlations if c.confidence_score >= self.min_confidence_threshold]
        high_confidence = [c for c in correlations if c.confidence_score >= self.high_confidence_threshold]
        
        avg_confidence = sum(c.confidence_score for c in correlations) / total
        
        return {
            'total_matches': total,
            'successful_correlations': len(successful),
            'high_confidence_correlations': len(high_confidence),
            'success_rate': len(successful) / total * 100,
            'high_confidence_rate': len(high_confidence) / total * 100,
            'average_confidence': round(avg_confidence, 3),
            'confidence_distribution': {
                'excellent (0.9+)': len([c for c in correlations if c.confidence_score >= 0.9]),
                'good (0.7-0.9)': len([c for c in correlations if 0.7 <= c.confidence_score < 0.9]),
                'fair (0.5-0.7)': len([c for c in correlations if 0.5 <= c.confidence_score < 0.7]),
                'poor (<0.5)': len([c for c in correlations if c.confidence_score < 0.5])
            }
        }

def main():
    """Test the match correlation service."""
    print("🧪 Testing Match Correlation Service...")
    
    # Initialize service
    correlator = MatchCorrelationService()
    
    # Test team name matching
    print("\n🔍 Testing team name matching...")
    matcher = correlator.team_matcher
    
    test_pairs = [
        ("Manchester United", "Man United"),
        ("Manchester City", "Man City"),  
        ("Brighton & Hove Albion", "Brighton"),
        ("Tottenham Hotspur", "Spurs"),
        ("Real Madrid CF", "Real Madrid"),
        ("FC Barcelona", "Barcelona")
    ]
    
    for name1, name2 in test_pairs:
        similarity = matcher.calculate_similarity(name1, name2)
        print(f"   {name1} <-> {name2}: {similarity:.2f}")
    
    # Create sample matches for correlation testing
    print("\n⚽ Testing match correlation...")
    
    # Sample API match
    api_match = Match(
        id="12345",
        date=datetime.now(timezone.utc),
        home_team=Team(name="Manchester United"),
        away_team=Team(name="Liverpool"),
        status=MatchStatus.LIVE
    )
    
    # Sample scraped match (with slight variations)
    scraped_match = Match(
        id="scraped_1",
        date=datetime.now(timezone.utc) + timedelta(minutes=5),
        home_team=Team(name="Man United"),
        away_team=Team(name="Liverpool FC"),
        status=MatchStatus.LIVE,
        stream_links=[StreamLink(url="https://example.com/stream", embed_url="https://embed.example.com")]
    )
    
    # Test correlation
    correlation = correlator._calculate_correlation(api_match, scraped_match)
    
    print(f"   Confidence Score: {correlation.confidence_score:.2f}")
    print(f"   Factors: {correlation.correlation_factors}")
    print(f"   Reasoning: {correlation.reasoning}")
    
    # Test merging
    enhanced_match = correlator.merge_match_data(correlation)
    print(f"\n✨ Enhanced match: {enhanced_match.display_name}")
    print(f"   Has streams: {enhanced_match.has_streams}")
    print(f"   Stream count: {len(enhanced_match.stream_links)}")
    
    print("\n✅ Match correlation test complete!")

if __name__ == "__main__":
    main()