"""
Tornado-native event store for Jupyter MCP Plugin.

This module provides a Tornado-native implementation of an event store
without any ASGI dependencies.
"""

import logging
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, List

logger = logging.getLogger(__name__)


@dataclass
class TornadoEventEntry:
    """
    Represents an event entry in the Tornado-native event store.
    """
    event_id: str
    stream_id: str
    message: Dict[str, Any]


@dataclass
class TornadoEventMessage:
    """
    Represents an event message for replay.
    """
    message: Dict[str, Any]
    event_id: str


class TornadoEventStore:
    """
    Tornado-native implementation of the EventStore interface for resumability.
    
    This implementation keeps only the last N events per stream for memory efficiency,
    using Tornado's async patterns for event storage and retrieval.
    """

    def __init__(self, max_events_per_stream: int = 100):
        """Initialize the event store.

        Args:
            max_events_per_stream: Maximum number of events to keep per stream
        """
        self.max_events_per_stream = max_events_per_stream
        # For maintaining last N events per stream
        self.streams: Dict[str, deque[TornadoEventEntry]] = {}
        # event_id -> EventEntry for quick lookup
        self.event_index: Dict[str, TornadoEventEntry] = {}

    async def store_event(self, stream_id: str, message: Dict[str, Any]) -> str:
        """Stores an event with a generated event ID."""
        event_id = str(uuid.uuid4())
        event_entry = TornadoEventEntry(
            event_id=event_id, 
            stream_id=stream_id, 
            message=message
        )

        # Get or create deque for this stream
        if stream_id not in self.streams:
            self.streams[stream_id] = deque(maxlen=self.max_events_per_stream)

        # If deque is full, the oldest event will be automatically removed
        # We need to remove it from the event_index as well
        if len(self.streams[stream_id]) == self.max_events_per_stream:
            oldest_event = self.streams[stream_id][0]
            self.event_index.pop(oldest_event.event_id, None)

        # Add new event
        self.streams[stream_id].append(event_entry)
        self.event_index[event_id] = event_entry

        logger.debug(f"Stored event {event_id} for stream {stream_id}")
        return event_id

    async def replay_events_after(
        self,
        last_event_id: str,
        send_callback: Callable[[TornadoEventMessage], Any],
    ) -> Optional[str]:
        """Replays events that occurred after the specified event ID."""
        if last_event_id not in self.event_index:
            logger.warning(f"Event ID {last_event_id} not found in store")
            return None

        # Get the stream and find events after the last one
        last_event = self.event_index[last_event_id]
        stream_id = last_event.stream_id
        stream_events = self.streams.get(stream_id, deque())

        # Events in deque are already in chronological order
        found_last = False
        replayed_count = 0
        
        for event in stream_events:
            if found_last:
                send_callback(TornadoEventMessage(event.message, event.event_id))
                replayed_count += 1
            elif event.event_id == last_event_id:
                found_last = True

        logger.info(f"Replayed {replayed_count} events for stream {stream_id} after event {last_event_id}")
        return stream_id

    async def get_stream_events(self, stream_id: str) -> List[TornadoEventEntry]:
        """Get all events for a specific stream."""
        return list(self.streams.get(stream_id, deque()))

    async def get_event(self, event_id: str) -> Optional[TornadoEventEntry]:
        """Get a specific event by ID."""
        return self.event_index.get(event_id)

    async def clear_stream(self, stream_id: str) -> None:
        """Clear all events for a specific stream."""
        if stream_id in self.streams:
            # Remove all events from the index
            for event in self.streams[stream_id]:
                self.event_index.pop(event.event_id, None)
            # Clear the stream
            self.streams.pop(stream_id, None)
            logger.info(f"Cleared all events for stream {stream_id}")

    async def clear_all(self) -> None:
        """Clear all events from the store."""
        self.streams.clear()
        self.event_index.clear()
        logger.info("Cleared all events from store")

    def get_stream_count(self) -> int:
        """Get the number of active streams."""
        return len(self.streams)

    def get_total_event_count(self) -> int:
        """Get the total number of events stored."""
        return len(self.event_index)

    def get_stream_event_count(self, stream_id: str) -> int:
        """Get the number of events for a specific stream."""
        return len(self.streams.get(stream_id, deque()))