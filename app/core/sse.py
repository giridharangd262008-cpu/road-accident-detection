"""
Server-Sent Events (SSE) manager for real-time alert notifications.
Handles SSE connections and broadcasts alerts to connected clients.
"""
import logging
import json
import asyncio
from typing import List, Dict, Optional
from datetime import datetime
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)


class SSEManager:
    """
    Manager for Server-Sent Events (SSE) connections.
    Handles multiple client connections and broadcasts alerts in real-time.
    """
    
    def __init__(self):
        """Initialize SSE manager with empty connection list"""
        self.active_connections: List[asyncio.Queue] = []
        self._lock = asyncio.Lock()
    
    async def connect(self) -> asyncio.Queue:
        """
        Create a new SSE connection queue.
        
        Returns:
            asyncio.Queue for the client to receive events
        """
        queue = asyncio.Queue()
        async with self._lock:
            self.active_connections.append(queue)
        logger.info(f"New SSE connection. Total connections: {len(self.active_connections)}")
        return queue
    
    async def disconnect(self, queue: asyncio.Queue):
        """
        Remove an SSE connection queue.
        
        Args:
            queue: Client's queue to remove
        """
        async with self._lock:
            if queue in self.active_connections:
                self.active_connections.remove(queue)
        logger.info(f"SSE connection closed. Total connections: {len(self.active_connections)}")
    
    async def broadcast(self, event: str, data: Dict):
        """
        Broadcast an event to all connected clients.
        
        Args:
            event: Event name (e.g., 'new_alert', 'alert_read')
            data: Event data dictionary
        """
        message = self._format_sse_event(event, data)
        
        async with self._lock:
            disconnected = []
            for queue in self.active_connections:
                try:
                    await queue.put(message)
                except Exception as e:
                    logger.error(f"Error broadcasting to client: {e}")
                    disconnected.append(queue)
            
            # Remove disconnected clients
            for queue in disconnected:
                await self.disconnect(queue)
    
    async def send_to_client(self, queue: asyncio.Queue, event: str, data: Dict):
        """
        Send an event to a specific client.
        
        Args:
            queue: Client's queue
            event: Event name
            data: Event data dictionary
        """
        message = self._format_sse_event(event, data)
        try:
            await queue.put(message)
        except Exception as e:
            logger.error(f"Error sending to client: {e}")
            await self.disconnect(queue)
    
    def _format_sse_event(self, event: str, data: Dict) -> str:
        """
        Format data as SSE event.
        
        Args:
            event: Event name
            data: Event data dictionary
            
        Returns:
            Formatted SSE message string
        """
        data["timestamp"] = datetime.utcnow().isoformat()
        message = f"event: {event}\n"
        message += f"data: {json.dumps(data)}\n\n"
        return message
    
    async def event_generator(self, queue: asyncio.Queue):
        """
        Generate SSE events for a client.
        
        Args:
            queue: Client's queue
            
        Yields:
            SSE event messages
        """
        try:
            # Send initial connection established event
            yield self._format_sse_event("connected", {"status": "connected"})
            
            # Continuously yield events from queue
            while True:
                try:
                    # Wait for message with timeout to allow cancellation
                    message = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield message
                except asyncio.TimeoutError:
                    # Send heartbeat to keep connection alive
                    yield self._format_sse_event("heartbeat", {"time": datetime.utcnow().isoformat()})
        except asyncio.CancelledError:
            logger.info("SSE connection cancelled")
            await self.disconnect(queue)
        except Exception as e:
            logger.error(f"Error in SSE event generator: {e}")
            await self.disconnect(queue)
    
    def get_connection_count(self) -> int:
        """Get number of active SSE connections"""
        return len(self.active_connections)


# Global SSE manager instance
sse_manager = SSEManager()


def get_sse_manager() -> SSEManager:
    """Get the global SSE manager instance"""
    return sse_manager
