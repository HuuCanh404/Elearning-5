"""
Real-time Chat Application với WebSocket
Ứng dụng chịu tải cao sử dụng FastAPI + WebSocket

Features:
- Async/await pattern cho high concurrency
- WebSocket real-time bidirectional communication
- Connection pooling và broadcast
- Room-based chat system
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Set
from dataclasses import dataclass, asdict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn

app = FastAPI(title="Real-time Chat Application")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@dataclass
class Message:
    """Message data structure"""
    username: str
    content: str
    room: str
    timestamp: str
    msg_type: str = "message"  # message, join, leave, system


class ConnectionManager:
    """
    WebSocket Connection Manager
    Quản lý kết nối WebSocket với khả năng chịu tải cao
    
    Features:
    - Async connection handling
    - Room-based messaging
    - Broadcast to all/specific rooms
    - Connection pooling
    """
    
    def __init__(self):
        # Dict[room_name, Set[WebSocket]]
        self.active_connections: Dict[str, Set[WebSocket]] = {}
        # Dict[WebSocket, Dict] - Store user info
        self.user_info: Dict[WebSocket, Dict] = {}
        # Message history per room (limited)
        self.message_history: Dict[str, List[Message]] = {}
        self.max_history = 50
        # Statistics
        self.total_connections = 0
        self.total_messages = 0
    
    async def connect(self, websocket: WebSocket, room: str, username: str):
        """Accept và lưu kết nối mới"""
        await websocket.accept()
        
        if room not in self.active_connections:
            self.active_connections[room] = set()
            self.message_history[room] = []
        
        self.active_connections[room].add(websocket)
        self.user_info[websocket] = {"username": username, "room": room}
        self.total_connections += 1
        
        # Send message history to new user
        if self.message_history[room]:
            await websocket.send_json({
                "type": "history",
                "messages": [asdict(msg) for msg in self.message_history[room]]
            })
        
        # Broadcast join message
        join_msg = Message(
            username=username,
            content=f"{username} đã tham gia phòng chat!",
            room=room,
            timestamp=datetime.now().strftime("%H:%M:%S"),
            msg_type="join"
        )
        await self.broadcast(join_msg)
        
        # Send room stats
        await self.broadcast_stats(room)
    
    def disconnect(self, websocket: WebSocket):
        """Xóa kết nối"""
        if websocket in self.user_info:
            info = self.user_info[websocket]
            room = info["room"]
            if room in self.active_connections:
                self.active_connections[room].discard(websocket)
            del self.user_info[websocket]
            return info
        return None
    
    async def broadcast(self, message: Message):
        """Broadcast message đến tất cả users trong room"""
        room = message.room
        
        # Save to history
        if room in self.message_history:
            self.message_history[room].append(message)
            if len(self.message_history[room]) > self.max_history:
                self.message_history[room] = self.message_history[room][-self.max_history:]
        
        self.total_messages += 1
        
        # Broadcast to all connections in room
        if room in self.active_connections:
            dead_connections = []
            for connection in self.active_connections[room]:
                try:
                    await connection.send_json({
                        "type": "message",
                        "data": asdict(message)
                    })
                except Exception:
                    dead_connections.append(connection)
            
            # Clean dead connections
            for conn in dead_connections:
                self.active_connections[room].discard(conn)
    
    async def broadcast_stats(self, room: str):
        """Broadcast room statistics"""
        if room in self.active_connections:
            users = [
                self.user_info[ws]["username"] 
                for ws in self.active_connections[room] 
                if ws in self.user_info
            ]
            stats = {
                "type": "stats",
                "online_count": len(self.active_connections[room]),
                "users": users,
                "total_messages": self.total_messages
            }
            for connection in self.active_connections[room]:
                try:
                    await connection.send_json(stats)
                except Exception:
                    pass
    
    def get_room_count(self, room: str) -> int:
        """Get số người trong room"""
        return len(self.active_connections.get(room, set()))
    
    def get_total_stats(self) -> Dict:
        """Get tổng thống kê"""
        total_online = sum(len(conns) for conns in self.active_connections.values())
        return {
            "total_online": total_online,
            "total_rooms": len(self.active_connections),
            "total_connections_ever": self.total_connections,
            "total_messages": self.total_messages
        }


# Global connection manager
manager = ConnectionManager()


@app.get("/", response_class=HTMLResponse)
async def get_home(request: Request):
    """Trang chủ"""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "stats": manager.get_total_stats()
    })


@app.get("/api/stats")
async def get_stats():
    """API endpoint để lấy thống kê"""
    return manager.get_total_stats()


@app.websocket("/ws/{room}/{username}")
async def websocket_endpoint(websocket: WebSocket, room: str, username: str):
    """
    WebSocket endpoint cho real-time chat
    
    Path parameters:
    - room: Tên phòng chat
    - username: Tên người dùng
    """
    await manager.connect(websocket, room, username)
    
    try:
        while True:
            # Receive message từ client
            data = await websocket.receive_text()
            
            try:
                msg_data = json.loads(data)
                content = msg_data.get("content", "")
                
                if content.strip():
                    message = Message(
                        username=username,
                        content=content,
                        room=room,
                        timestamp=datetime.now().strftime("%H:%M:%S"),
                        msg_type="message"
                    )
                    await manager.broadcast(message)
                    
            except json.JSONDecodeError:
                # Plain text message
                if data.strip():
                    message = Message(
                        username=username,
                        content=data,
                        room=room,
                        timestamp=datetime.now().strftime("%H:%M:%S"),
                        msg_type="message"
                    )
                    await manager.broadcast(message)
                    
    except WebSocketDisconnect:
        # Handle disconnect
        info = manager.disconnect(websocket)
        if info:
            leave_msg = Message(
                username=info["username"],
                content=f"{info['username']} đã rời phòng chat!",
                room=info["room"],
                timestamp=datetime.now().strftime("%H:%M:%S"),
                msg_type="leave"
            )
            await manager.broadcast(leave_msg)
            await manager.broadcast_stats(info["room"])


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "stats": manager.get_total_stats()}


if __name__ == "__main__":
    print("=" * 50)
    print("Real-time Chat Application")
    print("=" * 50)
    print("Starting server at http://localhost:8000")
    print("WebSocket endpoint: ws://localhost:8000/ws/{room}/{username}")
    print("=" * 50)
    
    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        workers=1  # Use 1 for development, increase for production
    )
