#!/usr/bin/env python3
"""
Football Stream Application Integration Script
=============================================

Complete orchestration script for the football streaming application.
Handles dependency checking, installation, validation, and server startup.

Author: Assistant
Version: 1.0.0
"""

import os
import sys
import subprocess
import logging
import argparse
import time
import signal
import threading
import webbrowser
from pathlib import Path
from typing import List, Dict, Optional, Any
import json

# Standard library imports
import importlib.util
import importlib.metadata
import platform

class ApplicationIntegrator:
    """
    Main class for integrating and running the football streaming application.
    
    Handles all aspects of application deployment, validation, and execution.
    """
    
    def __init__(self):
        """Initialize the application integrator."""
        self.app_name = "Football Stream Application"
        self.version = "1.0.0"
        self.required_files = [
            'football_scraper.py',
            'flask_server.py',
            'index.html',
            'styles.css',
            'script.js'
        ]
        self.required_packages = [
            'requests',
            'beautifulsoup4',
            'flask',
            'flask-cors'
        ]
        self.optional_packages = [
            'lxml'  # Better BeautifulSoup parser
        ]
        
        # Runtime state
        self.server_process = None
        self.server_thread = None
        self.shutdown_event = threading.Event()
        
        # Configuration
        self.config = {
            'host': '127.0.0.1',
            'port': 5000,
            'debug': False,
            'auto_browser': True,
            'browser_delay': 3,
            'log_level': 'INFO'
        }
        
        # Setup logging
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Setup signal handlers
        self.setup_signal_handlers()
    
    def setup_logging(self):
        """Configure application logging."""
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        # Create logs directory
        os.makedirs('logs', exist_ok=True)
        
        # Configure logging with UTF-8 encoding for Windows compatibility
        logging.basicConfig(
            level=getattr(logging, self.config.get('log_level', 'INFO')),
            format=log_format,
            handlers=[
                logging.FileHandler('logs/integration.log', encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        # Set console encoding to UTF-8 for Windows
        if platform.system() == 'Windows':
            try:
                os.system('chcp 65001 >nul 2>&1')  # Set console to UTF-8
            except:
                pass
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown."""
        def signal_handler(signum, frame):
            self.logger.info(f"Received signal {signum}, initiating shutdown...")
            self.shutdown()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Windows compatibility
        if platform.system() == 'Windows':
            signal.signal(signal.SIGBREAK, signal_handler)
    
    def print_banner(self):
        """Print application banner."""
        banner = f"""
+=================================================================+
|                                                                 |
|  >> {self.app_name:<50} |
|     Version: {self.version:<44} |
|                                                                 |
|  [*] Complete Python Football Streaming Solution               |
|     • Live Match Scraping                                      |
|     • Modern Web Interface                                     |
|     • Real-time Stream Integration                             |
|                                                                 |
+=================================================================+
        """
        print(banner)
    
    def check_python_version(self) -> bool:
        """
        Check if Python version meets requirements.
        
        Returns:
            True if version is compatible
        """
        required_version = (3, 7)
        current_version = sys.version_info[:2]
        
        if current_version >= required_version:
            self.logger.info(f"[OK] Python {'.'.join(map(str, current_version))} is compatible")
            return True
        else:
            self.logger.error(f"[ERROR] Python {'.'.join(map(str, required_version))}+ required, found {'.'.join(map(str, current_version))}")
            return False
    
    def check_required_files(self) -> bool:
        """
        Check if all required files are present.
        
        Returns:
            True if all files exist
        """
        missing_files = []
        
        for file_path in self.required_files:
            if not Path(file_path).exists():
                missing_files.append(file_path)
        
        if missing_files:
            self.logger.error(f"[ERROR] Missing required files: {', '.join(missing_files)}")
            return False
        else:
            self.logger.info(f"[OK] All {len(self.required_files)} required files found")
            return True
    
    def check_dependencies(self) -> bool:
        """
        Check if all required Python packages are installed.
        
        Returns:
            True if all packages are available
        """
        missing_packages = []
        
        for package in self.required_packages:
            try:
                importlib.metadata.version(package)
                self.logger.debug(f"[OK] {package} is installed")
            except importlib.metadata.PackageNotFoundError:
                missing_packages.append(package)
        
        if missing_packages:
            self.logger.warning(f"[WARNING] Missing packages: {', '.join(missing_packages)}")
            return False
        else:
            self.logger.info(f"[OK] All {len(self.required_packages)} required packages are installed")
            return True
    
    def install_dependencies(self, packages: List[str]) -> bool:
        """
        Install missing Python packages.
        
        Args:
            packages: List of package names to install
            
        Returns:
            True if installation successful
        """
        self.logger.info(f"[INSTALL] Installing packages: {', '.join(packages)}")
        
        try:
            # Use pip to install packages
            cmd = [sys.executable, '-m', 'pip', 'install'] + packages
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            
            if result.returncode == 0:
                self.logger.info("[OK] Package installation completed successfully")
                return True
            else:
                self.logger.error(f"[ERROR] Package installation failed: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            self.logger.error("[ERROR] Package installation timed out")
            return False
        except Exception as e:
            self.logger.error(f"[ERROR] Package installation error: {str(e)}")
            return False
    
    def validate_modules(self) -> bool:
        """
        Validate that all Python modules can be imported.
        
        Returns:
            True if all modules are importable
        """
        modules_to_test = [
            ('football_scraper', 'FootballStreamScraper'),
            ('flask_server', 'FootballStreamServer')
        ]
        
        for module_name, class_name in modules_to_test:
            try:
                spec = importlib.util.spec_from_file_location(module_name, f"{module_name}.py")
                if spec is None or spec.loader is None:
                    self.logger.error(f"[ERROR] Cannot load module: {module_name}")
                    return False
                
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                if hasattr(module, class_name):
                    self.logger.debug(f"[OK] {module_name}.{class_name} validated")
                else:
                    self.logger.error(f"[ERROR] Class {class_name} not found in {module_name}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"[ERROR] Failed to validate {module_name}: {str(e)}")
                return False
        
        self.logger.info("[OK] All modules validated successfully")
        return True
    
    def validate_frontend_files(self) -> bool:
        """
        Validate frontend files have proper content.
        
        Returns:
            True if frontend files are valid
        """
        validations = {
            'index.html': ['<title>', '<div class="container">', 'script.js'],
            'styles.css': [':root', '.container', '.video-player'],
            'script.js': ['class FootballStreamApp', 'loadMatches', 'handleLoadStream']
        }
        
        for file_path, required_content in validations.items():
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                missing_content = [item for item in required_content if item not in content]
                
                if missing_content:
                    self.logger.error(f"[ERROR] {file_path} missing content: {', '.join(missing_content)}")
                    return False
                else:
                    self.logger.debug(f"[OK] {file_path} content validated")
                    
            except Exception as e:
                self.logger.error(f"[ERROR] Error validating {file_path}: {str(e)}")
                return False
        
        self.logger.info("[OK] Frontend files validated successfully")
        return True
    
    def start_server(self) -> bool:
        """
        Start the Flask server in a separate thread.
        
        Returns:
            True if server started successfully
        """
        try:
            # Import the server module
            spec = importlib.util.spec_from_file_location("flask_server", "flask_server.py")
            if spec is None or spec.loader is None:
                self.logger.error("[ERROR] Cannot load flask_server module")
                return False
            
            flask_server_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(flask_server_module)
            
            # Create server instance
            server = flask_server_module.FootballStreamServer(
                host=self.config['host'],
                port=self.config['port'],
                debug=self.config['debug']
            )
            
            # Start server in thread
            def run_server():
                try:
                    self.logger.info(f"[START] Starting Flask server on {self.config['host']}:{self.config['port']}")
                    server.run()
                except Exception as e:
                    if not self.shutdown_event.is_set():
                        self.logger.error(f"[ERROR] Server error: {str(e)}")
            
            self.server_thread = threading.Thread(target=run_server, daemon=True)
            self.server_thread.start()
            
            # Wait for server to start
            time.sleep(2)
            
            # Test server health
            if self.test_server_health():
                self.logger.info("[OK] Server started successfully")
                return True
            else:
                self.logger.error("[ERROR] Server health check failed")
                return False
                
        except Exception as e:
            self.logger.error(f"[ERROR] Failed to start server: {str(e)}")
            return False
    
    def test_server_health(self) -> bool:
        """
        Test if the server is responding.
        
        Returns:
            True if server is healthy
        """
        try:
            import requests
            
            url = f"http://{self.config['host']}:{self.config['port']}/api/health"
            response = requests.get(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and data.get('status') == 'healthy':
                    return True
            
            return False
            
        except Exception:
            return False
    
    def open_browser(self):
        """Open the application in the default web browser."""
        if not self.config['auto_browser']:
            return
        
        def delayed_browser_open():
            time.sleep(self.config['browser_delay'])
            
            if not self.shutdown_event.is_set():
                url = f"http://{self.config['host']}:{self.config['port']}"
                self.logger.info(f"[BROWSER] Opening browser: {url}")
                
                try:
                    webbrowser.open(url)
                except Exception as e:
                    self.logger.warning(f"[WARNING] Could not open browser: {str(e)}")
        
        browser_thread = threading.Thread(target=delayed_browser_open, daemon=True)
        browser_thread.start()
    
    def monitor_application(self):
        """Monitor the running application."""
        self.logger.info("[MONITOR] Application monitoring started")
        
        try:
            while not self.shutdown_event.is_set():
                # Check server health every 30 seconds
                if self.test_server_health():
                    self.logger.debug("[OK] Server health check passed")
                else:
                    self.logger.warning("[WARNING] Server health check failed")
                
                # Wait for shutdown or timeout
                if self.shutdown_event.wait(timeout=30):
                    break
                    
        except KeyboardInterrupt:
            self.logger.info("[STOP] Monitoring interrupted")
    
    def shutdown(self):
        """Gracefully shutdown the application."""
        self.logger.info("[SHUTDOWN] Initiating application shutdown...")
        
        # Signal shutdown
        self.shutdown_event.set()
        
        # Wait for server thread to finish
        if self.server_thread and self.server_thread.is_alive():
            self.logger.info("[WAIT] Waiting for server to stop...")
            self.server_thread.join(timeout=10)
        
        self.logger.info("[OK] Application shutdown complete")
    
    def run_preflight_checks(self, auto_install: bool = False) -> bool:
        """
        Run all preflight validation checks.
        
        Args:
            auto_install: Whether to auto-install missing packages
            
        Returns:
            True if all checks pass
        """
        self.logger.info("[CHECK] Running preflight checks...")
        
        checks = [
            ("Python Version", self.check_python_version),
            ("Required Files", self.check_required_files),
            ("Frontend Validation", self.validate_frontend_files),
            ("Module Validation", self.validate_modules)
        ]
        
        # Check dependencies
        deps_ok = self.check_dependencies()
        if not deps_ok and auto_install:
            # Get missing packages
            missing = []
            for package in self.required_packages:
                try:
                    importlib.metadata.version(package)
                except importlib.metadata.PackageNotFoundError:
                    missing.append(package)
            
            if missing and self.install_dependencies(missing):
                deps_ok = self.check_dependencies()
        
        checks.insert(-1, ("Dependencies", lambda: deps_ok))
        
        # Run all checks
        all_passed = True
        for check_name, check_func in checks:
            try:
                if check_func():
                    self.logger.info(f"[OK] {check_name}: PASSED")
                else:
                    self.logger.error(f"[ERROR] {check_name}: FAILED")
                    all_passed = False
            except Exception as e:
                self.logger.error(f"[ERROR] {check_name}: ERROR - {str(e)}")
                all_passed = False
        
        if all_passed:
            self.logger.info("[SUCCESS] All preflight checks passed!")
        else:
            self.logger.error("[FAILED] Some preflight checks failed!")
        
        return all_passed
    
    def run(self, args: argparse.Namespace) -> int:
        """
        Main application entry point.
        
        Args:
            args: Parsed command line arguments
            
        Returns:
            Exit code (0 for success, 1 for failure)
        """
        try:
            # Update configuration from args
            self.config.update({
                'host': args.host,
                'port': args.port,
                'debug': args.debug,
                'auto_browser': not args.no_browser,
                'browser_delay': args.browser_delay,
                'log_level': args.log_level.upper()
            })
            
            # Setup logging with new level
            logging.getLogger().setLevel(getattr(logging, self.config['log_level']))
            
            # Print banner
            self.print_banner()
            
            # Run preflight checks
            if not self.run_preflight_checks(auto_install=args.auto_install):
                self.logger.error("[FAILED] Preflight checks failed. Cannot start application.")
                return 1
            
            # Start server
            if not self.start_server():
                self.logger.error("[FAILED] Failed to start server. Exiting.")
                return 1
            
            # Open browser
            self.open_browser()
            
            # Print success message
            self.logger.info("=" * 60)
            self.logger.info(f"[SUCCESS] {self.app_name} started successfully!")
            self.logger.info(f"[URL] Access URL: http://{self.config['host']}:{self.config['port']}")
            self.logger.info(f"[API] API Health: http://{self.config['host']}:{self.config['port']}/api/health")
            self.logger.info("[INFO] Press Ctrl+C to stop the application")
            self.logger.info("=" * 60)
            
            # Start monitoring (this will block until shutdown)
            if not args.no_monitor:
                self.monitor_application()
            else:
                # Just wait for shutdown signal
                while not self.shutdown_event.is_set():
                    time.sleep(1)
            
            return 0
            
        except KeyboardInterrupt:
            self.logger.info("[STOP] Application interrupted by user")
            return 0
        except Exception as e:
            self.logger.error(f"[FAILED] Application error: {str(e)}")
            return 1
        finally:
            self.shutdown()

def main():
    """Main entry point with argument parsing."""
    parser = argparse.ArgumentParser(
        description="Football Stream Application Integration Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python integration.py                    # Basic usage
  python integration.py --port 8080       # Custom port
  python integration.py --debug           # Debug mode
  python integration.py --auto-install    # Auto-install missing packages
  python integration.py --no-browser      # Don't open browser
        """
    )
    
    # Server configuration
    parser.add_argument('--host', default='127.0.0.1', 
                       help='Server host address (default: 127.0.0.1)')
    parser.add_argument('--port', type=int, default=5000,
                       help='Server port number (default: 5000)')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug mode')
    
    # Browser options
    parser.add_argument('--no-browser', action='store_true',
                       help='Do not open browser automatically')
    parser.add_argument('--browser-delay', type=int, default=3,
                       help='Delay before opening browser (seconds, default: 3)')
    
    # Installation options
    parser.add_argument('--auto-install', action='store_true',
                       help='Automatically install missing packages')
    
    # Monitoring options
    parser.add_argument('--no-monitor', action='store_true',
                       help='Disable application monitoring')
    
    # Logging options
    parser.add_argument('--log-level', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       default='INFO', help='Logging level (default: INFO)')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Create and run integrator
    integrator = ApplicationIntegrator()
    exit_code = integrator.run(args)
    
    sys.exit(exit_code)

if __name__ == '__main__':
    main()