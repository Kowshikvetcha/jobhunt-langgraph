"""Job sources: ATS board fetchers (boards.py) and remote feeds (feeds.py)."""

from jobhunt.discover.sources.base import (
    BoardNotFound,
    Posting,
    SourceError,
    SourceOptions,
)
from jobhunt.discover.sources.boards import ATS_KINDS, BOARD_FETCHERS, JD_FETCHERS
from jobhunt.discover.sources.feeds import FEED_FETCHERS
from jobhunt.discover.sources.links import HOST_HINTS, detect_posting, extract_board_links

__all__ = [
    "ATS_KINDS",
    "BOARD_FETCHERS",
    "FEED_FETCHERS",
    "HOST_HINTS",
    "JD_FETCHERS",
    "BoardNotFound",
    "Posting",
    "SourceError",
    "SourceOptions",
    "detect_posting",
    "extract_board_links",
]
