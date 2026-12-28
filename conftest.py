"""Repository-wide pytest discovery settings."""

# These root directories contain generated research artifacts. Tests can still
# open their fixtures normally. Keep discovery open elsewhere, including the
# research checks under reports/ and rebid_mistress/.
collect_ignore = ["data", "models", "results"]
