from typing import Dict, List
from threading import Lock
from datetime import datetime, timezone
from src.logger import logger

class TagStorage:
    def __init__(self, retention_seconds: int = 60):
        self.tags: Dict[str, Dict] = {}
        self.lock = Lock()
        self.retention = retention_seconds

    def update_tags(self, tag: Dict):
        """
        Update the tag storage with a single tag dictionary.
        Use current datetime for 'last_seen' and initialize 'first_seen' for new tags.
        """
        with self.lock:
            # Ensure the input is a valid dictionary
            if not isinstance(tag, dict):
                logger.error("Invalid input: `tag` should be a dictionary, but got %s", type(tag))
                return

            # Skip tags without required fields
            if 'epc' not in tag:
                logger.warning("Skipping tag - missing 'epc': %s", tag)
                return

            tag_id = tag['epc']

            # Get the current tag record or initialize a new one
            current_tag = self.tags.get(tag_id, {})

            # Preserve first_seen: set it to current datetime if the tag is new
            first_seen = current_tag.get('first_seen', datetime.now(timezone.utc).isoformat())

            # Compute last_seen: honor provided value if present; otherwise use now (UTC)
            provided_last_seen = tag.get('last_seen')
            if provided_last_seen is None:
                last_seen_dt = datetime.now(timezone.utc)
            elif isinstance(provided_last_seen, (int, float)):
                last_seen_dt = datetime.fromtimestamp(provided_last_seen, tz=timezone.utc)
            elif isinstance(provided_last_seen, datetime):
                # Ensure timezone aware UTC
                last_seen_dt = (
                    provided_last_seen.replace(tzinfo=timezone.utc)
                    if provided_last_seen.tzinfo is None
                    else provided_last_seen.astimezone(timezone.utc)
                )
            elif isinstance(provided_last_seen, str):
                try:
                    parsed = datetime.fromisoformat(provided_last_seen)
                    last_seen_dt = parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
                except Exception:
                    last_seen_dt = datetime.now(timezone.utc)
            else:
                last_seen_dt = datetime.now(timezone.utc)

            # Update the tag details
            self.tags[tag_id] = {
                **current_tag,  # Retain existing data
                **tag,  # Include new tag data
                'last_seen': last_seen_dt.isoformat(),
                'first_seen': first_seen  # Preserve or initialize first_seen
            }

            # Log the updated tag for debugging
            logger.debug("Updated tag %s: %s", tag_id, self.tags[tag_id])

    def get_tags(self) -> List[Dict]:
        """Get all stored tags as a list"""
        with self.lock:
            logger.debug("Current keys in tag storage: %s", list(self.tags.keys()))
            return list(self.tags.values())

    def cleanup(self):
        """Remove tags that have exceeded the retention period"""
        with self.lock:
            now = datetime.now(timezone.utc).timestamp()

            before_count = len(self.tags)
            logger.debug(f"Analyze need of cleaning tags: {self.tags}")

            # Filter out expired tags
            self.tags = {
                tag_id: tag
                for tag_id, tag in self.tags.items()
                if self._should_keep_tag(tag, now)
            }

            after_count = len(self.tags)
            if before_count != after_count:
                logger.info(f"Cleaned up {before_count - after_count} expired tags")

    def _should_keep_tag(self, tag, now):
        """Helper method for debugging retention logic"""
        last_seen_timestamp = datetime.fromisoformat(tag['last_seen']).timestamp()
        difference = now - last_seen_timestamp
        logger.debug(f"Tag {tag['epc']} - Last seen: {last_seen_timestamp}, Difference: {difference}, Retention: {self.retention}")
        return difference <= self.retention