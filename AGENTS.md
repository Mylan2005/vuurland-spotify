# Development guardrails

For Spotify-related changes, consult SPOTIFY_COMPLIANCE.md and the official
Personal API reference. Do not provide AI tools with Spotify-derived content,
user data, live API responses, logs, tracked runtime state, playlist exports,
catalog snapshots, or authentication credentials. Use synthetic fixtures,
independent radio metadata and source code without Spotify-derived content.
Spotify documentation/API material may be used for development only subject
to the provider's immediate-session/no-training/no-disclosure requirements.
Do not bypass quotas, add unapproved clients, automatically retry a quota
exhaustion, or broaden scopes. Preserve queues and playlists; never wipe
runtime state or rewrite Git history without owner authorization. Do not claim
Spotify approval or compliance where the external-radio use case is unresolved.
