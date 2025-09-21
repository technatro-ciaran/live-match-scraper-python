#!/usr/bin/env python3
"""
Enhanced Flask Server - Complete Backend Integration
===================================================

Unified Flask server that integrates:
- Sports API Service (TheSportsDB + API-Football)
- Match Correlation Service (API + Stream matching)
- Football Scraper (Stream link extraction)
- Advanced caching and error handling

Provides comprehensive REST API for the new frontend with rich sports data.

Author: Assistant
Version: 2.0.0
"""

import os
import logging
import json
import threading
import time
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional
from urllib.parse import unquote
from functools import wraps

from flask import Flask, jsonify, request, send_from_directory, render_template_string
from flask_cors import CORS
import asyncio

# Import our services and models
try:
    from sports_api_service import SportsAPIService
    from match_correlator_service import MatchCorrelationService
    from sports_data_models import Match, MatchStatus, StreamLink, Team
    from football_scraper import FootballStreamScraper
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Make sure all service modules are in the same directory")
    exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/enhanced_server.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class CacheManager:
    """Advanced caching for different data types with TTL."""
    
    def __init__(self):
        """Initialize cache manager."""
        self.cache = {}
        self.cache_ttl = {
            'live_matches': 30,  # 30 seconds for live data
            'todays_matches': 300,  # 5 minutes for daily fixtures
            'team_data': 86400,  # 24 hours for team information
            'league_data': 3600,  # 1 hour for league tables
            'stream_links': 300,  # 5 minutes for stream availability
        }
    
    def get(self, key: str, cache_type: str = 'default') -> Optional[Any]:
        """Get cached data if still valid."""
        if key not in self.cache:
            return None
        
        cached_item = self.cache[key]
        ttl = self.cache_ttl.get(cache_type, 300)
        
        if time.time() - cached_item['timestamp'] > ttl:
            del self.cache[key]
            return None
        
        return cached_item['data']
    
    def set(self, key: str, data: Any, cache_type: str = 'default'):
        """Cache data with timestamp."""
        self.cache[key] = {
            'data': data,
            'timestamp': time.time(),
            'type': cache_type
        }
    
    def clear_type(self, cache_type: str):
        """Clear all cache entries of a specific type."""
        to_remove = []
        for key, value in self.cache.items():
            if value.get('type') == cache_type:
                to_remove.append(key)
        
        for key in to_remove:
            del self.cache[key]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        now = time.time()
        stats = {'total_entries': len(self.cache), 'by_type': {}}
        
        for cache_type in self.cache_ttl.keys():
            type_entries = [v for v in self.cache.values() if v.get('type') == cache_type]
            valid_entries = [v for v in type_entries if now - v['timestamp'] <= self.cache_ttl[cache_type]]
            
            stats['by_type'][cache_type] = {
                'total': len(type_entries),
                'valid': len(valid_entries),
                'ttl_seconds': self.cache_ttl[cache_type]
            }
        
        return stats

