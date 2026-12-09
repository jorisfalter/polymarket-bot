"""
Configuration for Polymarket Insider Detector
"""
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings with sensible defaults"""
    
    # Polymarket API URLs
    gamma_api_url: str = "https://gamma-api.polymarket.com"
    clob_api_url: str = "https://clob.polymarket.com"
    data_api_url: str = "https://data-api.polymarket.com"
    
    # Polymarket API Credentials (optional - for full trade data access)
    poly_api_key: Optional[str] = None
    poly_api_secret: Optional[str] = None
    poly_passphrase: Optional[str] = None

    # Polymarket Trading Credentials (for auto-sell execution)
    # Export private key from: https://reveal.magic.link/polymarket
    poly_private_key: Optional[str] = None
    poly_wallet_address: Optional[str] = None
    
    # Detection Thresholds - Based on the Polymarket Watch parameters
    min_notional_alert: float = 1000  # Minimum $ bet to track
    max_unique_markets_suspicious: int = 10  # Low market count = suspicious
    volume_spike_zscore: float = 2.5  # Standard deviations for anomaly
    whale_threshold_usd: float = 5000  # Large bet threshold
    fresh_wallet_max_trades: int = 5  # "Low activity wallet" threshold
    win_rate_suspicious_threshold: float = 0.85  # Unusually high win rate

    # Minimum notional for each severity level (small bets can't be high severity)
    min_notional_critical: float = 5000  # Must be $5k+ for CRITICAL
    min_notional_high: float = 2000      # Must be $2k+ for HIGH
    min_notional_medium: float = 500     # Must be $500+ for MEDIUM
    min_notional_low: float = 100        # Minimum to generate any alert

    # Asymmetric-bet pattern (Paris-temperature case): small stake, extreme-low price, huge payoff.
    # These bypass the normal min_notional_low floor but cap severity at HIGH.
    asymmetric_max_price_cents: float = 3.0   # Entry price must be ≤3c (≤3% implied)
    asymmetric_min_notional: float = 50.0     # Stake must be ≥$50. Was $5, but $20-30 retail bets on Eurovision/longshots were firing as "insider" signals — real insider asymmetric bets (Paris weather) were $30+ AND from fresh wallets with no other activity. Raise the floor to keep the noise out.
    asymmetric_min_payoff_ratio: float = 30.0 # Payoff/stake ≥30x
    
    # Scan pipeline settings
    scan_analysis_cap: int = 200  # Max trades to analyze per scan (was 50)
    deep_scan_enabled: bool = True  # Deep-fetch hot markets after initial scan
    deep_scan_max_markets: int = 5  # Max markets to deep scan
    fresh_wallet_priority_boost: bool = True  # Prioritize fresh wallets in sorting

    # Time windows for analysis
    volume_lookback_hours: int = 168  # 7 days for baseline
    alert_window_hours: int = 24  # Recent activity window
    
    # Notifications - Postmark (email)
    postmark_api_token: Optional[str] = None  # Your Postmark server token
    postmark_from_email: str = "alerts@yourdomain.com"  # Must be verified in Postmark
    alert_email: Optional[str] = None  # Where to send alerts
    
    # Notifications - Webhook (n8n, Zapier, Make, etc.)
    webhook_url: Optional[str] = None  # Your n8n/Zapier webhook URL
    
    # Notification settings
    notification_min_severity: str = "high"  # low, medium, high, critical
    dashboard_url: str = "http://localhost:8000"  # Public URL for email links
    exclude_sports_alerts: bool = True  # Skip alerts for sports events
    exclude_crypto_price_alerts: bool = True  # Skip alerts for BTC/ETH price markets
    
    # Strategy Engine (DISABLED — replaced by AI agent)
    strategy_enabled: bool = False
    strategy_insider_enabled: bool = False
    strategy_smartmoney_enabled: bool = False
    strategy_arbitrage_enabled: bool = False

    # Hard limits — DO NOT raise without explicit user approval
    strategy_max_total_exposure: float = 100.0   # Max USD across ALL open positions
    strategy_max_per_trade: float = 25.0         # Max USD per single trade
    strategy_balance_floor: float = 840.0        # Refuse trades if balance would drop below
    strategy_max_open_positions: int = 5          # Max concurrent positions

    # Insider signal strategy
    insider_max_price_drift_pct: float = 10.0    # Skip if price moved more than this %
    insider_min_score: int = 60                   # Minimum suspicion score (HIGH+)

    # Smart money copy trading
    smartmoney_min_win_rate: float = 0.6         # Minimum win rate for auto-curation
    smartmoney_min_markets: int = 20              # Must have traded 20+ markets
    smartmoney_max_wallets: int = 10              # Max wallets to auto-watch

    # Resolution arbitrage strategy
    arb_min_probability: float = 0.95            # Minimum outcome probability
    arb_max_probability: float = 0.99            # Above this, spread too thin
    arb_max_hours_to_end: float = 48.0           # Market must end within this window
    arb_min_liquidity: float = 5000.0            # Minimum market liquidity USD

    # AI Trading Agent
    agent_enabled: bool = True
    # Agent mode — controls which strategy runs:
    #   "frozen" — no trading (default while rebuilding for Pad 2). Detector + alerts still fire.
    #   "legacy" — strategies 1-7. Frozen 2026-05-29; see docs/research/frozen-strategies.md
    #   "maker"  — market-making, Pad 2 from Akey paper (docs/research/akey-paper-implications.md)
    agent_mode: str = "frozen"
    anthropic_api_key: Optional[str] = None  # Legacy fallback
    openrouter_api_key: Optional[str] = None  # Preferred: OpenRouter (cheaper)
    agent_model: str = "deepseek/deepseek-chat-v3-0324"  # ~$0.10/dag vs $2/dag Haiku
    agent_max_positions: int = 30            # 30 slots — moonshots ($1-3) and core ($5-10) coexist comfortably
    agent_max_per_trade: float = 10.0        # Max $10 per trade
    agent_max_total_exposure: float = 100.0  # Max $100 total at risk (hard cap)

    # Market-maker mode (Pad 2 — see docs/research/akey-paper-implications.md)
    # Shakedown scale: $20 total / $5 per market. Scale up only after dry-run validation.
    maker_max_per_market: float = 5.0       # Max USD exposure per single market
    maker_max_total: float = 20.0           # Max USD total across all maker markets
    maker_target_token_ids: list = []       # Outcome token IDs we maker-make on (populated via shortlist endpoint)
    maker_cycle_seconds: int = 30           # How often to re-evaluate orderbook + reprice
    maker_drift_threshold_cents: int = 2    # Cancel + repost if mid drifts >Nc from our bid
    maker_exit_spread_cents: int = 3        # On fill, post exit Nc above entry
    maker_position_timeout_hours: int = 24  # Force-close (FAK) if position open >Nh without movement
    maker_dry_run: bool = True              # Log-only mode; flip to False after 48h dry-run observation

    # Macro-event BTC paper trader (docs/research/macro-event-btc-bot.md)
    # PAPER ONLY. Trigger = BTC day move + gold confirmation; LLM classifies
    # cause; only monetary_liquidity events get a paper entry.
    macro_btc_enabled: bool = True
    macro_btc_trigger_pct: float = 5.0        # BTC >= +5% from UTC day open
    macro_btc_gold_confirm_pct: float = 0.3   # PAXG >= +0.3% same day
    macro_btc_min_confidence: float = 0.8     # LLM confidence floor for entry
    macro_btc_recheck_confidence: float = 0.7 # Lower bar for rejected-trigger recheck: price already confirmed objectively
    macro_btc_paper_capital: float = 1000.0   # Fictional account size USD
    macro_btc_leverage: float = 2.0           # Notional = capital * leverage
    macro_btc_hard_stop_pct: float = 1.5      # Exit if price -1.5% from entry
    macro_btc_trail_pct: float = 3.0          # Exit if -3% from peak
    macro_btc_max_hold_hours: float = 72.0    # Force exit after 3 days

    # Binance — read-only key, IP-locked to the VPS (91.98.202.189). Not used
    # yet: the macro-BTC paper phase runs on public endpoints. The live phase
    # will additionally need the Futures permission on this key.
    binance_api_key: Optional[str] = None
    binance_secret_key: Optional[str] = None

    # IBKR execution infra (backend/ibkr_exec.py) — rails ready, trigger safe.
    # ibkr_dry_run flips to False ONLY on explicit user approval (see the
    # no-real-money decision 2026-09-17 in CLAUDE.md).
    ibkr_enabled: bool = True
    ibkr_dry_run: bool = True
    ibkr_gateway_host: str = "ib-gateway"  # compose service name; Mac dev: localhost + tunnel
    ibkr_gateway_port: int = 4003          # internal API port in the gateway image
    ibkr_client_id: int = 17
    ibkr_username: Optional[str] = None   # only needed by the gateway container
    ibkr_password: Optional[str] = None
    ibkr_flex_token: Optional[str] = None
    ibkr_flex_query_id: Optional[str] = None

    # Earnings-gap drift alert (docs/research/earnings-gap-drift.md)
    # Alert-only, manual execution on the stocks board.
    earnings_gap_enabled: bool = True
    # Joris 2026-12-09 ("akkoord"): Telegram off; live 9 episodes d10 excess -3.8% (2/9 positive).
    # Scan + journal + outcome tracking keep running on paper.
    earnings_gap_telegram: bool = False
    earnings_gap_threshold_pct: float = 5.0   # Overnight gap-up >= 5%
    # Tranche playbook (horizon sweep 2026-09-03): 1/3 out at each horizon.
    # Excess per horizon: d1 +0.79%, d3 +1.18%, d10 +2.60% -> blended ~+1.5%.
    earnings_gap_tranches: list = [1, 3, 10]

    # Trade proxy (Fly.io Tokyo — bypasses Polymarket geoblock)
    trade_proxy_url: Optional[str] = None     # e.g. https://polymarket-trade-proxy.fly.dev
    trade_proxy_secret: Optional[str] = None  # Bearer token for auth

    # Twitter/X integration (posting disabled — account suspended, reading still works)
    twitter_api_key: Optional[str] = None
    twitter_api_secret: Optional[str] = None
    twitter_access_token: Optional[str] = None
    twitter_access_secret: Optional[str] = None
    twitter_bearer_token: Optional[str] = None
    twitter_enabled: bool = False

    # Telegram bot
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    telegram_enabled: bool = True
    # Legacy streams (daily summary, weekly digest, politician alerts,
    # research digest, agent thinking/trades, audit-button digests) — disabled
    # per user 2026-08-28: Telegram is only for the rare high-signal alerts
    # (macro-BTC, earnings-gap) + login links. Functions stay intact; only
    # their Telegram sends are gated (send_telegram_legacy in integrations.py).
    telegram_legacy_enabled: bool = False
    # Polymarket jobs (detector scan, watched wallets, paper copy, tracked trades,
    # agent, market maker, sharp-wallet follower, daily/weekly Polymarket recaps)
    # switched off per Joris 2026-12-01 ("Polymarket mag voorlopig uit"). The
    # OpenAI valuation tracker and the daily market-leaders snapshot keep running.
    polymarket_jobs_enabled: bool = False
    # Research agent (newsletters/Reddit/YouTube -> LLM ideas -> paper trades) + its daily
    # paper tick: off per Joris 2026-12-01. OpenRouter credits ran out 2026-11-09; 36 closed
    # paper trades averaged -4.5% (17 winners).
    research_agent_enabled: bool = False

    # Dashboard auth — magic-link login via Telegram. AUTH_SECRET is REQUIRED:
    # without it every route except /healthz returns 503 (fail-closed).
    auth_secret: Optional[str] = None
    public_url: str = "https://polymarket.ai-tigers.com"  # base for magic-link URLs

    # Firecrawl — scraping API with residential-proxy stealth mode. Used to
    # reach CapitolTrades politician pages that block datacenter IPs.
    firecrawl_api_key: Optional[str] = None

    # Gmail reading (for newsletters like Matt Levine)
    gmail_address: Optional[str] = None
    gmail_app_password: Optional[str] = None     # Gmail App Password (not regular password)

    # Google Sheets integration
    google_sheets_id: Optional[str] = None               # Spreadsheet ID from URL
    google_service_account_file: Optional[str] = None     # Path to service account JSON
    google_oauth_creds_file: Optional[str] = None         # Path to OAuth user creds JSON

    # Airtable integration (trade tracking)
    airtable_pat: Optional[str] = None                    # Personal Access Token
    airtable_base_id: Optional[str] = None                # Base ID (appXXXXX)

    # Finnhub for congressional trading data — free tier dropped this endpoint
    # in 2026; needs a paid plan now ($59/mo). Kept as fallback.
    finnhub_api_key: Optional[str] = None
    # Quiver Quantitative — $10/mo, the cheapest paid option for politician feed.
    # Sign up: https://api.quiverquant.com/pricing
    quiver_api_key: Optional[str] = None

    # Database
    database_url: str = "sqlite+aiosqlite:///./insider_detector.db"
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()

