/**
 * Modern Football Streaming App - JavaScript
 * ==========================================
 * Handles API integration, UI interactions, and stream management
 */

class FootballStreamingApp {
  constructor() {
    this.apiBaseUrl = "";
    this.matches = [];
    this.filteredMatches = [];
    this.currentMatch = null;
    this.currentView = "live";
    this.favorites = this.loadFavorites();
    this.refreshInterval = null;

    this.init();
  }

  /**
   * Initialize the application
   */
  async init() {
    // Debug: Check if required DOM elements exist
    console.log("Checking DOM elements...");
    const requiredElements = [
      "videoPlayer",
      "videoContainer",
      "videoPlaceholder",
      "streamError",
      "fixturesList",
      "loadingState",
    ];

    const missingElements = requiredElements.filter(
      (id) => !document.getElementById(id)
    );
    if (missingElements.length > 0) {
      console.error("Missing DOM elements:", missingElements);
      alert(
        "Error: Some required HTML elements are missing. Please make sure you're using the latest HTML file."
      );
      return;
    }

    this.bindEvents();
    this.initializeTheme();
    this.showLoading();

    try {
      await this.loadMatches();
      this.startAutoRefresh();
    } catch (error) {
      this.showError("Failed to load matches. Please refresh the page.");
      console.error("Initialization error:", error);
    }
  }

