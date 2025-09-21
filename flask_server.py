#!/usr/bin/env python3
"""
Flask Web Server - Football Stream Backend
==========================================

Flask web server that connects the frontend interface with the football scraper module.
Provides REST API endpoints for match data and stream links.

Author: Assistant
Version: 1.0.0
"""

import os
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from urllib.parse import unquote

from flask import Flask, jsonify, request, send_from_directory, render_template_string
from flask_cors import CORS
import threading
import time

# Import the football scraper module
try:
    from football_scraper import FootballStreamScraper, Match
except ImportError:
    print("Error: football_scraper module not found. Please ensure football_scraper.py is in the same directory.")
    exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('flask_server.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class FootballStreamServer:
    """
    Flask web server for the football streaming application.
    
    Provides REST API endpoints and serves static files for the frontend.
    Manages the scraper instance and handles match data caching.
    """
    
    def __init__(self, host='127.0.0.1', port=5000, debug=False):
        """
        Initialize the Flask server.
        
        Args:
            host (str): Server host address
            port (int): Server port number
            debug (bool): Enable debug mode
        """
        self.host = host
        self.port = port
        self.debug = debug
        
        # Initialize Flask app
        self.app = Flask(__name__)
        self.app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
        
        # Enable CORS for frontend-backend communication
        CORS(self.app, origins=['http://localhost:5000', 'http://127.0.0.1:5000'])
        
        # Initialize scraper
        self.scraper = FootballStreamScraper()
        
        # Match data cache
        self.matches_cache = []
        self.cache_timestamp = 0
        self.cache_duration = 300  # 5 minutes
        
        # Background refresh
        self.refresh_thread = None
        self.stop_refresh = False
        
        # Setup routes
        self.setup_routes()
        
        logger.info("Football Stream Server initialized")
    
    def setup_routes(self):
        """Setup Flask routes and API endpoints."""
        
        @self.app.route('/')
        def index():
            """Serve the main application page."""
            try:
                return send_from_directory('.', 'index.html')
            except FileNotFoundError:
                # Fallback: return a basic HTML template if index.html not found
                return self.get_fallback_html(), 200
        
        @self.app.route('/styles.css')
        def styles():
            """Serve the CSS styles."""
            try:
                return send_from_directory('.', 'styles.css'), 200, {'Content-Type': 'text/css'}
            except FileNotFoundError:
                logger.warning("styles.css not found")
                return "/* CSS file not found */", 404, {'Content-Type': 'text/css'}
        
        @self.app.route('/script.js')
        def script():
            """Serve the JavaScript file."""
            try:
                return send_from_directory('.', 'script.js'), 200, {'Content-Type': 'application/javascript'}
            except FileNotFoundError:
                logger.warning("script.js not found")
                return "// JavaScript file not found", 404, {'Content-Type': 'application/javascript'}
        
        @self.app.route('/api/health')
        def health_check():
            """Health check endpoint."""
            return jsonify({
                'success': True,
                'status': 'healthy',
                'timestamp': datetime.now().isoformat(),
                'version': '1.0.0'
            })
        
        @self.app.route('/api/matches')
        def get_matches():
            """
            Get all available football matches.
            
            Returns:
                JSON response with match data
            """
            try:
                matches = self.get_cached_matches()
                
                # Convert matches to JSON-serializable format
                matches_data = []
                for match in matches:
                    match_dict = match.to_dict() if hasattr(match, 'to_dict') else {
                        'title': getattr(match, 'title', 'Unknown Match'),
                        'kick_off_time': getattr(match, 'kick_off_time', 'TBD'),
                        'url': getattr(match, 'url', ''),
                        'stream_links': [
                            {
                                'link': sl.link if hasattr(sl, 'link') else str(sl),
                                'embed_link': getattr(sl, 'embed_link', None)
                            } for sl in getattr(match, 'stream_links', [])
                        ],
                        'timestamp': getattr(match, 'timestamp', time.time())
                    }
                    matches_data.append(match_dict)
                
                logger.info(f"Served {len(matches_data)} matches to client")
                
                return jsonify({
                    'success': True,
                    'data': matches_data,
                    'count': len(matches_data),
                    'cached_at': self.cache_timestamp,
                    'cache_expires_in': max(0, self.cache_timestamp + self.cache_duration - time.time())
                })
                
            except Exception as e:
                logger.error(f"Error getting matches: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': f"Failed to fetch matches: {str(e)}",
                    'data': []
                }), 500
        
        @self.app.route('/api/stream/<path:match_url>')
        def get_stream(match_url):
            """
            Get embed link for a specific match.
            
            Args:
                match_url (str): URL-encoded match URL
                
            Returns:
                JSON response with embed link
            """
            try:
                # Decode the URL
                decoded_url = unquote(match_url)
                logger.info(f"Getting stream for URL: {decoded_url}")
                
                # Find the match in cache first
                matches = self.get_cached_matches()
                target_match = None
                
                for match in matches:
                    if getattr(match, 'url', '') == decoded_url:
                        target_match = match
                        break
                
                if not target_match:
                    logger.warning(f"Match not found in cache: {decoded_url}")
                    return jsonify({
                        'success': False,
                        'error': 'Match not found'
                    }), 404
                
                # Get embed links for the match
                try:
                    embed_links = self.scraper.refresh_embed_link(decoded_url)
                    
                    if not embed_links:
                        logger.warning(f"No embed links found for: {decoded_url}")
                        return jsonify({
                            'success': False,
                            'error': 'No streams available for this match'
                        }), 404
                    
                    # Return the first available embed link
                    embed_link = embed_links[0] if hasattr(embed_links[0], 'embed_link') else embed_links[0]
                    
                    if not embed_link:
                        logger.warning(f"Empty embed link for: {decoded_url}")
                        return jsonify({
                            'success': False,
                            'error': 'Stream link not available'
                        }), 404
                    
                    logger.info(f"Stream found: {embed_link}")
                    
                    return jsonify({
                        'success': True,
                        'data': {
                            'embed_link': embed_link,
                            'match_url': decoded_url,
                            'timestamp': time.time()
                        }
                    })
                    
                except Exception as scraper_error:
                    logger.error(f"Scraper error for {decoded_url}: {str(scraper_error)}")
                    return jsonify({
                        'success': False,
                        'error': f"Failed to get stream: {str(scraper_error)}"
                    }), 500
                
            except Exception as e:
                logger.error(f"Error getting stream for {match_url}: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': f"Server error: {str(e)}"
                }), 500
        
        @self.app.route('/api/refresh')
        def refresh_matches():
            """
            Force refresh of match data.
            
            Returns:
                JSON response confirming refresh
            """
            try:
                logger.info("Manual refresh requested")
                self.refresh_matches_cache(force=True)
                
                return jsonify({
                    'success': True,
                    'message': 'Matches refreshed successfully',
                    'timestamp': self.cache_timestamp
                })
                
            except Exception as e:
                logger.error(f"Error refreshing matches: {str(e)}")
                return jsonify({
                    'success': False,
                    'error': f"Failed to refresh: {str(e)}"
                }), 500
        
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
    
    def get_cached_matches(self) -> List[Match]:
        """
        Get matches from cache or refresh if needed.
        
        Returns:
            List of Match objects
        """
        current_time = time.time()
        
        # Check if cache is expired
        if (current_time - self.cache_timestamp) > self.cache_duration or not self.matches_cache:
            logger.info("Cache expired or empty, refreshing matches")
            self.refresh_matches_cache()
        
        return self.matches_cache
    
    def refresh_matches_cache(self, force=False):
        """
        Refresh the matches cache.
        
        Args:
            force (bool): Force refresh even if cache is not expired
        """
        try:
            current_time = time.time()
            
            if not force and (current_time - self.cache_timestamp) < self.cache_duration:
                logger.debug("Cache still valid, skipping refresh")
                return
            
            logger.info("Refreshing matches cache...")
            matches = self.scraper.fetch_matches(force_refresh=force)
            
            if matches:
                self.matches_cache = matches
                self.cache_timestamp = current_time
                logger.info(f"Cache updated with {len(matches)} matches")
            else:
                logger.warning("No matches found during refresh")
                # Keep existing cache if refresh fails
                
        except Exception as e:
            logger.error(f"Error refreshing cache: {str(e)}")
            # Don't update cache on error
    
    def start_background_refresh(self):
        """Start background thread for periodic match refresh."""
        if self.refresh_thread and self.refresh_thread.is_alive():
            logger.warning("Background refresh already running")
            return
        
        def refresh_worker():
            """Background worker for refreshing matches."""
            logger.info("Background refresh worker started")
            
            while not self.stop_refresh:
                try:
                    time.sleep(60)  # Check every minute
                    
                    if not self.stop_refresh:
                        self.refresh_matches_cache()
                        
                except Exception as e:
                    logger.error(f"Background refresh error: {str(e)}")
                    time.sleep(30)  # Wait before retrying on error
            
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
    
    def get_fallback_html(self) -> str:
        """
        Generate fallback HTML if index.html is not found.
        
        Returns:
            HTML string for the application
        """
        return """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Football Live Streams</title>
            <link rel="stylesheet" href="/styles.css">
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>⚽ Football Live Streams</h1>
                    <p>Watch live football matches from around the world</p>
                </div>
                
                <div class="control-panel">
                    <div class="select-container">
                        <label class="select-label" for="matchSelect">Select Match</label>
                        <div class="select-wrapper">
                            <select id="matchSelect" class="match-select">
                                <option value="">Loading matches...</option>
                            </select>
                            <span class="select-icon">▼</span>
                        </div>
                    </div>
                    
                    <div class="action-buttons">
                        <button id="loadStreamBtn" class="btn btn-primary" disabled>
                            <span>📺</span>
                            Load Stream
                        </button>
                        <button id="refreshBtn" class="btn btn-secondary">
                            <span>🔄</span>
                            Refresh Matches
                        </button>
                    </div>
                </div>
                
                <div id="statusMessage" class="status-message" style="display: none;"></div>
                
                <div id="videoContainer" class="video-container" style="display: none;">
                    <div class="video-header">
                        <div id="videoTitle" class="video-title">Select a match to start streaming</div>
                        <div class="video-controls">
                            <button id="refreshStreamBtn" class="control-btn" title="Refresh Stream">
                                🔄
                            </button>
                            <button id="fullscreenBtn" class="control-btn" title="Fullscreen">
                                🗖
                            </button>
                        </div>
                    </div>
                    <div id="videoPlayer" class="video-player">
                        <div class="status-message status-empty">
                            <span>📺</span>
                            Select a match and click "Load Stream" to start watching
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="shortcuts-hint">
                <strong>Keyboard Shortcuts:</strong>
                <span class="shortcut">F</span> Fullscreen,
                <span class="shortcut">Ctrl+R</span> Refresh,
                <span class="shortcut">Space</span> Load Stream
            </div>
            
            <script src="/script.js"></script>
        </body>
        </html>
        """
    
    def run(self):
        """Start the Flask development server."""
        try:
            # Initial cache population
            logger.info("Populating initial match cache...")
            self.refresh_matches_cache()
            
            # Start background refresh
            self.start_background_refresh()
            
            # Start Flask server
            logger.info(f"Starting Flask server on {self.host}:{self.port}")
            logger.info(f"Access the application at: http://{self.host}:{self.port}")
            
            self.app.run(
                host=self.host,
                port=self.port,
                debug=self.debug,
                threaded=True,
                use_reloader=False  # Disable reloader to prevent background thread issues
            )
            
        except KeyboardInterrupt:
            logger.info("Server shutdown requested")
        except Exception as e:
            logger.error(f"Server error: {str(e)}")
        finally:
            self.stop_background_refresh()
            logger.info("Server stopped")

def main():
    """Main entry point for the server."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Football Stream Server')
    parser.add_argument('--host', default='127.0.0.1', help='Server host (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=5000, help='Server port (default: 5000)')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    args = parser.parse_args()
    
    # Create and run server
    server = FootballStreamServer(
        host=args.host,
        port=args.port,
        debug=args.debug
    )
    
    server.run()

if __name__ == '__main__':
    main()