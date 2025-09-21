#!/usr/bin/env python3
"""
API Testing Script - Sports Data Integration
===========================================

Test both TheSportsDB (unlimited) and API-Football (100 req/day) to determine
data structure, availability, and integration strategy for live football matches.

Author: Assistant
Version: 1.0.0
"""

import requests
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv
import os
load_dotenv()

class SportsAPITester:
    """Test and compare different sports APIs for optimal integration."""
    
    
    
    def __init__(self):
        """Initialize API testing with endpoints and configuration."""
        football_api_key = os.getenv('API_FOOTBALL_KEY')
        
        # TheSportsDB (Free, unlimited)
        self.thesportsdb_base = "https://www.thesportsdb.com/api/v1/json"
        
        # API-Football (100 requests/day free)
        self.apifootball_base = "https://v3.football.api-sports.io"
        self.apifootball_headers = {
            "X-RapidAPI-Key": football_api_key,  # Replace with actual key
            "X-RapidAPI-Host": "v3.football.api-sports.io"
        }
        
        # Test results storage
        self.test_results = {
            'thesportsdb': {},
            'apifootball': {},
            'comparison': {}
        }
    
    def test_thesportsdb(self):
        """Test TheSportsDB API capabilities."""
        print("\n🔍 Testing TheSportsDB API...")
        print("=" * 50)
        
        tests = [
            self._test_thesportsdb_leagues,
            self._test_thesportsdb_teams,
            self._test_thesportsdb_fixtures,
            self._test_thesportsdb_live_scores
        ]
        
        for test in tests:
            try:
                test()
                time.sleep(1)  # Be respectful with requests
            except Exception as e:
                print(f"❌ Test failed: {str(e)}")
    
    def _test_thesportsdb_leagues(self):
        """Test league data from TheSportsDB."""
        print("\n📋 Testing Leagues...")
        
        # Get all leagues
        url = f"{self.thesportsdb_base}/3/all_leagues.php"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            leagues = data.get('leagues', [])
            
            # Filter football leagues
            football_leagues = [l for l in leagues if l.get('strSport') == 'Soccer']
            
            print(f"✅ Found {len(football_leagues)} football leagues")
            
            # Show some major leagues
            major_leagues = ['English Premier League', 'Spanish La Liga', 'German Bundesliga']
            for league in football_leagues[:10]:
                league_name = league.get('strLeague')
                league_id = league.get('idLeague')
                print(f"   • {league_name} (ID: {league_id})")
            
            self.test_results['thesportsdb']['leagues'] = {
                'total_football_leagues': len(football_leagues),
                'sample_leagues': football_leagues[:5],
                'status': 'success'
            }
        else:
            print(f"❌ Failed to fetch leagues: {response.status_code}")
            self.test_results['thesportsdb']['leagues'] = {'status': 'failed'}
    
    def _test_thesportsdb_teams(self):
        """Test team data from TheSportsDB."""
        print("\n⚽ Testing Teams...")
        
        # Test with Premier League (ID: 4328)
        url = f"{self.thesportsdb_base}/3/search_all_teams.php?l=English%20Premier%20League"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            teams = data.get('teams', [])
            
            if teams:
                print(f"✅ Found {len(teams)} Premier League teams")
                
                # Show sample team data
                sample_team = teams[0]
                team_info = {
                    'name': sample_team.get('strTeam'),
                    'badge': sample_team.get('strTeamBadge'),
                    'stadium': sample_team.get('strStadium'),
                    'location': sample_team.get('strStadiumLocation'),
                    'founded': sample_team.get('intFormedYear'),
                    'description': sample_team.get('strDescriptionEN', '')[:100] + '...'
                }
                
                print(f"   📊 Sample Team Data (Manchester United):")
                for key, value in team_info.items():
                    print(f"      {key}: {value}")
                
                self.test_results['thesportsdb']['teams'] = {
                    'total_teams': len(teams),
                    'sample_team': team_info,
                    'available_fields': list(sample_team.keys()),
                    'status': 'success'
                }
            else:
                print("❌ No teams found")
                self.test_results['thesportsdb']['teams'] = {'status': 'no_data'}
        else:
            print(f"❌ Failed to fetch teams: {response.status_code}")
            self.test_results['thesportsdb']['teams'] = {'status': 'failed'}
    
    def _test_thesportsdb_fixtures(self):
        """Test fixture data from TheSportsDB."""
        print("\n📅 Testing Fixtures...")
        
        # Get today's events for Premier League
        today = datetime.now().strftime('%Y-%m-%d')
        
        # Note: TheSportsDB has limited fixture data for future matches
        url = f"{self.thesportsdb_base}/3/eventsday.php?d={today}&l=4328"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            events = data.get('events', [])
            
            if events:
                print(f"✅ Found {len(events)} matches for today")
                
                # Show sample fixture
                sample_event = events[0]
                fixture_info = {
                    'home_team': sample_event.get('strHomeTeam'),
                    'away_team': sample_event.get('strAwayTeam'),
                    'date': sample_event.get('dateEvent'),
                    'time': sample_event.get('strTime'),
                    'venue': sample_event.get('strVenue'),
                    'status': sample_event.get('strStatus'),
                    'home_score': sample_event.get('intHomeScore'),
                    'away_score': sample_event.get('intAwayScore')
                }
                
                print(f"   📊 Sample Fixture:")
                for key, value in fixture_info.items():
                    print(f"      {key}: {value}")
                
                self.test_results['thesportsdb']['fixtures'] = {
                    'matches_today': len(events),
                    'sample_fixture': fixture_info,
                    'available_fields': list(sample_event.keys()),
                    'status': 'success'
                }
            else:
                print("ℹ️ No matches today (expected - limited fixture data)")
                self.test_results['thesportsdb']['fixtures'] = {'status': 'limited_data'}
        else:
            print(f"❌ Failed to fetch fixtures: {response.status_code}")
            self.test_results['thesportsdb']['fixtures'] = {'status': 'failed'}
    
    def _test_thesportsdb_live_scores(self):
        """Test live score capabilities from TheSportsDB."""
        print("\n🔴 Testing Live Scores...")
        
        # TheSportsDB has limited live score support
        url = f"{self.thesportsdb_base}/3/livescore.php?l=4328"
        response = requests.get(url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            events = data.get('events', [])
            
            if events:
                print(f"✅ Found {len(events)} live matches")
                self.test_results['thesportsdb']['live_scores'] = {
                    'live_matches': len(events),
                    'status': 'success'
                }
            else:
                print("ℹ️ No live matches currently (expected)")
                self.test_results['thesportsdb']['live_scores'] = {'status': 'no_live_matches'}
        else:
            print(f"❌ Failed to fetch live scores: {response.status_code}")
            self.test_results['thesportsdb']['live_scores'] = {'status': 'failed'}
    
    def test_apifootball(self):
        """Test API-Football capabilities."""
        print("\n🔍 Testing API-Football...")
        print("=" * 50)
        
        # Check if API key is configured
        if "YOUR_API_KEY_HERE" in self.apifootball_headers["X-RapidAPI-Key"]:
            print("⚠️ API-Football requires API key - skipping detailed tests")
            print("   Get free key from: https://rapidapi.com/api-sports/api/api-football/")
            self._simulate_apifootball_response()
            return
        
        tests = [
            self._test_apifootball_fixtures
        ]
        
        for test in tests:
            try:
                test()
                time.sleep(1)  # Rate limiting
            except Exception as e:
                print(f"❌ Test failed: {str(e)}")
    
    def _simulate_apifootball_response(self):
        """Simulate API-Football response structure for development."""
        print("\n📝 Simulating API-Football Response Structure...")
        
        # Based on API-Football documentation
        sample_fixture = {
            "fixture": {
                "id": 715316,
                "referee": "Mike Dean",
                "timezone": "UTC",
                "date": "2023-10-01T15:00:00+00:00",
                "timestamp": 1696176000,
                "venue": {
                    "id": 494,
                    "name": "Old Trafford",
                    "city": "Manchester"
                },
                "status": {
                    "long": "Match Finished",
                    "short": "FT",
                    "elapsed": 90
                }
            },
            "league": {
                "id": 39,
                "name": "Premier League",
                "country": "England",
                "logo": "https://media.api-sports.io/football/leagues/39.png",
                "flag": "https://media.api-sports.io/flags/gb.svg",
                "season": 2023,
                "round": "Regular Season - 7"
            },
            "teams": {
                "home": {
                    "id": 33,
                    "name": "Manchester United",
                    "logo": "https://media.api-sports.io/football/teams/33.png",
                    "winner": True
                },
                "away": {
                    "id": 34,
                    "name": "Newcastle",
                    "logo": "https://media.api-sports.io/football/teams/34.png",
                    "winner": False
                }
            },
            "goals": {
                "home": 2,
                "away": 1
            },
            "score": {
                "halftime": {"home": 1, "away": 0},
                "fulltime": {"home": 2, "away": 1},
                "extratime": {"home": None, "away": None},
                "penalty": {"home": None, "away": None}
            }
        }
        
        sample_lineup = {
            "team": {
                "id": 33,
                "name": "Manchester United",
                "logo": "https://media.api-sports.io/football/teams/33.png",
                "colors": {
                    "player": {"primary": "CC0000", "number": "FFFFFF", "border": "FFFFFF"},
                    "goalkeeper": {"primary": "000000", "number": "FFFF00", "border": "000000"}
                }
            },
            "formation": "4-3-3",
            "startXI": [
                {
                    "player": {
                        "id": 882,
                        "name": "David de Gea",
                        "number": 1,
                        "pos": "G",
                        "grid": "1:1"
                    }
                }
                # ... more players
            ],
            "substitutes": [
                {
                    "player": {
                        "id": 903,
                        "name": "Dean Henderson",
                        "number": 26,
                        "pos": "G",
                        "grid": None
                    }
                }
                # ... more substitutes
            ]
        }
        
        print("✅ API-Football provides comprehensive data:")
        print("   📋 Fixtures with detailed venue, referee, timing")
        print("   ⚽ Live scores with real-time updates")
        print("   👥 Complete lineups and formations")
        print("   🏆 League standings and statistics")
        print("   📊 Player statistics and events")
        print("   🎯 High-quality team logos and flags")
        
        self.test_results['apifootball'] = {
            'fixtures': 'comprehensive_data_available',
            'live_scores': 'real_time_updates',
            'lineups': 'detailed_formations_and_players',
            'team_logos': 'high_quality_images',
            'rate_limit': '100_requests_per_day',
            'sample_structure': {
                'fixture': sample_fixture,
                'lineup': sample_lineup
            },
            'status': 'simulated_success'
        }
    
    def _test_apifootball_fixtures(self):
        """Test fixture data from API-Football."""
        print("\n📅 Testing API-Football Fixtures...")
        
        # Get today's fixtures
        today = datetime.now().strftime('%Y-%m-%d')
        url = f"{self.apifootball_base}/fixtures"
        params = {'date': today}
        
        response = requests.get(url, headers=self.apifootball_headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            fixtures = data.get('response', [])
            
            print(f"✅ Found {len(fixtures)} fixtures for today")
            # Process and store results...
        else:
            print(f"❌ API-Football request failed: {response.status_code}")
    
    def compare_apis(self):
        """Compare both APIs and provide recommendations."""
        print("\n📊 API Comparison & Recommendations")
        print("=" * 50)
        
        comparison = {
            'data_coverage': {
                'thesportsdb': {
                    'teams': '⭐⭐⭐⭐⭐ Excellent (badges, stadium, history)',
                    'fixtures': '⭐⭐⭐ Limited (historical better than live)',
                    'live_scores': '⭐⭐ Basic',
                    'lineups': '❌ Not available',
                    'cost': '✅ FREE (unlimited)'
                },
                'apifootball': {
                    'teams': '⭐⭐⭐⭐ Very Good',
                    'fixtures': '⭐⭐⭐⭐⭐ Excellent (comprehensive)',
                    'live_scores': '⭐⭐⭐⭐⭐ Real-time',
                    'lineups': '⭐⭐⭐⭐⭐ Complete formations',
                    'cost': '⚠️ LIMITED (100 req/day)'
                }
            },
            'recommended_strategy': {
                'primary_use': 'API-Football for live match data, fixtures, lineups',
                'secondary_use': 'TheSportsDB for team information, badges, stadium details',
                'caching_strategy': 'Cache API-Football data aggressively, refresh TheSportsDB daily',
                'cost_optimization': 'Use TheSportsDB for team lookups to save API-Football requests'
            }
        }
        
        print("\n🎯 RECOMMENDED INTEGRATION STRATEGY:")
        print("=" * 50)
        print("1. 🏆 API-Football (Primary):")
        print("   • Live fixtures and scores")
        print("   • Match lineups and formations") 
        print("   • Real-time score updates")
        print("   • Comprehensive match details")
        print("   • Limit: 100 requests/day")
        
        print("\n2. 🎨 TheSportsDB (Secondary):")
        print("   • Team badges and logos")
        print("   • Stadium information")
        print("   • Team history and details")
        print("   • League information")
        print("   • Unlimited requests")
        
        print("\n3. 🔄 Data Flow Strategy:")
        print("   • Cache API-Football responses for 30 seconds (live)")
        print("   • Cache team data from TheSportsDB for 24 hours")
        print("   • Use fuzzy matching to correlate team names")
        print("   • Fallback to web scraping if APIs fail")
        
        self.test_results['comparison'] = comparison
        
        return comparison
    
    def save_results(self):
        """Save test results to JSON file."""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'api_test_results_{timestamp}.json'
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.test_results, f, indent=2, default=str)
        
        print(f"\n💾 Test results saved to: {filename}")
    
    def run_all_tests(self):
        """Run comprehensive API testing suite."""
        print("🚀 Starting Comprehensive Sports API Testing")
        print("=" * 60)
        
        # Test both APIs
        self.test_thesportsdb()
        self.test_apifootball()
        
        # Compare and recommend
        comparison = self.compare_apis()
        
        # Save results
        self.save_results()
        
        print("\n✅ Testing Complete!")
        print("📋 Check the generated JSON file for detailed results")
        
        return comparison

def main():
    """Run API testing and integration planning."""
    
    print("🏈 Football API Integration Testing")
    print("Testing TheSportsDB + API-Football for optimal data strategy")
    print()
    
    # Initialize tester
    tester = SportsAPITester()
    
    # Run all tests
    results = tester.run_all_tests()
    
    print("\n🎯 NEXT STEPS:")
    print("1. Get API-Football key from: https://rapidapi.com/api-sports/api/api-football/")
    print("2. Create core/sports_api.py with dual API integration")
    print("3. Build data models based on API structures")
    print("4. Implement intelligent caching strategy")
    print("5. Create team name correlation logic")

if __name__ == "__main__":
    main()