  /**
   * Bind all event listeners
   */
  bindEvents() {
    // Navigation buttons
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        const view = e.currentTarget.dataset.view;
        this.switchView(view);
      });
    });

    // Header controls
    document.getElementById("refreshAllBtn")?.addEventListener("click", () => {
      this.handleRefreshAll();
    });

    document.getElementById("themeToggle")?.addEventListener("click", () => {
      this.toggleTheme();
    });

    // Video controls
    document
      .getElementById("refreshStreamBtn")
      ?.addEventListener("click", () => {
        this.refreshCurrentStream();
      });

    document.getElementById("favoriteBtn")?.addEventListener("click", () => {
      this.toggleFavorite();
    });

    document.getElementById("fullscreenBtn")?.addEventListener("click", () => {
      this.toggleFullscreen();
    });

    document.getElementById("retryStreamBtn")?.addEventListener("click", () => {
      this.retryStream();
    });

    // Filters
    document.getElementById("leagueFilter")?.addEventListener("change", (e) => {
      this.filterMatches(e.target.value);
    });

    // Quality selector
    document
      .getElementById("qualitySelect")
      ?.addEventListener("change", (e) => {
        this.changeStreamQuality(e.target.value);
      });

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      this.handleKeyboard(e);
    });

    // Fullscreen change events
    document.addEventListener("fullscreenchange", () => {
      this.updateFullscreenButton();
    });
  }

  /**
   * Load matches from the API
   */
  async loadMatches() {
    try {
      this.showLoading();

      const endpoint =
        this.currentView === "live" ? "/api/matches/live" : "/api/matches";
      const response = await fetch(`${this.apiBaseUrl}${endpoint}`);

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();

      if (data.success && Array.isArray(data.data)) {
        this.matches = data.data;
        this.applyCurrentFilters();
        this.renderMatches();
        this.updateMatchCount();
        this.hideLoading();

        this.showToast(
          "success",
          "Matches Updated",
          `Loaded ${this.matches.length} matches`
        );
      } else {
        throw new Error("Invalid response format");
      }
    } catch (error) {
      this.hideLoading();
      this.showError("Failed to load matches. Please try again.");
      console.error("Error loading matches:", error);
    }
  }

  /**
   * Switch between different views (live, today, favorites)
   */
  switchView(view) {
    this.currentView = view;

    // Update navigation buttons
    document.querySelectorAll(".nav-btn").forEach((btn) => {
      btn.classList.remove("active");
    });
    document.querySelector(`[data-view="${view}"]`)?.classList.add("active");

    // Update sidebar title
    const titles = {
      live: "Live Matches",
      today: "Today's Games",
      favorites: "Favorites",
    };
    document.getElementById("sidebarTitle").textContent =
      titles[view] || "Matches";

    if (view === "favorites") {
      this.showFavorites();
    } else {
      this.loadMatches();
    }
  }

  /**
   * Filter matches by league
   */
  filterMatches(leagueFilter = "") {
    if (!leagueFilter) {
      this.filteredMatches = [...this.matches];
    } else {
      this.filteredMatches = this.matches.filter((match) => {
        const url = match.scraped_from || "";
        return url.includes(leagueFilter);
      });
    }

    this.renderMatches();
    this.updateMatchCount();
  }

  /**
   * Apply current filters
   */
  applyCurrentFilters() {
    const leagueFilter = document.getElementById("leagueFilter")?.value || "";
    this.filterMatches(leagueFilter);
  }

  /**
   * Render matches in the sidebar
   */
  renderMatches() {
    const container = document.getElementById("fixturesList");
    const matchesToShow =
      this.currentView === "favorites"
        ? this.filteredMatches.filter((m) => this.favorites.includes(m.id))
        : this.filteredMatches;

    if (matchesToShow.length === 0) {
      this.showEmptyState();
      return;
    }

    container.innerHTML = "";
    container.style.display = "block";
    document.getElementById("emptyState").style.display = "none";

    // Separate Sky Sports News from other matches
    const skyNewsMatch = matchesToShow.find(
      (m) => m.display_name && m.display_name.includes("Sky Sports News")
    );
    const regularMatches = matchesToShow.filter(
      (m) => !m.display_name || !m.display_name.includes("Sky Sports News")
    );

    // Add Sky Sports News as sticky item first
    if (skyNewsMatch) {
      const skyNewsCard = this.createSkyNewsCard(skyNewsMatch);
      container.appendChild(skyNewsCard);
    }

    // Add regular matches
    regularMatches.forEach((match) => {
      const matchCard = this.createMatchCard(match);
      container.appendChild(matchCard);
    });
  }

  /**
   * Create a Sky Sports News card (special sticky format)
   */
  createSkyNewsCard(match) {
    const card = document.createElement("div");
    card.className = "match-card sky-news-card live";
    card.dataset.matchId = match.id;

    const hasStreams =
      match.has_streams &&
      match.stream_links &&
      match.stream_links.length > 0 &&
      match.stream_links[0].embed_url;

    card.innerHTML = `
            <div class="sky-news-header">
                <div class="sky-news-logo">📺</div>
                <div class="sky-news-info">
                    <h3 class="sky-news-title">Sky Sports News</h3>
                    <p class="sky-news-description">24/7 Live Sports Coverage</p>
                </div>
                <div class="live-badge">LIVE</div>
            </div>
            <div class="stream-indicator ${
              hasStreams ? "available" : "unavailable"
            }">
                <span class="stream-dot"></span>
                ${hasStreams ? "Stream Available" : "No Stream"}
            </div>
        `;

    card.addEventListener("click", () => {
      this.selectMatch(match, card);
    });

    return card;
  }

  /**
   * Create a match card element
   */
  createMatchCard(match) {
    const card = document.createElement("div");
    card.className = `match-card ${match.is_live ? "live" : ""}`;
    card.dataset.matchId = match.id;

    const hasStreams =
      match.has_streams &&
      match.stream_links &&
      match.stream_links.length > 0 &&
      match.stream_links[0].embed_url;

    const league = this.extractLeagueFromUrl(match.scraped_from || "");
    const time = match.kickoff_time || "TBD";

    card.innerHTML = `
            <div class="match-header">
                <span class="match-time">${time}</span>
                <span class="match-status ${match.status}">${
      match.status
    }</span>
            </div>
            <div class="match-teams">
                <span class="team-name home">${
                  match.home_team?.name || "Unknown"
                }</span>
                <span class="match-vs">vs</span>
                <span class="team-name away">${
                  match.away_team?.name || "Unknown"
                }</span>
            </div>
            <div class="match-footer">
                <span class="match-league">${league}</span>
                <div class="stream-indicator ${
                  hasStreams ? "available" : "unavailable"
                }">
                    <span class="stream-dot"></span>
                    ${hasStreams ? "Stream Available" : "No Stream"}
                </div>
            </div>
        `;

    card.addEventListener("click", () => {
      this.selectMatch(match, card);
    });

    return card;
  }

  /**
   * Select and load a match stream
   */
  async selectMatch(match, cardElement) {
    console.log("Selecting match:", match); // Debug log

    // Update active card
    document.querySelectorAll(".match-card").forEach((card) => {
      card.classList.remove("active");
    });
    cardElement?.classList.add("active");

    this.currentMatch = match;

    // Update video header
    this.updateVideoHeader(match);

    // Show video controls
    this.showVideoControls();

    // Check if stream is available
    const hasStreams =
      match.has_streams &&
      match.stream_links &&
      match.stream_links.length > 0 &&
      match.stream_links[0].embed_url;

    console.log("Stream check:", {
      hasStreams,
      streamLinks: match.stream_links,
    }); // Debug log

    if (hasStreams) {
      const embedUrl = match.stream_links[0].embed_url;
      console.log("Loading stream URL:", embedUrl); // Debug log
      await this.loadStream(embedUrl);
    } else {
      this.showStreamError("No stream available for this match");
    }
  }

  /**
   * Load stream in the video player
   */
  async loadStream(embedUrl) {
    try {
      console.log("Loading stream:", embedUrl); // Debug log

      // Debug: Check DOM state right before loading
      console.log("DOM check before loading:");
      console.log("videoContainer:", document.getElementById("videoContainer"));
      console.log("videoPlayer:", document.getElementById("videoPlayer"));
      console.log(
        "videoPlaceholder:",
        document.getElementById("videoPlaceholder")
      );
      console.log("streamError:", document.getElementById("streamError"));

      this.showVideoLoading();

      // Validate URL
      if (!embedUrl || !embedUrl.startsWith("http")) {
        throw new Error("Invalid stream URL: " + embedUrl);
      }

      // Find video player element with more debugging
      const videoPlayer = document.getElementById("videoPlayer");
      console.log("videoPlayer after getElementById:", videoPlayer);

      if (!videoPlayer) {
        console.error("videoPlayer element not found!");
        console.log(
          "All elements with video in id:",
          Array.from(document.querySelectorAll('[id*="video"]')).map((el) => ({
            id: el.id,
            element: el,
          }))
        );
        this.showStreamError("Video player not found");
        return;
      }

      // Clear any existing content
      videoPlayer.innerHTML = "";

      // Create iframe
      const iframe = document.createElement("iframe");
      iframe.src = embedUrl;
      iframe.allowFullscreen = true;
      iframe.allow = "autoplay; fullscreen; encrypted-media";
      iframe.style.width = "100%";
      iframe.style.height = "100%";
      iframe.style.border = "none";
      iframe.style.overflow = "hidden";
      // Remove restrictive sandbox to allow stream functionality
      // iframe.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-forms allow-popups');

      console.log("About to append iframe to videoPlayer");

      // Add iframe to player
      videoPlayer.appendChild(iframe);

      // Handle iframe events
      let loadTimeout;

      iframe.onload = () => {
        console.log("Iframe loaded successfully"); // Debug log
        clearTimeout(loadTimeout);
        this.hideVideoLoading();
        this.showVideoPlayer();
        this.showToast("success", "Stream Loaded", "Stream is ready to watch");
      };

      iframe.onerror = (error) => {
        console.error("Iframe error:", error); // Debug log
        clearTimeout(loadTimeout);
        this.showStreamError("Failed to load stream");
      };

      // Timeout fallback - show player after 3 seconds regardless
      loadTimeout = setTimeout(() => {
        console.log("Iframe load timeout, showing player anyway"); // Debug log
        this.hideVideoLoading();
        this.showVideoPlayer();
      }, 3000);
    } catch (error) {
      console.error("Stream loading error:", error); // Debug log
      this.showStreamError("Failed to load stream: " + error.message);
    }
  }

  /**
   * Update video header with match information
   */
  updateVideoHeader(match) {
    const title = `${match.home_team?.name || "Unknown"} vs ${
      match.away_team?.name || "Unknown"
    }`;
    const league = this.extractLeagueFromUrl(match.scraped_from || "");

    document.getElementById("videoTitle").textContent = title;

    const matchDetails = document.getElementById("matchDetails");
    const matchTime = document.getElementById("matchTime");
    const matchStatus = document.getElementById("matchStatus");
    const matchLeague = document.getElementById("matchLeague");

    if (matchTime) matchTime.textContent = match.kickoff_time || "TBD";
    if (matchStatus) matchStatus.textContent = match.status || "Unknown";
    if (matchLeague) matchLeague.textContent = league;

    matchDetails.style.display = "flex";
  }

  /**
   * Show/hide video controls
   */
  showVideoControls() {
    document.getElementById("refreshStreamBtn").style.display = "flex";
    document.getElementById("favoriteBtn").style.display = "flex";
    document.getElementById("fullscreenBtn").style.display = "flex";

    // Update favorite button state
    this.updateFavoriteButton();
  }

  /**
   * Show video loading state
   */
  showVideoLoading() {
    const videoPlaceholder = document.getElementById("videoPlaceholder");
    const videoPlayer = document.getElementById("videoPlayer");
    const streamError = document.getElementById("streamError");

    // Hide existing elements
    if (videoPlaceholder) videoPlaceholder.style.display = "none";
    if (videoPlayer) videoPlayer.style.display = "none";
    if (streamError) streamError.style.display = "none";

    // Show loading state in the video container without destroying other elements
    const container = document.getElementById("videoContainer");
    if (container) {
      // Remove any existing loading state first
      const existingLoading = container.querySelector(".loading-overlay");
      if (existingLoading) {
        existingLoading.remove();
      }

      // Create loading overlay
      const loadingOverlay = document.createElement("div");
      loadingOverlay.className = "loading-overlay";
      loadingOverlay.style.cssText = `
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: var(--bg-secondary);
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                z-index: 10;
            `;

      loadingOverlay.innerHTML = `
                <div class="loading-spinner">
                    <div class="spinner"></div>
                </div>
                <p class="loading-text" style="margin-top: 1rem; color: var(--text-secondary);">Loading stream...</p>
            `;

      container.appendChild(loadingOverlay);
    }
  }

  /**
   * Hide video loading and show player
   */
  hideVideoLoading() {
    // Remove loading overlay
    const container = document.getElementById("videoContainer");
    if (container) {
      const loadingOverlay = container.querySelector(".loading-overlay");
      if (loadingOverlay) {
        loadingOverlay.remove();
      }
    }
  }

  /**
   * Show video player
   */
  showVideoPlayer() {
    document.getElementById("videoPlaceholder").style.display = "none";
    document.getElementById("streamError").style.display = "none";
    document.getElementById("videoPlayer").style.display = "block";
    document.getElementById("qualitySelector").style.display = "flex";
  }

  /**
   * Show stream error
   */
  showStreamError(message) {
    this.hideVideoLoading();

    const videoPlaceholder = document.getElementById("videoPlaceholder");
    const videoPlayer = document.getElementById("videoPlayer");
    const streamError = document.getElementById("streamError");
    const qualitySelector = document.getElementById("qualitySelector");

    // Hide other elements
    if (videoPlaceholder) videoPlaceholder.style.display = "none";
    if (videoPlayer) videoPlayer.style.display = "none";
    if (qualitySelector) qualitySelector.style.display = "none";

    // Show error
    if (streamError) {
      streamError.style.display = "flex";

      const errorDescription = streamError.querySelector(".error-description");
      if (errorDescription) {
        errorDescription.textContent = message;
      }
    } else {
      console.error("streamError element not found!");
      // Fallback: show error in video container
      const videoContainer = document.getElementById("videoContainer");
      if (videoContainer) {
        videoContainer.innerHTML = `
                    <div class="stream-error" style="display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 2rem; color: var(--color-error);">
                        <div class="error-icon" style="margin-bottom: 1rem; opacity: 0.7;">
                            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                <circle cx="12" cy="12" r="10" stroke="currentColor" stroke-width="2"/>
                                <line x1="15" y1="9" x2="9" y2="15" stroke="currentColor" stroke-width="2"/>
                                <line x1="9" y1="9" x2="15" y2="15" stroke="currentColor" stroke-width="2"/>
                            </svg>
                        </div>
                        <h3 style="font-size: 1.25rem; font-weight: 600; margin-bottom: 0.5rem;">Stream Unavailable</h3>
                        <p style="color: var(--text-secondary); margin-bottom: 1rem;">${message}</p>
                        <button onclick="window.footballApp.retryStream()" style="padding: 0.5rem 1rem; background: var(--color-primary); color: white; border: none; border-radius: 0.5rem; cursor: pointer;">Try Again</button>
                    </div>
                `;
      }
    }

    this.showToast("error", "Stream Error", message);
  }

  /**
   * Handle refresh all matches
   */
  async handleRefreshAll() {
    const btn = document.getElementById("refreshAllBtn");
    btn.style.transform = "rotate(360deg)";

    await this.loadMatches();

    setTimeout(() => {
      btn.style.transform = "";
    }, 500);
  }

  /**
   * Refresh current stream
   */
  refreshCurrentStream() {
    if (this.currentMatch) {
      this.selectMatch(
        this.currentMatch,
        document.querySelector(".match-card.active")
      );
    }
  }

  /**
   * Retry loading stream
   */
  retryStream() {
    if (
      this.currentMatch &&
      this.currentMatch.stream_links &&
      this.currentMatch.stream_links[0]
    ) {
      this.loadStream(this.currentMatch.stream_links[0].embed_url);
    }
  }

  /**
   * Toggle favorite status for current match
   */
  toggleFavorite() {
    if (!this.currentMatch) return;

    const matchId = this.currentMatch.id;
    const index = this.favorites.indexOf(matchId);

    if (index === -1) {
      this.favorites.push(matchId);
      this.showToast(
        "success",
        "Added to Favorites",
        "Match added to your favorites"
      );
    } else {
      this.favorites.splice(index, 1);
      this.showToast(
        "success",
        "Removed from Favorites",
        "Match removed from your favorites"
      );
    }

    this.saveFavorites();
    this.updateFavoriteButton();

    // Refresh favorites view if currently active
    if (this.currentView === "favorites") {
      this.renderMatches();
    }
  }

  /**
   * Update favorite button appearance
   */
  updateFavoriteButton() {
    const btn = document.getElementById("favoriteBtn");
    if (!btn || !this.currentMatch) return;

    const isFavorite = this.favorites.includes(this.currentMatch.id);
    const svg = btn.querySelector("svg polygon");

    if (svg) {
      svg.style.fill = isFavorite ? "currentColor" : "none";
    }

    btn.title = isFavorite ? "Remove from Favorites" : "Add to Favorites";
  }

  /**
   * Toggle fullscreen mode
   */
  toggleFullscreen() {
    const videoContainer = document.getElementById("videoContainer");

    if (!document.fullscreenElement) {
      videoContainer.requestFullscreen().catch((err) => {
        console.error("Error attempting to enable fullscreen:", err);
      });
    } else {
      document.exitFullscreen();
    }
  }

  /**
   * Update fullscreen button state
   */
  updateFullscreenButton() {
    const btn = document.getElementById("fullscreenBtn");
    if (!btn) return;

    const isFullscreen = !!document.fullscreenElement;
    btn.title = isFullscreen ? "Exit Fullscreen" : "Enter Fullscreen";
  }

  /**
   * Change stream quality
   */
  changeStreamQuality(quality) {
    // This would typically modify the stream URL or send a message to the iframe
    // For now, just show a toast notification
    this.showToast(
      "success",
      "Quality Changed",
      `Stream quality set to ${quality}`
    );
  }

  /**
   * Show favorites
   */
  showFavorites() {
    if (this.favorites.length === 0) {
      this.showEmptyState("No favorites added yet");
      return;
    }

    this.filteredMatches = this.matches.filter((match) =>
      this.favorites.includes(match.id)
    );

    this.renderMatches();
    this.updateMatchCount();
  }

  /**
   * Initialize theme
   */
  initializeTheme() {
    const savedTheme = localStorage.getItem("theme") || "light";
    this.setTheme(savedTheme);
  }

  /**
   * Toggle theme between light and dark
   */
  toggleTheme() {
    const currentTheme =
      document.documentElement.getAttribute("data-theme") || "light";
    const newTheme = currentTheme === "light" ? "dark" : "light";
    this.setTheme(newTheme);
  }

  /**
   * Set theme
   */
  setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);

    const btn = document.getElementById("themeToggle");
    if (btn) {
      btn.title =
        theme === "light" ? "Switch to Dark Mode" : "Switch to Light Mode";
    }
  }

  /**
   * Start auto-refresh for live matches
   */
  startAutoRefresh() {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
    }

    // Refresh every 60 seconds for live matches
    this.refreshInterval = setInterval(() => {
      if (this.currentView === "live") {
        this.loadMatches();
      }
    }, 60000);
  }

  /**
   * Handle keyboard shortcuts
   */
  handleKeyboard(event) {
    // Prevent shortcuts when typing in inputs
    if (event.target.tagName === "INPUT" || event.target.tagName === "SELECT") {
      return;
    }

    switch (event.key) {
      case "f":
      case "F":
        if (this.currentMatch) {
          this.toggleFullscreen();
        }
        break;
      case "r":
      case "R":
        if (event.ctrlKey || event.metaKey) {
          event.preventDefault();
          this.handleRefreshAll();
        }
        break;
      case "Escape":
        if (document.fullscreenElement) {
          document.exitFullscreen();
        }
        break;
    }
  }

  /**
   * Show loading state
   */
  showLoading() {
    document.getElementById("loadingState").style.display = "flex";
    document.getElementById("fixturesList").style.display = "none";
    document.getElementById("emptyState").style.display = "none";
  }

  /**
   * Hide loading state
   */
  hideLoading() {
    document.getElementById("loadingState").style.display = "none";
  }

  /**
   * Show empty state
   */
  showEmptyState(message = null) {
    document.getElementById("loadingState").style.display = "none";
    document.getElementById("fixturesList").style.display = "none";

    const emptyState = document.getElementById("emptyState");
    emptyState.style.display = "flex";

    if (message) {
      const description = emptyState.querySelector(".empty-description");
      if (description) {
        description.textContent = message;
      }
    }
  }

  /**
   * Show error message
   */
  showError(message) {
    this.showToast("error", "Error", message);
  }

  /**
   * Update match count display
   */
  updateMatchCount() {
    const count = this.filteredMatches.length;
    const matchCount = document.getElementById("matchCount");

    if (matchCount) {
      matchCount.textContent = `${count} ${count === 1 ? "match" : "matches"}`;
    }
  }

  /**
   * Show toast notification
   */
  showToast(type = "success", title, message) {
    const container = document.getElementById("toastContainer");
    if (!container) return;

    const toast = document.createElement("div");
    toast.className = `toast ${type}`;

    toast.innerHTML = `
            <div class="toast-content">
                <div class="toast-title">${title}</div>
                <div class="toast-message">${message}</div>
            </div>
        `;

    container.appendChild(toast);

    // Auto remove after 5 seconds
    setTimeout(() => {
      if (toast.parentNode) {
        toast.style.transform = "translateX(100%)";
        toast.style.opacity = "0";
        setTimeout(() => toast.remove(), 300);
      }
    }, 5000);

    // Click to dismiss
    toast.addEventListener("click", () => {
      toast.style.transform = "translateX(100%)";
      toast.style.opacity = "0";
      setTimeout(() => toast.remove(), 300);
    });
  }

  /**
   * Extract league name from URL
   */
  extractLeagueFromUrl(url) {
    if (!url) return "Unknown League";

    const leagueMap = {
      epl: "Premier League",
      "la-liga": "La Liga",
      bundesliga: "Bundesliga",
      "serie-a": "Serie A",
      "ligue-1": "Ligue 1",
      eredivisie: "Eredivisie",
      championship: "Championship",
      "primera-liga": "Primeira Liga",
      mls: "MLS",
    };

    for (const [key, name] of Object.entries(leagueMap)) {
      if (url.includes(key)) {
        return name;
      }
    }

    // Extract from URL path
    const pathParts = url.split("/");
    const leaguePart = pathParts.find((part) => part && part !== "stream");

    if (leaguePart) {
      return leaguePart
        .replace(/-/g, " ")
        .replace(/\b\w/g, (l) => l.toUpperCase());
    }

    return "Unknown League";
  }

  /**
   * Load favorites from localStorage
   */
  loadFavorites() {
    try {
      const stored = localStorage.getItem("footballStreamFavorites");
      return stored ? JSON.parse(stored) : [];
    } catch (error) {
      console.error("Error loading favorites:", error);
      return [];
    }
  }

  /**
   * Save favorites to localStorage
   */
  saveFavorites() {
    try {
      localStorage.setItem(
        "footballStreamFavorites",
        JSON.stringify(this.favorites)
      );
    } catch (error) {
      console.error("Error saving favorites:", error);
    }
  }

  /**
   * Cleanup method
   */
  destroy() {
    if (this.refreshInterval) {
      clearInterval(this.refreshInterval);
    }
  }
}

// Initialize the application when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
  window.footballApp = new FootballStreamingApp();
});

// Cleanup on page unload
window.addEventListener("beforeunload", () => {
  if (window.footballApp) {
    window.footballApp.destroy();
  }
});
