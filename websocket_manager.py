# manager.py
from typing import Dict, List
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        print(f"User {user_id} connected. Total connections: {len(self.active_connections[user_id])}")

    def disconnect(self, websocket: WebSocket):
        for user_id, connections in list(self.active_connections.items()):
            if websocket in connections:
                connections.remove(websocket)
                if not connections:
                    del self.active_connections[user_id]
                print(f"User {user_id} disconnected. Remaining connections: {len(connections)}")
                break

    async def send_personal_message(self, message: dict, user_id: str):
        print(f"Sending personal message to {user_id}: {message}")
        connections = self.active_connections.get(user_id, [])
        print(f"Active connections for {user_id}: {len(connections)}")
        for websocket in connections:
            try:
                await websocket.send_json(message)
            except Exception as e:
                print(f"Failed to send message: {e}")

    async def broadcast(self, message: dict):
        for user_id, connections in self.active_connections.items():
            print(f"Broadcasting message to {user_id}: {message}")
            for websocket in connections:
                try:
                    await websocket.send_json(message)
                except Exception as e:
                    print(f"Failed to broadcast to {user_id}: {e}")


manager = ConnectionManager()
