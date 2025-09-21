/**
 * Football Stream Frontend Logic
 * =============================
 * 
 * Handles all frontend interactions for the football streaming application.
 * Manages API calls, video player functionality, match selection, and UI states.
 * 
 * @author Assistant
 * @version 1.0.0
 */

class FootballStreamApp {
    /**
     * Initialize the football streaming application
     */
    constructor() {
        // API Configuration
        this.apiBaseUrl = '/api';
        this.refreshInterval = 5 * 60 * 1000; // 5 minutes
        
        // Application State
        this.matches = [];
        this.selectedMatch = null;
        this.isLoading = false;
        this.isFullscreen = false;
        this.refreshTimer = null;
        
        // DOM Elements - will be cached on init
        this.elements = {
            matchSelect: null,
            loadStreamBtn: null,
            refreshBtn: null,
            videoContainer: null,
            videoPlayer: null,
            videoTitle: null,
            fullscreenBtn: null,
            refreshStreamBtn: null,
            statusMessage: null
        };
        
        // Event handlers bound to this instance
        this.boundHandlers = {
            handleMatchSelect: this.handleMatchSelect.bind(this),
            handleLoadStream: this.handleLoadStream.bind(this),
            handleRefreshMatches: this.handleRefreshMatches.bind(this),
            handleFullscreen: this.handleFullscreen.bind(this),
            handleRefreshStream: this.handleRefreshStream.bind(this),
            handleKeyboardShortcuts: this.handleKeyboardShortcuts.bind(this),
            handleFullscreenChange: this.handleFullscreenChange.bind(this),
            handleVisibilityChange: this.handleVisibilityChange.bind(this)
        };
        
        // Initialize when DOM is ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => this.init());
        } else {
            this.init();
        }
    }
    
    /**
     * Initialize the application
     */
    async init() {
        try {
            this.cacheElements();
            this.bindEvents();
            this.setupKeyboardShortcuts();
            this.setupFullscreenAPI();
            this.setupVisibilityAPI();
            
            // Initial data load
            await this.loadMatches();
            this.startAutoRefresh();
            
            this.log('Football Stream App initialized successfully');
        } catch (error) {
            this.handleError('Failed to initialize application', error);
        }
    }
    
    /**
     * Cache DOM elements for performance
     */
    cacheElements() {
        const selectors = {
            matchSelect: '#matchSelect',
            loadStreamBtn: '#loadStreamBtn',
            refreshBtn: '#refreshBtn',
            videoContainer: '#videoContainer',
            videoPlayer: '#videoPlayer',
            videoTitle: '#videoTitle',
            fullscreenBtn: '#fullscreenBtn',
            refreshStreamBtn: '#refreshStreamBtn',
            statusMessage: '#statusMessage'
        };
        
        for (const [key, selector] of Object.entries(selectors)) {
            const element = document.querySelector(selector);
            if (!element) {
                console.warn(`Element not found: ${selector}`);
            }
            this.elements[key] = element;
        }
    }
    
    /**
     * Bind event listeners
     */
    bindEvents() {
        // Match selection
        if (this.elements.matchSelect) {
            this.elements.matchSelect.addEventListener('change', this.boundHandlers.handleMatchSelect);
        }
        
        // Button clicks
        if (this.elements.loadStreamBtn) {
            this.elements.loadStreamBtn.addEventListener('click', this.boundHandlers.handleLoadStream);
        }
        
        if (this.elements.refreshBtn) {
            this.elements.refreshBtn.addEventListener('click', this.boundHandlers.handleRefreshMatches);
        }
        
        if (this.elements.fullscreenBtn) {
            this.elements.fullscreenBtn.addEventListener('click', this.boundHandlers.handleFullscreen);
        }
        
        if (this.elements.refreshStreamBtn) {
            this.elements.refreshStreamBtn.addEventListener('click', this.boundHandlers.handleRefreshStream);
        }
        
        // Keyboard shortcuts
        document.addEventListener('keydown', this.boundHandlers.handleKeyboardShortcuts);
        
        // Fullscreen change events
        document.addEventListener('fullscreenchange', this.boundHandlers.handleFullscreenChange);
        document.addEventListener('webkitfullscreenchange', this.boundHandlers.handleFullscreenChange);
        document.addEventListener('mozfullscreenchange', this.boundHandlers.handleFullscreenChange);
        
        // Page visibility change
        document.addEventListener('visibilitychange', this.boundHandlers.handleVisibilityChange);
    }
    
    /**
     * Setup keyboard shortcuts
     */
    setupKeyboardShortcuts() {
        // F = Fullscreen toggle
        // Ctrl+R = Refresh matches
        // Escape = Exit fullscreen
        // Space = Load/Refresh stream
    }
    
    /**
     * Setup fullscreen API compatibility
     */
    setupFullscreenAPI() {
        // Check for fullscreen API support
        this.fullscreenAPI = {
            requestFullscreen: this.elements.videoContainer?.requestFullscreen || 
                             this.elements.videoContainer?.webkitRequestFullscreen || 
                             this.elements.videoContainer?.mozRequestFullScreen,
            exitFullscreen: document.exitFullscreen || 
                          document.webkitExitFullscreen || 
                          document.mozCancelFullScreen,
            fullscreenElement: () => document.fullscreenElement || 
                                   document.webkitFullscreenElement || 
                                   document.mozFullScreenElement
        };
    }
    
    /**
     * Setup page visibility API
     */
    setupVisibilityAPI() {
        this.visibilityAPI = {
            hidden: 'hidden',
            visibilityChange: 'visibilitychange'
        };
        
        if (typeof document.webkitHidden !== 'undefined') {
            this.visibilityAPI.hidden = 'webkitHidden';
            this.visibilityAPI.visibilityChange = 'webkitvisibilitychange';
        } else if (typeof document.mozHidden !== 'undefined') {
            this.visibilityAPI.hidden = 'mozHidden';
            this.visibilityAPI.visibilityChange = 'mozvisibilitychange';
        }
    }
    
    /**
     * Load matches from the API
     */
    async loadMatches() {
        try {
            this.setLoading(true);
            this.showStatus('loading', 'Loading matches...', '⚽');
            
            const response = await this.apiCall('/matches');
            
            if (!response.success) {
                throw new Error(response.error || 'Failed to load matches');
            }
            
            this.matches = response.data || [];
            this.updateMatchSelect();
            
            if (this.matches.length === 0) {
                this.showStatus('empty', 'No live matches available', '📺');
            } else {
                this.hideStatus();
                this.log(`Loaded ${this.matches.length} matches`);
            }
            
        } catch (error) {
            this.handleError('Failed to load matches', error);
            this.showStatus('error', 'Failed to load matches', '❌');
        } finally {
            this.setLoading(false);
        }
    }
    
    /**
     * Update the match selection dropdown
     */
    updateMatchSelect() {
        if (!this.elements.matchSelect) return;
        
        // Clear existing options
        this.elements.matchSelect.innerHTML = '<option value="">Select a match...</option>';
        
        // Add match options
        this.matches.forEach((match, index) => {
            const option = document.createElement('option');
            option.value = index;
            option.textContent = `${match.title} - ${match.kick_off_time}`;
            
            // Add stream status indicator
            const hasStreams = match.stream_links && match.stream_links.length > 0;
            const statusIcon = hasStreams ? '🟢' : '🔴';
            option.textContent = `${statusIcon} ${option.textContent}`;
            
            this.elements.matchSelect.appendChild(option);
        });
        
        // Update button state
        this.updateLoadButtonState();
    }
    
    /**
     * Handle match selection
     */
    handleMatchSelect(event) {
        const selectedIndex = event.target.value;
        
        if (selectedIndex === '') {
            this.selectedMatch = null;
        } else {
            this.selectedMatch = this.matches[parseInt(selectedIndex)];
            this.log('Selected match:', this.selectedMatch.title);
        }
        
        this.updateLoadButtonState();
        this.clearVideoPlayer();
    }
    
    /**
     * Handle stream loading
     */
    async handleLoadStream() {
        if (!this.selectedMatch) {
            this.showStatus('error', 'Please select a match first', '⚠️');
            return;
        }
        
        try {
            this.setLoading(true);
            this.showStatus('loading', 'Loading stream...', '📡');
            
            // Get embed link for the selected match
            const response = await this.apiCall(`/stream/${encodeURIComponent(this.selectedMatch.url)}`);
            
            if (!response.success) {
                throw new Error(response.error || 'Failed to load stream');
            }
            
            const streamData = response.data;
            
            if (!streamData.embed_link) {
                throw new Error('No embed link available for this match');
            }
            
            this.loadVideoStream(streamData.embed_link, this.selectedMatch.title);
            
        } catch (error) {
            this.handleError('Failed to load stream', error);
            this.showStatus('error', 'Failed to load stream', '❌');
        } finally {
            this.setLoading(false);
        }
    }
    
    /**
     * Load video stream in the player
     */
    loadVideoStream(embedUrl, title) {
        if (!this.elements.videoPlayer || !this.elements.videoTitle) return;
        
        // Update video title
        this.elements.videoTitle.textContent = title;
        
        // Create iframe for embed
        const iframe = document.createElement('iframe');
        iframe.src = embedUrl;
        iframe.allowFullscreen = true;
        iframe.style.width = '100%';
        iframe.style.height = '100%';
        iframe.style.border = 'none';
        
        // Set iframe attributes for security and functionality
        iframe.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms allow-popups');
        iframe.setAttribute('referrerpolicy', 'no-referrer-when-downgrade');
        
        // Clear existing content and add iframe
        this.elements.videoPlayer.innerHTML = '';
        this.elements.videoPlayer.appendChild(iframe);
        
        // Show video container
        if (this.elements.videoContainer) {
            this.elements.videoContainer.style.display = 'block';
            this.elements.videoContainer.classList.add('fade-in');
        }
        
        this.hideStatus();
        this.showStatus('success', 'Stream loaded successfully', '✅');
        
        // Auto-hide success message after 3 seconds
        setTimeout(() => {
            this.hideStatus();
        }, 3000);
        
        this.log('Stream loaded:', embedUrl);
    }
    
    /**
     * Handle refresh matches
     */
    async handleRefreshMatches() {
        await this.loadMatches();
    }
    
    /**
     * Handle fullscreen toggle
     */
    handleFullscreen() {
        if (!this.elements.videoContainer) return;
        
        try {
            if (this.isFullscreen) {
                this.exitFullscreen();
            } else {
                this.enterFullscreen();
            }
        } catch (error) {
            this.handleError('Fullscreen operation failed', error);
        }
    }
    
    /**
     * Enter fullscreen mode
     */
    enterFullscreen() {
        if (this.fullscreenAPI.requestFullscreen) {
            this.fullscreenAPI.requestFullscreen.call(this.elements.videoContainer);
        } else {
            // Fallback for browsers without fullscreen API
            this.elements.videoContainer.classList.add('fullscreen');
            this.isFullscreen = true;
            this.updateFullscreenButton();
        }
    }
    
    /**
     * Exit fullscreen mode
     */
    exitFullscreen() {
        if (this.fullscreenAPI.exitFullscreen) {
            this.fullscreenAPI.exitFullscreen.call(document);
        } else {
            // Fallback
            this.elements.videoContainer.classList.remove('fullscreen');
            this.isFullscreen = false;
            this.updateFullscreenButton();
        }
    }
    
    /**
     * Handle fullscreen change events
     */
    handleFullscreenChange() {
        this.isFullscreen = !!this.fullscreenAPI.fullscreenElement();
        this.updateFullscreenButton();
        
        if (this.isFullscreen) {
            this.elements.videoContainer?.classList.add('fullscreen');
        } else {
            this.elements.videoContainer?.classList.remove('fullscreen');
        }
    }
    
    /**
     * Update fullscreen button state
     */
    updateFullscreenButton() {
        if (!this.elements.fullscreenBtn) return;
        
        const icon = this.elements.fullscreenBtn.querySelector('i') || this.elements.fullscreenBtn;
        const text = this.isFullscreen ? 'Exit Fullscreen' : 'Fullscreen';
        
        icon.textContent = this.isFullscreen ? '🗗' : '🗖';
        this.elements.fullscreenBtn.title = text;
    }
    
    /**
     * Handle stream refresh
     */
    handleRefreshStream() {
        if (this.selectedMatch) {
            this.handleLoadStream();
        }
    }
    
    /**
     * Handle keyboard shortcuts
     */
    handleKeyboardShortcuts(event) {
        // Don't interfere with form inputs
        if (event.target.tagName === 'INPUT' || event.target.tagName === 'SELECT') {
            return;
        }
        
        switch (event.key.toLowerCase()) {
            case 'f':
                event.preventDefault();
                this.handleFullscreen();
                break;
                
            case 'r':
                if (event.ctrlKey || event.metaKey) {
                    event.preventDefault();
                    this.handleRefreshMatches();
                }
                break;
                
            case 'escape':
                if (this.isFullscreen) {
                    event.preventDefault();
                    this.exitFullscreen();
                }
                break;
                
            case ' ':
                event.preventDefault();
                if (this.selectedMatch) {
                    this.handleRefreshStream();
                } else {
                    this.elements.loadStreamBtn?.click();
                }
                break;
        }
    }
    
    /**
     * Handle page visibility change
     */
    handleVisibilityChange() {
        if (document[this.visibilityAPI.hidden]) {
            // Page is hidden - pause auto-refresh
            this.stopAutoRefresh();
        } else {
            // Page is visible - resume auto-refresh
            this.startAutoRefresh();
        }
    }
    
    /**
     * Start auto-refresh timer
     */
    startAutoRefresh() {
        this.stopAutoRefresh(); // Clear any existing timer
        
        this.refreshTimer = setInterval(() => {
            if (!this.isLoading) {
                this.loadMatches();
            }
        }, this.refreshInterval);
        
        this.log('Auto-refresh started');
    }
    
    /**
     * Stop auto-refresh timer
     */
    stopAutoRefresh() {
        if (this.refreshTimer) {
            clearInterval(this.refreshTimer);
            this.refreshTimer = null;
        }
    }
    
    /**
     * Clear the video player
     */
    clearVideoPlayer() {
        if (this.elements.videoPlayer) {
            this.elements.videoPlayer.innerHTML = '';
        }
        
        if (this.elements.videoContainer) {
            this.elements.videoContainer.style.display = 'none';
        }
        
        if (this.elements.videoTitle) {
            this.elements.videoTitle.textContent = '';
        }
    }
    
    /**
     * Update load button state
     */
    updateLoadButtonState() {
        if (!this.elements.loadStreamBtn) return;
        
        const hasSelection = this.selectedMatch !== null;
        const hasStreams = hasSelection && 
                          this.selectedMatch.stream_links && 
                          this.selectedMatch.stream_links.length > 0;
        
        this.elements.loadStreamBtn.disabled = !hasStreams || this.isLoading;
        
        if (!hasSelection) {
            this.elements.loadStreamBtn.textContent = 'Select a Match';
        } else if (!hasStreams) {
            this.elements.loadStreamBtn.textContent = 'No Streams Available';
        } else {
            this.elements.loadStreamBtn.textContent = 'Load Stream';
        }
    }
    
    /**
     * Set loading state
     */
    setLoading(loading) {
        this.isLoading = loading;
        
        // Update buttons
        if (this.elements.loadStreamBtn) {
            this.elements.loadStreamBtn.disabled = loading || !this.selectedMatch;
        }
        
        if (this.elements.refreshBtn) {
            this.elements.refreshBtn.disabled = loading;
        }
        
        // Update button text with loading state
        this.updateLoadButtonState();
    }
    
    /**
     * Show status message
     */
    showStatus(type, message, icon = '') {
        if (!this.elements.statusMessage) return;
        
        this.elements.statusMessage.innerHTML = `
            <span class="status-icon">${icon}</span>
            <span class="status-text">${message}</span>
            ${type === 'loading' ? '<div class="spinner"></div>' : ''}
        `;
        
        this.elements.statusMessage.className = `status-message status-${type}`;
        this.elements.statusMessage.style.display = 'flex';
    }
    
    /**
     * Hide status message
     */
    hideStatus() {
        if (this.elements.statusMessage) {
            this.elements.statusMessage.style.display = 'none';
        }
    }
    
    /**
     * Make API calls
     */
    async apiCall(endpoint, options = {}) {
        const url = `${this.apiBaseUrl}${endpoint}`;
        
        const defaultOptions = {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json',
            },
            ...options
        };
        
        try {
            const response = await fetch(url, defaultOptions);
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            return data;
            
        } catch (error) {
            this.log('API call failed:', error);
            throw error;
        }
    }
    
    /**
     * Handle errors
     */
    handleError(message, error) {
        console.error(message, error);
        
        // Show user-friendly error message
        const userMessage = this.getUserFriendlyError(error);
        this.showStatus('error', userMessage, '❌');
    }
    
    /**
     * Get user-friendly error message
     */
    getUserFriendlyError(error) {
        if (error.message.includes('NetworkError') || error.message.includes('fetch')) {
            return 'Network connection failed. Please check your internet connection.';
        }
        
        if (error.message.includes('404')) {
            return 'Service not available. Please try again later.';
        }
        
        if (error.message.includes('500')) {
            return 'Server error. Please try again later.';
        }
        
        if (error.message.includes('timeout')) {
            return 'Request timed out. Please try again.';
        }
        
        return error.message || 'An unexpected error occurred.';
    }
    
    /**
     * Logging helper
     */
    log(...args) {
        console.log('[FootballStreamApp]', ...args);
    }
    
    /**
     * Cleanup when page unloads
     */
    destroy() {
        this.stopAutoRefresh();
        
        // Remove event listeners
        document.removeEventListener('keydown', this.boundHandlers.handleKeyboardShortcuts);
        document.removeEventListener('fullscreenchange', this.boundHandlers.handleFullscreenChange);
        document.removeEventListener('webkitfullscreenchange', this.boundHandlers.handleFullscreenChange);
        document.removeEventListener('mozfullscreenchange', this.boundHandlers.handleFullscreenChange);
        document.removeEventListener('visibilitychange', this.boundHandlers.handleVisibilityChange);
        
        this.log('Application destroyed');
    }
}

// Initialize the application
const footballApp = new FootballStreamApp();

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    footballApp.destroy();
});

// Export for potential use in other scripts
window.FootballStreamApp = FootballStreamApp;