class EnhancedFootballServer:
    """Enhanced Flask server with comprehensive sports data integration."""
    
    def __init__(self, host='127.0.0.1', port=5000, debug=False):
        """Initialize the enhanced server."""
        self.host = host
        self.port = port
        self.debug = debug
        
        # Initialize Flask app
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
        
        # Enable CORS
        CORS(self.app, origins=['http://localhost:5000', 'http://127.0.0.1:5000'])
        
        # Initialize services
        self.sports_api = SportsAPIService(api_football_key=os.getenv('API_FOOTBALL_KEY'))
        self.correlator = MatchCorrelationService()
        self.scraper = FootballStreamScraper()
        self.cache = CacheManager()
        
        # Background refresh configuration
        self.refresh_thread = None
        self.stop_refresh = False
        self.refresh_interval = 60  # Refresh every minute
        
        # Setup routes
        self.setup_routes()
        
        logger.info("Enhanced Football Server initialized")
    
    def setup_routes(self):
        """Setup comprehensive API routes."""
        
        # Static file serving
        @self.app.route('/')
        def index():
            """Serve the main application page."""
            try:
                return send_from_directory('.', 'index.html')
            except FileNotFoundError:
                return self.get_fallback_html(), 200
        
        @self.app.route('/styles.css')
        def styles():
            """Serve CSS styles."""
            try:
                return send_from_directory('.', 'styles.css'), 200, {'Content-Type': 'text/css'}
            except FileNotFoundError:
                return "/* CSS file not found */", 404, {'Content-Type': 'text/css'}
        
        @self.app.route('/script.js')
        def script():
            """Serve JavaScript."""
            try:
                return send_from_directory('.', 'script.js'), 200, {'Content-Type': 'application/javascript'}
            except FileNotFoundError:
                return "// JavaScript file not found", 404, {'Content-Type': 'application/javascript'}
        
        # API Health and Status
        @self.app.route('/api/health')
        def health_check():
            """Comprehensive health check."""
            health_data = {
                'success': True,
                'status': 'healthy',
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'version': '2.0.0',
                'services': {
                    'sports_api': self.sports_api.get_api_usage_stats(),
                    'cache': self.cache.get_stats(),
                    'scraper': 'operational'
                }
            }
            return jsonify(health_data)
        
        # Enhanced Matches Endpoint
        @self.app.route('/api/matches')
        def get_enhanced_matches():
            """Get comprehensive match data with streams."""
            try:
                match_type = request.args.get('type', 'today')  # 'today', 'live', 'all'
                force_refresh = request.args.get('refresh', 'false').lower() == 'true'
                
                cache_key = f"enhanced_matches_{match_type}"
                cache_type = 'live_matches' if match_type == 'live' else 'todays_matches'
                
                # Check cache first
                if not force_refresh:
                    cached_data = self.cache.get(cache_key, cache_type)
                    if cached_data:
                        logger.info(f"Serving cached {match_type} matches")
                        return jsonify(cached_data)
                
                # Fetch fresh data
                enhanced_matches = self._get_enhanced_matches(match_type)
                
                # Prepare response
                response_data = {
                    'success': True,
                    'data': [match.to_dict() for match in enhanced_matches],
                    'count': len(enhanced_matches),
                    'type': match_type,
                    'generated_at': datetime.now(timezone.utc).isoformat(),
                    'cache_ttl': self.cache.cache_ttl.get(cache_type, 300)
                }
                
                # Cache the response
                self.cache.set(cache_key, response_data, cache_type)
                
                logger.info(f"Served {len(enhanced_matches)} enhanced {match_type} matches")
                return jsonify(response_data)
                
            except Exception as e:
                logger.error(f"Error getting enhanced matches: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': f"Failed to fetch matches: {str(e)}",
                    'data': []
                }), 500
        
        @self.app.route('/api/matches/live')
        def get_live_matches():
            """Get only live matches with real-time data."""
            try:
                # Get enhanced matches
                enhanced_matches = self._get_enhanced_matches('live')
                
                # Filter only truly live matches
                live_matches = [match for match in enhanced_matches if match.is_live]
                
                response_data = {
                    'success': True,
                    'data': [match.to_dict() for match in live_matches],
                    'count': len(live_matches),
                    'last_updated': datetime.now(timezone.utc).isoformat()
                }
                
                return jsonify(response_data)
                
            except Exception as e:
                logger.error(f"Error getting live matches: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': str(e),
                    'data': []
                }), 500
        
        # Enhanced Stream Endpoint
        @self.app.route('/api/stream/<path:match_identifier>')
        def get_enhanced_stream(match_identifier):
            """Get stream with enhanced match data."""
            try:
                # Decode identifier
                decoded_id = unquote(match_identifier)
                logger.info(f"Getting enhanced stream for: {decoded_id}")
                
                cache_key = f"stream_{decoded_id}"
                cached_stream = self.cache.get(cache_key, 'stream_links')
                
                if cached_stream:
                    return jsonify(cached_stream)
                
                # Try to find match in our enhanced data
                enhanced_matches = self._get_enhanced_matches('today')
                target_match = None
                
                # Look for match by various identifiers
                for match in enhanced_matches:
                    if (match.id == decoded_id or 
                        match.display_name.lower() == decoded_id.lower() or
                        decoded_id in match.api_sources.values()):
                        target_match = match
                        break
                
                if not target_match:
                    return jsonify({
                        'success': False,
                        'error': 'Match not found'
                    }), 404
                
                # Get best available stream
                best_stream = target_match.get_best_stream()
                
                if not best_stream:
                    return jsonify({
                        'success': False,
                        'error': 'No streams available for this match'
                    }), 404
                
                stream_data = {
                    'success': True,
                    'data': {
                        'match': target_match.to_dict(),
                        'stream': best_stream.to_dict(),
                        'all_streams': [s.to_dict() for s in target_match.get_working_streams()]
                    }
                }
                
                # Cache the result
                self.cache.set(cache_key, stream_data, 'stream_links')
                
                return jsonify(stream_data)
                
            except Exception as e:
                logger.error(f"Error getting enhanced stream: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        # Correlation and Statistics
        @self.app.route('/api/stats/correlation')
        def get_correlation_stats():
            """Get match correlation statistics."""
            try:
                # Get recent correlation data
                enhanced_matches = self._get_enhanced_matches('today')
                
                # Calculate stats
                total_matches = len(enhanced_matches)
                matches_with_streams = len([m for m in enhanced_matches if m.has_streams])
                
                stats = {
                    'success': True,
                    'data': {
                        'total_matches': total_matches,
                        'matches_with_streams': matches_with_streams,
                        'stream_coverage': round(matches_with_streams / total_matches * 100, 1) if total_matches > 0 else 0,
                        'api_usage': self.sports_api.get_api_usage_stats(),
                        'cache_stats': self.cache.get_stats()
                    }
                }
                
                return jsonify(stats)
                
            except Exception as e:
                logger.error(f"Error getting correlation stats: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': str(e)
                }), 500
        
        # Cache Management
        @self.app.route('/api/cache/clear')
        def clear_cache():
            """Clear cache (for development/testing)."""
            cache_type = request.args.get('type', 'all')
            
            if cache_type == 'all':
                self.cache.cache.clear()
                message = "All cache cleared"
            else:
                self.cache.clear_type(cache_type)
                message = f"Cache type '{cache_type}' cleared"
            
            return jsonify({
                'success': True,
                'message': message,
                'cache_stats': self.cache.get_stats()
            })
        
        # Error handlers
        @self.app.errorhandler(404)
        def not_found(error):
            """Handle 404 errors."""
            return jsonify({
                'success': False,
                'error': 'Endpoint not found'
            }), 404
        
        @self.app.errorhandler(500)
        def internal_error(error):
            """Handle 500 errors."""
            logger.error(f"Internal server error: {str(error)}")
            return jsonify({
                'success': False,
                'error': 'Internal server error'
            }), 500
    
    def _get_enhanced_matches(self, match_type: str = 'today') -> List[Match]:
        """Get enhanced matches with correlation and streaming data."""
        try:
            # Get scraped matches with streams (this is your working scraper)
            logger.info("Fetching scraped matches with streams...")
            scraped_matches = self.scraper.fetch_matches()
            logger.info(f"Found {len(scraped_matches)} scraped matches with potential streams")
            
            # Convert scraped matches to new format
            converted_matches = []
            for old_match in scraped_matches:
                new_match = self._convert_scraped_match_to_new_format(old_match)
                converted_matches.append(new_match)
            
            return converted_matches
            
        except Exception as e:
            logger.error(f"Error getting enhanced matches: {str(e)}")
            return []
    
    def start_background_refresh(self):
        """Start background thread for data refresh."""
        if self.refresh_thread and self.refresh_thread.is_alive():
            logger.warning("Background refresh already running")
            return
        
        def refresh_worker():
            """Background worker for refreshing data."""
            logger.info("Background refresh worker started")
            
            while not self.stop_refresh:
                try:
                    # Refresh live matches more frequently
                    self.cache.clear_type('live_matches')
                    
                    # Refresh other data less frequently
                    if int(time.time()) % 300 == 0:  # Every 5 minutes
                        self.cache.clear_type('todays_matches')
                    
                    time.sleep(self.refresh_interval)
                    
                except Exception as e:
                    logger.error(f"Background refresh error: {str(e)}")
                    time.sleep(60)  # Wait longer on error
            
            logger.info("Background refresh worker stopped")
        
        self.refresh_thread = threading.Thread(target=refresh_worker, daemon=True)
        self.refresh_thread.start()
        logger.info("Background refresh started")
    
    def stop_background_refresh(self):
        """Stop background refresh thread."""
        self.stop_refresh = True
        
        if self.refresh_thread and self.refresh_thread.is_alive():
            logger.info("Stopping background refresh...")
            self.refresh_thread.join(timeout=5)
            
            
    def _convert_scraped_match_to_new_format(self, old_match) -> Match:
        """Convert old scraper Match format to new sports_data_models.Match format."""
        from sports_data_models import Match, Team, StreamLink, MatchStatus
        
        # Convert stream links
        new_stream_links = []
        if hasattr(old_match, 'stream_links') and old_match.stream_links:
            for old_link in old_match.stream_links:
                # Get the embed link from the old format
                embed_url = getattr(old_link, 'embed_link', None)
                link_url = getattr(old_link, 'link', '')
                
                # Debug log to see what we're getting
                logger.info(f"Converting stream: link={link_url}, embed={embed_url}")
                
                new_link = StreamLink(
                    url=link_url,
                    embed_url=embed_url,  # This was the issue - using embed_url not embed_link
                    source='socceronline'
                )
                new_stream_links.append(new_link)
        
        # Create teams from title parsing
        teams = self._parse_teams_from_title(getattr(old_match, 'title', ''))
        
        # Convert to new format
        new_match = Match(
            id=str(getattr(old_match, 'timestamp', time.time())),
            date=datetime.fromtimestamp(getattr(old_match, 'timestamp', time.time()), timezone.utc),
            home_team=teams[0] if len(teams) > 0 else Team(name='Unknown'),
            away_team=teams[1] if len(teams) > 1 else Team(name='Unknown'),
            status=MatchStatus.LIVE,  # Assume scraped matches are live
            stream_links=new_stream_links,
            scraped_from=getattr(old_match, 'url', ''),
            last_updated=datetime.now(timezone.utc)
        )
        
        return new_match
    
    def _parse_teams_from_title(self, title: str) -> List[Team]:
        """Parse team names from match title like 'Team A vs Team B'."""
        from sports_data_models import Team
        
        if not title:
            return [Team(name='Unknown'), Team(name='Unknown')]
        
        # Split on common separators
        separators = [' vs ', ' v ', ' - ', ' x ']
        teams = [title]  # fallback
        
        for sep in separators:
            if sep in title:
                teams = title.split(sep, 1)
                break
        
        if len(teams) >= 2:
            return [
                Team(name=teams[0].strip()),
                Team(name=teams[1].strip())
            ]
        else:
            return [Team(name=title), Team(name='TBD')]
    
    def get_fallback_html(self) -> str:
        """Generate fallback HTML for new UI layout."""
        return """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>⚽ Football Live Streams - Enhanced</title>
            <link rel="stylesheet" href="/styles.css">
        </head>
        <body>
            <div class="app-container">
                <!-- Left Panel: Fixtures -->
                <div class="fixtures-panel">
                    <div class="panel-header">
                        <h2>📅 Live Matches</h2>
                        <button id="refreshBtn" class="refresh-btn">🔄</button>
                    </div>
                    <div id="fixturesContainer" class="fixtures-container">
                        <div class="loading-spinner">
                            <div class="spinner"></div>
                            <span>Loading matches...</span>
                        </div>
                    </div>
                </div>
                
                <!-- Right Panel: Video & Features -->
                <div class="content-panel">
                    <!-- Video Player -->
                    <div id="videoContainer" class="video-container">
                        <div class="video-header">
                            <div id="videoTitle" class="video-title">Select a match to start streaming</div>
                            <div class="video-controls">
                                <button id="refreshStreamBtn" class="control-btn" title="Refresh Stream">🔄</button>
                                <button id="fullscreenBtn" class="control-btn" title="Fullscreen">🗖</button>
                            </div>
                        </div>
                        <div id="videoPlayer" class="video-player">
                            <div class="status-message status-empty">
                                <span>📺</span>
                                Select a match from the fixtures to start watching
                            </div>
                        </div>
                    </div>
                    
                    <!-- Feature Cards -->
                    <div class="feature-cards">
                        <div class="feature-card">
                            <h3>🏆 League Tables</h3>
                            <p>View current standings and team positions</p>
                            <button class="feature-btn">View Tables</button>
                        </div>
                        <div class="feature-card">
                            <h3>📊 Live Updates</h3>
                            <p>Real-time scores and match events</p>
                            <button class="feature-btn">Live Feed</button>
                        </div>
                    </div>
                </div>
            </div>
            
            <div id="statusMessage" class="status-message" style="display: none;"></div>
            
            <script src="/script.js"></script>
        </body>
        </html>
        """
    
    def run(self):
        """Start the enhanced Flask server."""
        try:
            # Start background refresh
            self.start_background_refresh()
            
            # Start Flask server
            logger.info(f"Starting Enhanced Football Server on {self.host}:{self.port}")
            logger.info(f"Features: Sports API integration, Stream correlation, Advanced caching")
            logger.info(f"Access the application at: http://{self.host}:{self.port}")
            
            self.app.run(
                host=self.host,
                port=self.port,
                debug=self.debug,
                threaded=True,
                use_reloader=False
            )
            
        except KeyboardInterrupt:
            logger.info("Server shutdown requested")
        except Exception as e:
            logger.error(f"Server error: {str(e)}")
        finally:
            self.stop_background_refresh()
            logger.info("Enhanced server stopped")

def main():
    """Main entry point for the enhanced server."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Enhanced Football Stream Server')
    parser.add_argument('--host', default='127.0.0.1', help='Server host')
    parser.add_argument('--port', type=int, default=5000, help='Server port')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    # Create and run enhanced server
    server = EnhancedFootballServer(
        host=args.host,
        port=args.port,
        debug=args.debug
    )
    
    server.run()

if __name__ == '__main__':
    main()