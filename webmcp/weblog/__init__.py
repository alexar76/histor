"""HISTOR for the web: a signed daily record of the tools websites give browser agents (WebMCP).

Two halves that share only a file. ``read`` runs where no key lives: it opens each site once a day in a
browser, with a recorder for ``modelContext`` and ``toolManager``, and writes one readings file. ``book`` runs
where the key lives and never opens a site: it takes the readings file as data, appends what changed to an
append-only log and signs its head. ``pages`` turns the log into static files.
"""

VERSION = "0.1.2"
ORIGIN = "histor.modelmarket.dev/web"
BASE = "https://histor.modelmarket.dev/web"
USER_AGENT = f"Mozilla/5.0 (compatible; histor-web/{VERSION}; +{BASE}/about/)"
