# Spotify Personal-tier compliance review — 10 December 2026

Scope: personal, non-commercial owner playlist curation. The actual dashboard
tier, Premium status and allowlist must be confirmed by the owner. This is a
technical review, not Spotify approval or a legal opinion.

Official references (effective for existing developers 7 January 2027):
- https://developer.spotify.com/blog/2026-12-08-updates-to-spotify-for-developers
- https://developer.spotify.com/terms (Sections IV.3–4, V, VI)
- https://developer.spotify.com/policy (Sections II, III.5, III.9, III.14)
- https://developer.spotify.com/personal/documentation/web-api/concepts/rate-limits-personal
- https://developer.spotify.com/personal/documentation/web-api/tutorials/building-with-ai
- https://developer.spotify.com/personal/documentation/web-api/concepts/api-calls

## Implemented
- Distinguish quota exhaustion from ordinary 429s. Persist a manual-release
  incident across rounds; all calls through the main spotify_request wrapper
  stop, with radio-only ingestion preserved. No new Client IDs or quota evasion.
- Wait at least Retry-After (with conservative one-hour floor on quota errors).
  After expiry, the owner can explicitly acknowledge the incident via repository
  Actions variable VUURLAND_SPOTIFY_QUOTA_RELEASE using the incident ID shown
  in the non-content diagnostic. Restart the runner if needed for the changed
  variable to be visible. Never acknowledge before expiry or when Spotify has
  not made quota available. A new incident requires a different ID.
- Additional scheduled full-state backup disabled unless repository is private
  AND owner explicitly opts in; GitHub archive retention reduced to one day.
  This is risk reduction, not authorization to indefinitely retain content.
- AI development guardrails in AGENTS.md. Tests use synthetic inputs.

## Open blockers — not certified compliant
1. The repository is public and the tracked .vuurland_spotify_cache.json is
   large; git history and artifacts may contain Spotify-derived metadata.
   Making the repository private is an immediate exposure mitigation, not a
   retention solution. No raw state was read or removed during this review.
   Existing playlists, radio queues and deduplication state have not been
   modified. Before 7 January, plan an owner-approved migration to minimal
   short-lived private operational storage, provenance-aware expiry/deletion,
   Git history/artifact review, and removal of long-lived catalog/replay data.
   Do not blindly clear the cache: duplicate protection and queue recovery
   currently depend on it. Do not use hashing as a loophole for retaining data.
2. Policy III.5 broadly restricts integration with content from other services.
   Vuurland consumes third-party radio metadata (no Spotify audio rebroadcast).
   Request explicit clarification from Spotify on this exact workflow. If it is
   not permitted, suspend the Spotify integration and retain only an independent
   radio discovery workflow; do not bypass the policy with another client.
3. Main wrapper quota guard is not an account-wide audit of standalone scripts.
   Do not run independent Spotify workflows during a quota hold. Review each
   manual/scheduled script, endpoint against Personal OpenAPI, scopes, account
   disconnection and privacy requirements before declaring compliance.
4. Existing diagnostic artifacts, stdout, catalog caches and replay fixtures
   require separate review. Do not send live Spotify data to AI tools.
   Verify the AI provider's immediate-session retention and no-training
   requirements before supplying Spotify developer documentation.
5. Owner must confirm dashboard tier and applicable approval; if unresolved
   by the effective date, pause Spotify integration rather than assume consent.

## Question for Spotify
Is a personal non-streaming script which reads third-party radio track names,
searches Spotify through the official Personal Web API and adds matching tracks
only to its owner's playlist permitted under Policy III.5? No audio is copied,
rebroadcast or mixed; no other users, monetization, or playback manipulation.
What temporary deduplication state is permissible for that use case?
