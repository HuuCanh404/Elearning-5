"""
Real-time Chat Application - Desktop GUI
Ung dung chat thoi gian thuc voi WebSocket va giao dien Tkinter

Features:
- Giao dien desktop dep, hien dai
- WebSocket real-time communication
- Ket noi den server FastAPI
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import json
import asyncio
import websockets
from datetime import datetime


class ModernStyle:
    """Style configuration cho giao dien hien dai"""
    # Colors
    BG_DARK = "#0f172a"
    BG_SECONDARY = "#1e293b"
    BG_TERTIARY = "#334155"
    PRIMARY = "#6366f1"
    PRIMARY_HOVER = "#4f46e5"
    SUCCESS = "#10b981"
    DANGER = "#ef4444"
    TEXT_PRIMARY = "#f1f5f9"
    TEXT_SECONDARY = "#94a3b8"
    TEXT_MUTED = "#64748b"
    
    # Fonts
    FONT_FAMILY = "Segoe UI"
    FONT_SIZE = 10
    FONT_SIZE_LARGE = 14
    FONT_SIZE_TITLE = 18


class ChatClient:
    """WebSocket Chat Client"""
    
    def __init__(self, on_message_callback, on_status_callback):
        self.websocket = None
        self.on_message = on_message_callback
        self.on_status = on_status_callback
        self.running = False
        self.loop = None
        
    async def connect(self, server_url, room, username):
        """Ket noi den WebSocket server"""
        try:
            uri = f"{server_url}/ws/{room}/{username}"
            self.websocket = await websockets.connect(uri)
            self.running = True
            self.on_status("connected", f"Da ket noi den phong {room}")
            
            # Listen for messages
            async for message in self.websocket:
                if not self.running:
                    break
                data = json.loads(message)
                self.on_message(data)
                
        except websockets.exceptions.ConnectionClosed:
            self.on_status("disconnected", "Mat ket noi voi server")
        except Exception as e:
            self.on_status("error", f"Loi: {str(e)}")
        finally:
            self.running = False
            
    async def send_message(self, content):
        """Gui tin nhan"""
        if self.websocket and self.running:
            await self.websocket.send(json.dumps({"content": content}))
            
    async def disconnect(self):
        """Ngat ket noi"""
        self.running = False
        if self.websocket:
            await self.websocket.close()


class LoginFrame(tk.Frame):
    """Frame dang nhap"""
    
    def __init__(self, parent, on_join_callback):
        super().__init__(parent, bg=ModernStyle.BG_DARK)
        self.on_join = on_join_callback
        self.create_widgets()
        
    def create_widgets(self):
        # Container
        container = tk.Frame(self, bg=ModernStyle.BG_DARK)
        container.place(relx=0.5, rely=0.5, anchor="center")
        
        # Logo/Title
        title_frame = tk.Frame(container, bg=ModernStyle.BG_DARK)
        title_frame.pack(pady=(0, 30))
        
        # Icon (using unicode)
        icon_label = tk.Label(
            title_frame,
            text="[Chat]",
            font=(ModernStyle.FONT_FAMILY, 24, "bold"),
            fg=ModernStyle.PRIMARY,
            bg=ModernStyle.BG_DARK
        )
        icon_label.pack()
        
        title_label = tk.Label(
            title_frame,
            text="Real-time Chat",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE_TITLE, "bold"),
            fg=ModernStyle.TEXT_PRIMARY,
            bg=ModernStyle.BG_DARK
        )
        title_label.pack(pady=(10, 5))
        
        subtitle_label = tk.Label(
            title_frame,
            text="Ung dung chat thoi gian thuc voi WebSocket",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            fg=ModernStyle.TEXT_SECONDARY,
            bg=ModernStyle.BG_DARK
        )
        subtitle_label.pack()
        
        # Form Frame
        form_frame = tk.Frame(container, bg=ModernStyle.BG_SECONDARY, padx=30, pady=30)
        form_frame.pack()
        
        # Server URL
        tk.Label(
            form_frame,
            text="Server URL:",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            fg=ModernStyle.TEXT_SECONDARY,
            bg=ModernStyle.BG_SECONDARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.server_entry = tk.Entry(
            form_frame,
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            bg=ModernStyle.BG_TERTIARY,
            fg=ModernStyle.TEXT_PRIMARY,
            insertbackground=ModernStyle.TEXT_PRIMARY,
            relief="flat",
            width=35
        )
        self.server_entry.insert(0, "ws://localhost:8000")
        self.server_entry.pack(fill="x", pady=(0, 15), ipady=8)
        
        # Username
        tk.Label(
            form_frame,
            text="Ten cua ban:",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            fg=ModernStyle.TEXT_SECONDARY,
            bg=ModernStyle.BG_SECONDARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.username_entry = tk.Entry(
            form_frame,
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            bg=ModernStyle.BG_TERTIARY,
            fg=ModernStyle.TEXT_PRIMARY,
            insertbackground=ModernStyle.TEXT_PRIMARY,
            relief="flat"
        )
        self.username_entry.pack(fill="x", pady=(0, 15), ipady=8)
        
        # Room
        tk.Label(
            form_frame,
            text="Phong chat:",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            fg=ModernStyle.TEXT_SECONDARY,
            bg=ModernStyle.BG_SECONDARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.room_entry = tk.Entry(
            form_frame,
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            bg=ModernStyle.BG_TERTIARY,
            fg=ModernStyle.TEXT_PRIMARY,
            insertbackground=ModernStyle.TEXT_PRIMARY,
            relief="flat"
        )
        self.room_entry.insert(0, "general")
        self.room_entry.pack(fill="x", pady=(0, 20), ipady=8)
        
        # Join Button
        self.join_btn = tk.Button(
            form_frame,
            text="THAM GIA",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE, "bold"),
            bg=ModernStyle.PRIMARY,
            fg="white",
            activebackground=ModernStyle.PRIMARY_HOVER,
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            command=self.on_join_click
        )
        self.join_btn.pack(fill="x", ipady=10)
        
        # Tech info
        tech_frame = tk.Frame(container, bg=ModernStyle.BG_DARK)
        tech_frame.pack(pady=(30, 0))
        
        tk.Label(
            tech_frame,
            text="Cong nghe: WebSocket | FastAPI | Python | Async",
            font=(ModernStyle.FONT_FAMILY, 9),
            fg=ModernStyle.TEXT_MUTED,
            bg=ModernStyle.BG_DARK
        ).pack()
        
        # Bind Enter key
        self.username_entry.bind("<Return>", lambda e: self.room_entry.focus())
        self.room_entry.bind("<Return>", lambda e: self.on_join_click())
        
    def on_join_click(self):
        server = self.server_entry.get().strip()
        username = self.username_entry.get().strip()
        room = self.room_entry.get().strip() or "general"
        
        if not username:
            messagebox.showwarning("Thieu thong tin", "Vui long nhap ten cua ban!")
            self.username_entry.focus()
            return
            
        self.on_join(server, username, room)


class ChatFrame(tk.Frame):
    """Frame chat chinh"""
    
    def __init__(self, parent, on_send_callback, on_leave_callback):
        super().__init__(parent, bg=ModernStyle.BG_DARK)
        self.on_send = on_send_callback
        self.on_leave = on_leave_callback
        self.username = ""
        self.room = ""
        self.create_widgets()
        
    def create_widgets(self):
        # Header
        header = tk.Frame(self, bg=ModernStyle.BG_SECONDARY, height=60)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        header_content = tk.Frame(header, bg=ModernStyle.BG_SECONDARY)
        header_content.pack(fill="both", expand=True, padx=15, pady=10)
        
        # Room name
        self.room_label = tk.Label(
            header_content,
            text="# general",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE_LARGE, "bold"),
            fg=ModernStyle.TEXT_PRIMARY,
            bg=ModernStyle.BG_SECONDARY
        )
        self.room_label.pack(side="left")
        
        # Status
        self.status_label = tk.Label(
            header_content,
            text="Dang ket noi...",
            font=(ModernStyle.FONT_FAMILY, 9),
            fg=ModernStyle.TEXT_MUTED,
            bg=ModernStyle.BG_SECONDARY
        )
        self.status_label.pack(side="left", padx=(15, 0))
        
        # Leave button
        leave_btn = tk.Button(
            header_content,
            text="Roi phong",
            font=(ModernStyle.FONT_FAMILY, 9),
            bg=ModernStyle.DANGER,
            fg="white",
            activebackground="#dc2626",
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            command=self.on_leave
        )
        leave_btn.pack(side="right", ipadx=10, ipady=3)
        
        # Main content area
        main_area = tk.Frame(self, bg=ModernStyle.BG_DARK)
        main_area.pack(fill="both", expand=True)
        
        # Messages area
        messages_frame = tk.Frame(main_area, bg=ModernStyle.BG_DARK)
        messages_frame.pack(fill="both", expand=True, padx=15, pady=15)
        
        # Messages text widget
        self.messages_text = scrolledtext.ScrolledText(
            messages_frame,
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            bg=ModernStyle.BG_SECONDARY,
            fg=ModernStyle.TEXT_PRIMARY,
            relief="flat",
            wrap="word",
            state="disabled",
            cursor="arrow"
        )
        self.messages_text.pack(fill="both", expand=True)
        
        # Configure tags for different message types
        self.messages_text.tag_configure("system", foreground=ModernStyle.TEXT_MUTED, justify="center")
        self.messages_text.tag_configure("join", foreground=ModernStyle.SUCCESS)
        self.messages_text.tag_configure("leave", foreground="#f59e0b")
        self.messages_text.tag_configure("own_name", foreground=ModernStyle.PRIMARY, font=(ModernStyle.FONT_FAMILY, 9, "bold"))
        self.messages_text.tag_configure("other_name", foreground=ModernStyle.SUCCESS, font=(ModernStyle.FONT_FAMILY, 9, "bold"))
        self.messages_text.tag_configure("time", foreground=ModernStyle.TEXT_MUTED, font=(ModernStyle.FONT_FAMILY, 8))
        self.messages_text.tag_configure("own_msg", foreground="#c4b5fd")
        self.messages_text.tag_configure("other_msg", foreground=ModernStyle.TEXT_PRIMARY)
        
        # Input area
        input_frame = tk.Frame(self, bg=ModernStyle.BG_SECONDARY, height=70)
        input_frame.pack(fill="x")
        input_frame.pack_propagate(False)
        
        input_content = tk.Frame(input_frame, bg=ModernStyle.BG_SECONDARY)
        input_content.pack(fill="both", expand=True, padx=15, pady=10)
        
        # Message entry
        self.message_entry = tk.Entry(
            input_content,
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE),
            bg=ModernStyle.BG_TERTIARY,
            fg=ModernStyle.TEXT_PRIMARY,
            insertbackground=ModernStyle.TEXT_PRIMARY,
            relief="flat"
        )
        self.message_entry.pack(side="left", fill="both", expand=True, ipady=10)
        self.message_entry.bind("<Return>", lambda e: self.send_message())
        
        # Send button
        send_btn = tk.Button(
            input_content,
            text="Gui",
            font=(ModernStyle.FONT_FAMILY, ModernStyle.FONT_SIZE, "bold"),
            bg=ModernStyle.PRIMARY,
            fg="white",
            activebackground=ModernStyle.PRIMARY_HOVER,
            activeforeground="white",
            relief="flat",
            cursor="hand2",
            width=10,
            command=self.send_message
        )
        send_btn.pack(side="right", padx=(10, 0), ipady=10)
        
    def set_room_info(self, username, room):
        self.username = username
        self.room = room
        self.room_label.config(text=f"# {room}")
        
    def update_status(self, status, message):
        if status == "connected":
            self.status_label.config(text=f"Da ket noi - {message}", fg=ModernStyle.SUCCESS)
        elif status == "disconnected":
            self.status_label.config(text="Mat ket noi", fg=ModernStyle.DANGER)
        else:
            self.status_label.config(text=message, fg=ModernStyle.TEXT_MUTED)
            
    def add_message(self, data):
        self.messages_text.config(state="normal")
        
        if data.get("type") == "history":
            # Load message history
            for msg in data.get("messages", []):
                self._add_single_message(msg)
        elif data.get("type") == "message":
            self._add_single_message(data.get("data", {}))
        elif data.get("type") == "stats":
            # Update online users count
            users = data.get("users", [])
            self.status_label.config(text=f"Online: {len(users)} nguoi")
            
        self.messages_text.config(state="disabled")
        self.messages_text.see("end")
        
    def _add_single_message(self, msg):
        msg_type = msg.get("msg_type", "message")
        username = msg.get("username", "")
        content = msg.get("content", "")
        timestamp = msg.get("timestamp", "")
        
        if msg_type in ["join", "leave"]:
            # System message
            self.messages_text.insert("end", f"\n  {content}  [{timestamp}]\n", msg_type)
        else:
            # Regular message
            is_own = username == self.username
            name_tag = "own_name" if is_own else "other_name"
            msg_tag = "own_msg" if is_own else "other_msg"
            
            self.messages_text.insert("end", f"\n{username}", name_tag)
            self.messages_text.insert("end", f"  {timestamp}\n", "time")
            self.messages_text.insert("end", f"{content}\n", msg_tag)
            
    def send_message(self):
        content = self.message_entry.get().strip()
        if content:
            self.on_send(content)
            self.message_entry.delete(0, "end")
            
    def clear_messages(self):
        self.messages_text.config(state="normal")
        self.messages_text.delete(1.0, "end")
        self.messages_text.config(state="disabled")


class ChatApplication(tk.Tk):
    """Main Application"""
    
    def __init__(self):
        super().__init__()
        
        self.title("Real-time Chat - WebSocket Application")
        self.geometry("800x600")
        self.minsize(600, 400)
        self.configure(bg=ModernStyle.BG_DARK)
        
        # Center window
        self.center_window()
        
        # Chat client
        self.client = ChatClient(
            on_message_callback=self.on_message_received,
            on_status_callback=self.on_status_changed
        )
        self.client_thread = None
        self.loop = None
        
        # Create frames
        self.login_frame = LoginFrame(self, self.on_join)
        self.chat_frame = ChatFrame(self, self.on_send_message, self.on_leave)
        
        # Show login frame
        self.show_login()
        
        # Handle close
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        
    def center_window(self):
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f"+{x}+{y}")
        
    def show_login(self):
        self.chat_frame.pack_forget()
        self.login_frame.pack(fill="both", expand=True)
        
    def show_chat(self):
        self.login_frame.pack_forget()
        self.chat_frame.pack(fill="both", expand=True)
        self.chat_frame.message_entry.focus()
        
    def on_join(self, server, username, room):
        """Ket noi den server"""
        self.username = username
        self.room = room
        self.server = server
        
        self.chat_frame.set_room_info(username, room)
        self.chat_frame.clear_messages()
        self.show_chat()
        
        # Start client in background thread
        self.loop = asyncio.new_event_loop()
        self.client_thread = threading.Thread(target=self.run_client, daemon=True)
        self.client_thread.start()
        
    def run_client(self):
        """Run async client in thread"""
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(
            self.client.connect(self.server, self.room, self.username)
        )
        
    def on_send_message(self, content):
        """Gui tin nhan"""
        if self.loop and self.client.running:
            asyncio.run_coroutine_threadsafe(
                self.client.send_message(content),
                self.loop
            )
            
    def on_leave(self):
        """Roi phong chat"""
        if self.loop and self.client.running:
            asyncio.run_coroutine_threadsafe(
                self.client.disconnect(),
                self.loop
            )
        self.show_login()
        
    def on_message_received(self, data):
        """Xu ly tin nhan nhan duoc"""
        # Update UI from main thread
        self.after(0, lambda: self.chat_frame.add_message(data))
        
    def on_status_changed(self, status, message):
        """Xu ly thay doi trang thai"""
        self.after(0, lambda: self.chat_frame.update_status(status, message))
        
        if status == "error":
            self.after(0, lambda: messagebox.showerror("Loi ket noi", message))
            self.after(0, self.show_login)
            
    def on_close(self):
        """Dong ung dung"""
        if self.client.running:
            self.client.running = False
        self.destroy()


def main():
    print("=" * 50)
    print("Real-time Chat Application - Desktop GUI")
    print("=" * 50)
    print("Luu y: Can chay server truoc (python server.py)")
    print("=" * 50)
    
    app = ChatApplication()
    app.mainloop()


if __name__ == "__main__":
    main()
