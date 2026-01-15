"""
Real-time Chat Application - All-in-One
Ung dung chat thoi gian thuc voi Socket
Ho tro gui tin nhan va file

- Server va Client trong 1 ung dung
- Co the mo nhieu cua so chat
- Ho tro gui file len den 10MB
"""

import tkinter as tk
from tkinter import messagebox, scrolledtext, filedialog
import threading
import json
import socket
import struct
import base64
import os
from datetime import datetime
from typing import Dict, Set

# ==================== PROTOCOL ====================
# Message format: [4 bytes length][JSON data]

def send_msg(sock, data):
    """Send message with length prefix"""
    try:
        msg = json.dumps(data).encode('utf-8')
        length = struct.pack('>I', len(msg))
        sock.sendall(length + msg)
        return True
    except Exception as e:
        print(f"Send error: {e}")
        return False

def recv_msg(sock):
    """Receive message with length prefix"""
    try:
        # Read 4 bytes length
        raw_len = recv_all(sock, 4)
        if not raw_len:
            return None
        msg_len = struct.unpack('>I', raw_len)[0]
        
        # Read message data
        data = recv_all(sock, msg_len)
        if not data:
            return None
        return json.loads(data.decode('utf-8'))
    except Exception as e:
        print(f"Recv error: {e}")
        return None

def recv_all(sock, n):
    """Receive exactly n bytes"""
    data = bytearray()
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data.extend(packet)
    return bytes(data)


# ==================== SERVER ====================

class ChatServer:
    """Chat Server"""
    
    def __init__(self, host='127.0.0.1', port=9999):
        self.host = host
        self.port = port
        self.socket = None
        self.clients: Dict[socket.socket, dict] = {}
        self.rooms: Dict[str, Set[socket.socket]] = {}
        self.running = False
        self.lock = threading.Lock()
        
    def start(self):
        """Start server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind((self.host, self.port))
            self.socket.listen(50)
            self.socket.settimeout(1.0)
            self.running = True
            
            thread = threading.Thread(target=self._accept_loop, daemon=True)
            thread.start()
            print(f"Server started on {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"Server start error: {e}")
            return False
            
    def _accept_loop(self):
        """Accept connections"""
        while self.running:
            try:
                client, addr = self.socket.accept()
                print(f"New connection: {addr}")
                thread = threading.Thread(target=self._handle_client, args=(client,), daemon=True)
                thread.start()
            except socket.timeout:
                continue
            except:
                break
                
    def _handle_client(self, client):
        """Handle client"""
        try:
            while self.running:
                msg = recv_msg(client)
                if not msg:
                    break
                self._process(client, msg)
        except Exception as e:
            print(f"Client error: {e}")
        finally:
            self._remove_client(client)
            
    def _process(self, client, msg):
        """Process message"""
        mtype = msg.get('type')
        
        if mtype == 'join':
            name = msg.get('username')
            room = msg.get('room', 'general')
            
            with self.lock:
                self.clients[client] = {'username': name, 'room': room}
                if room not in self.rooms:
                    self.rooms[room] = set()
                self.rooms[room].add(client)
            
            self._broadcast(room, {
                'type': 'system',
                'username': name,
                'content': f'{name} da tham gia phong chat!',
                'time': datetime.now().strftime('%H:%M:%S'),
                'action': 'join'
            })
            self._send_stats(room)
            
        elif mtype == 'message':
            if client in self.clients:
                info = self.clients[client]
                self._broadcast(info['room'], {
                    'type': 'message',
                    'username': info['username'],
                    'content': msg.get('content', ''),
                    'time': datetime.now().strftime('%H:%M:%S')
                })
                
        elif mtype == 'file':
            if client in self.clients:
                info = self.clients[client]
                self._broadcast(info['room'], {
                    'type': 'file',
                    'username': info['username'],
                    'filename': msg.get('filename'),
                    'filedata': msg.get('filedata'),
                    'filesize': msg.get('filesize'),
                    'time': datetime.now().strftime('%H:%M:%S')
                })
                
    def _broadcast(self, room, msg):
        """Broadcast to room"""
        with self.lock:
            if room not in self.rooms:
                return
            dead = []
            for client in self.rooms[room]:
                if not send_msg(client, msg):
                    dead.append(client)
            for client in dead:
                self._remove_client(client)
                
    def _send_stats(self, room):
        """Send room stats"""
        with self.lock:
            if room not in self.rooms:
                return
            users = [self.clients[c]['username'] for c in self.rooms[room] if c in self.clients]
        self._broadcast(room, {'type': 'stats', 'users': users})
        
    def _remove_client(self, client):
        """Remove client"""
        with self.lock:
            if client not in self.clients:
                try:
                    client.close()
                except:
                    pass
                return
                
            info = self.clients[client]
            room = info['room']
            name = info['username']
            
            if room in self.rooms:
                self.rooms[room].discard(client)
            del self.clients[client]
            
        try:
            client.close()
        except:
            pass
            
        self._broadcast(room, {
            'type': 'system',
            'username': name,
            'content': f'{name} da roi phong!',
            'time': datetime.now().strftime('%H:%M:%S'),
            'action': 'leave'
        })
        self._send_stats(room)
        
    def stop(self):
        """Stop server"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


# ==================== CLIENT ====================

class ChatClient:
    """Chat Client"""
    
    def __init__(self, on_message, on_status):
        self.socket = None
        self.on_message = on_message
        self.on_status = on_status
        self.running = False
        self.username = ""
        
    def connect(self, host, port, username, room):
        """Connect to server"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((host, port))
            self.username = username
            self.running = True
            
            # Join
            send_msg(self.socket, {'type': 'join', 'username': username, 'room': room})
            self.on_status('connected', f'Da ket noi - {room}')
            
            # Receive thread
            thread = threading.Thread(target=self._recv_loop, daemon=True)
            thread.start()
            return True
        except Exception as e:
            self.on_status('error', str(e))
            return False
            
    def _recv_loop(self):
        """Receive loop"""
        while self.running:
            msg = recv_msg(self.socket)
            if not msg:
                break
            self.on_message(msg)
        self.running = False
        self.on_status('disconnected', 'Mat ket noi')
        
    def send_text(self, content):
        """Send text message"""
        if self.running:
            return send_msg(self.socket, {'type': 'message', 'content': content})
        return False
        
    def send_file(self, filepath):
        """Send file"""
        try:
            filename = os.path.basename(filepath)
            filesize = os.path.getsize(filepath)
            
            if filesize > 10 * 1024 * 1024:
                return False, "File qua lon! (Max 10MB)"
                
            with open(filepath, 'rb') as f:
                filedata = base64.b64encode(f.read()).decode('utf-8')
                
            if send_msg(self.socket, {
                'type': 'file',
                'filename': filename,
                'filedata': filedata,
                'filesize': filesize
            }):
                return True, "Da gui file!"
            return False, "Loi gui file!"
        except Exception as e:
            return False, str(e)
            
    def disconnect(self):
        """Disconnect"""
        self.running = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


# ==================== GUI ====================

class Style:
    BG = "#0f172a"
    BG2 = "#1e293b"
    BG3 = "#334155"
    PRIMARY = "#6366f1"
    SUCCESS = "#10b981"
    DANGER = "#ef4444"
    WARNING = "#f59e0b"
    TEXT = "#f1f5f9"
    TEXT2 = "#94a3b8"
    TEXT3 = "#64748b"
    FONT = "Segoe UI"


class ChatWindow(tk.Toplevel):
    """Chat Window"""
    
    counter = 0
    
    def __init__(self, master, host, port):
        super().__init__(master)
        ChatWindow.counter += 1
        
        self.host = host
        self.port = port
        self.client = None
        self.username = ""
        self.download_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        
        self.title(f"Chat #{ChatWindow.counter}")
        self.geometry("700x550")
        self.configure(bg=Style.BG)
        self.minsize(500, 400)
        
        self._login_ui()
        self.protocol("WM_DELETE_WINDOW", self._close)
        
    def _login_ui(self):
        """Login UI"""
        self.login_frame = tk.Frame(self, bg=Style.BG)
        self.login_frame.pack(fill="both", expand=True)
        
        box = tk.Frame(self.login_frame, bg=Style.BG)
        box.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(box, text="Real-time Chat", font=(Style.FONT, 22, "bold"),
                fg=Style.PRIMARY, bg=Style.BG).pack(pady=(0, 25))
        
        form = tk.Frame(box, bg=Style.BG2, padx=35, pady=35)
        form.pack()
        
        tk.Label(form, text="Ten cua ban:", font=(Style.FONT, 11),
                fg=Style.TEXT2, bg=Style.BG2).pack(anchor="w")
        self.name_e = tk.Entry(form, font=(Style.FONT, 12), width=30,
                bg=Style.BG3, fg=Style.TEXT, insertbackground=Style.TEXT, relief="flat")
        self.name_e.pack(pady=(5, 18), ipady=10)
        
        tk.Label(form, text="Phong chat:", font=(Style.FONT, 11),
                fg=Style.TEXT2, bg=Style.BG2).pack(anchor="w")
        self.room_e = tk.Entry(form, font=(Style.FONT, 12), width=30,
                bg=Style.BG3, fg=Style.TEXT, insertbackground=Style.TEXT, relief="flat")
        self.room_e.insert(0, "general")
        self.room_e.pack(pady=(5, 25), ipady=10)
        
        tk.Button(form, text="THAM GIA CHAT", font=(Style.FONT, 12, "bold"),
                bg=Style.PRIMARY, fg="white", relief="flat", cursor="hand2",
                command=self._join).pack(fill="x", ipady=12)
        
        self.name_e.bind("<Return>", lambda e: self.room_e.focus())
        self.room_e.bind("<Return>", lambda e: self._join())
        self.name_e.focus()
        
    def _chat_ui(self):
        """Chat UI"""
        self.chat_frame = tk.Frame(self, bg=Style.BG)
        self.chat_frame.pack(fill="both", expand=True)
        
        # Header
        header = tk.Frame(self.chat_frame, bg=Style.BG2, height=60)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        hbox = tk.Frame(header, bg=Style.BG2)
        hbox.pack(fill="both", expand=True, padx=18, pady=12)
        
        self.room_lbl = tk.Label(hbox, text="# room", font=(Style.FONT, 14, "bold"),
                fg=Style.TEXT, bg=Style.BG2)
        self.room_lbl.pack(side="left")
        
        self.status_lbl = tk.Label(hbox, text="", font=(Style.FONT, 10),
                fg=Style.TEXT3, bg=Style.BG2)
        self.status_lbl.pack(side="left", padx=(18, 0))
        
        tk.Button(hbox, text="Roi phong", font=(Style.FONT, 10),
                bg=Style.DANGER, fg="white", relief="flat",
                command=self._leave).pack(side="right", ipadx=12, ipady=4)
        
        # Messages
        msg_box = tk.Frame(self.chat_frame, bg=Style.BG)
        msg_box.pack(fill="both", expand=True, padx=15, pady=15)
        
        self.msg_txt = scrolledtext.ScrolledText(msg_box, font=(Style.FONT, 11),
                bg=Style.BG2, fg=Style.TEXT, relief="flat", wrap="word", state="disabled")
        self.msg_txt.pack(fill="both", expand=True)
        
        # Tags
        self.msg_txt.tag_configure("join", foreground=Style.SUCCESS)
        self.msg_txt.tag_configure("leave", foreground=Style.WARNING)
        self.msg_txt.tag_configure("own", foreground=Style.PRIMARY, font=(Style.FONT, 10, "bold"))
        self.msg_txt.tag_configure("other", foreground=Style.SUCCESS, font=(Style.FONT, 10, "bold"))
        self.msg_txt.tag_configure("time", foreground=Style.TEXT3, font=(Style.FONT, 9))
        self.msg_txt.tag_configure("msg_own", foreground="#c4b5fd")
        self.msg_txt.tag_configure("msg_other", foreground=Style.TEXT)
        self.msg_txt.tag_configure("file", foreground="#38bdf8", font=(Style.FONT, 10, "underline"))
        self.msg_txt.tag_configure("saved", foreground=Style.SUCCESS, font=(Style.FONT, 9, "italic"))
        
        # Input
        inp_box = tk.Frame(self.chat_frame, bg=Style.BG2, height=70)
        inp_box.pack(fill="x")
        inp_box.pack_propagate(False)
        
        ibox = tk.Frame(inp_box, bg=Style.BG2)
        ibox.pack(fill="both", expand=True, padx=15, pady=12)
        
        tk.Button(ibox, text="File", font=(Style.FONT, 10, "bold"),
                bg=Style.BG3, fg=Style.TEXT, relief="flat",
                command=self._pick_file).pack(side="left", ipadx=12, ipady=10)
        
        self.msg_e = tk.Entry(ibox, font=(Style.FONT, 12),
                bg=Style.BG3, fg=Style.TEXT, insertbackground=Style.TEXT, relief="flat")
        self.msg_e.pack(side="left", fill="both", expand=True, padx=(12, 12), ipady=10)
        self.msg_e.bind("<Return>", lambda e: self._send())
        
        tk.Button(ibox, text="Gui", font=(Style.FONT, 11, "bold"),
                bg=Style.PRIMARY, fg="white", relief="flat",
                command=self._send).pack(side="right", ipadx=18, ipady=10)
        
        self.msg_e.focus()
        
    def _join(self):
        """Join chat"""
        name = self.name_e.get().strip()
        room = self.room_e.get().strip() or "general"
        
        if not name:
            messagebox.showwarning("Loi", "Nhap ten cua ban!")
            return
            
        self.username = name
        self.title(f"Chat - {name} @ {room}")
        
        self.client = ChatClient(self._on_msg, self._on_status)
        
        if self.client.connect(self.host, self.port, name, room):
            self.login_frame.destroy()
            self._chat_ui()
            self.room_lbl.config(text=f"# {room}")
        else:
            messagebox.showerror("Loi", "Khong the ket noi!")
            
    def _leave(self):
        """Leave"""
        if self.client:
            self.client.disconnect()
        self.destroy()
        
    def _send(self):
        """Send message"""
        txt = self.msg_e.get().strip()
        if txt and self.client:
            if self.client.send_text(txt):
                self.msg_e.delete(0, "end")
                
    def _pick_file(self):
        """Pick and send file"""
        path = filedialog.askopenfilename(
            title="Chon file de gui (max 10MB)",
            filetypes=[("All", "*.*"), ("Images", "*.png *.jpg *.gif"), ("Docs", "*.pdf *.txt *.doc")]
        )
        if path and self.client:
            ok, msg = self.client.send_file(path)
            if not ok:
                messagebox.showerror("Loi", msg)
                
    def _on_msg(self, data):
        """Handle message"""
        self.after(0, lambda: self._show(data))
        
    def _show(self, data):
        """Show message"""
        self.msg_txt.config(state="normal")
        
        mtype = data.get('type')
        
        if mtype == 'system':
            action = data.get('action')
            tag = 'join' if action == 'join' else 'leave'
            self.msg_txt.insert("end", f"\n  {data.get('content')}  [{data.get('time')}]\n", tag)
            
        elif mtype == 'message':
            user = data.get('username', '')
            is_own = user == self.username
            self.msg_txt.insert("end", f"\n{user}", "own" if is_own else "other")
            self.msg_txt.insert("end", f"  {data.get('time')}\n", "time")
            self.msg_txt.insert("end", f"{data.get('content')}\n", "msg_own" if is_own else "msg_other")
            
        elif mtype == 'file':
            user = data.get('username', '')
            fname = data.get('filename', '')
            fsize = data.get('filesize', 0)
            fdata = data.get('filedata', '')
            is_own = user == self.username
            
            size_str = f"{fsize/1024:.1f}KB" if fsize < 1048576 else f"{fsize/1048576:.1f}MB"
            
            self.msg_txt.insert("end", f"\n{user}", "own" if is_own else "other")
            self.msg_txt.insert("end", f"  {data.get('time')}\n", "time")
            self.msg_txt.insert("end", f"[FILE] {fname} ({size_str})\n", "file")
            
            # Save file if not own
            if not is_own and fdata:
                path = self._save_file(fname, fdata)
                if path:
                    self.msg_txt.insert("end", f"  Da luu: {path}\n", "saved")
                    
        elif mtype == 'stats':
            users = data.get('users', [])
            self.status_lbl.config(text=f"Online: {len(users)} nguoi", fg=Style.SUCCESS)
            
        self.msg_txt.config(state="disabled")
        self.msg_txt.see("end")
        
    def _save_file(self, filename, filedata):
        """Save received file"""
        try:
            base, ext = os.path.splitext(filename)
            path = os.path.join(self.download_dir, filename)
            i = 1
            while os.path.exists(path):
                path = os.path.join(self.download_dir, f"{base}_{i}{ext}")
                i += 1
            with open(path, 'wb') as f:
                f.write(base64.b64decode(filedata))
            return path
        except Exception as e:
            print(f"Save error: {e}")
            return None
            
    def _on_status(self, status, msg):
        """Handle status"""
        self.after(0, lambda: self._update_status(status, msg))
        
    def _update_status(self, status, msg):
        """Update status"""
        if hasattr(self, 'status_lbl'):
            if status == 'connected':
                self.status_lbl.config(text=msg, fg=Style.SUCCESS)
            elif status == 'disconnected':
                self.status_lbl.config(text="Mat ket noi", fg=Style.DANGER)
            else:
                self.status_lbl.config(text=msg, fg=Style.DANGER)
                
    def _close(self):
        """Close"""
        if self.client:
            self.client.disconnect()
        self.destroy()


# ==================== MAIN ====================

class MainApp(tk.Tk):
    """Main App"""
    
    def __init__(self):
        super().__init__()
        
        self.title("Real-time Chat - Control Panel")
        self.geometry("450x420")
        self.configure(bg=Style.BG)
        self.resizable(False, False)
        
        self.server = None
        self.server_on = False
        
        self._ui()
        self._center()
        
    def _center(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 450) // 2
        y = (self.winfo_screenheight() - 420) // 2
        self.geometry(f"+{x}+{y}")
        
    def _ui(self):
        tk.Label(self, text="Real-time Chat", font=(Style.FONT, 22, "bold"),
                fg=Style.PRIMARY, bg=Style.BG).pack(pady=(30, 8))
        tk.Label(self, text="High-load Application with TCP Socket", font=(Style.FONT, 11),
                fg=Style.TEXT2, bg=Style.BG).pack()
        
        # Server
        sbox = tk.Frame(self, bg=Style.BG2, padx=30, pady=25)
        sbox.pack(pady=30, padx=30, fill="x")
        
        tk.Label(sbox, text="Server Control", font=(Style.FONT, 13, "bold"),
                fg=Style.TEXT, bg=Style.BG2).pack()
        
        self.status_lbl = tk.Label(sbox, text="Server: OFF", font=(Style.FONT, 12),
                fg=Style.DANGER, bg=Style.BG2)
        self.status_lbl.pack(pady=(12, 18))
        
        self.server_btn = tk.Button(sbox, text="START SERVER", font=(Style.FONT, 12, "bold"),
                bg=Style.SUCCESS, fg="white", relief="flat", cursor="hand2",
                command=self._toggle)
        self.server_btn.pack(fill="x", ipady=12)
        
        tk.Button(self, text="MO CUA SO CHAT", font=(Style.FONT, 13, "bold"),
                bg=Style.PRIMARY, fg="white", relief="flat", cursor="hand2",
                command=self._open_chat).pack(pady=18, padx=30, fill="x", ipady=14)
        
        tk.Label(self, text="Mo nhieu cua so de test chat nhom", font=(Style.FONT, 10),
                fg=Style.TEXT3, bg=Style.BG).pack()
        tk.Label(self, text="Ho tro gui tin nhan + file (max 10MB)", font=(Style.FONT, 10),
                fg=Style.TEXT3, bg=Style.BG).pack(pady=(5, 0))
        
        tk.Label(self, text="Python | TCP Socket | Threading | Base64",
                font=(Style.FONT, 9), fg=Style.TEXT3, bg=Style.BG).pack(pady=(25, 0))
        
    def _toggle(self):
        """Toggle server"""
        if self.server_on:
            self.server.stop()
            self.server = None
            self.server_on = False
            self.status_lbl.config(text="Server: OFF", fg=Style.DANGER)
            self.server_btn.config(text="START SERVER", bg=Style.SUCCESS)
        else:
            self.server = ChatServer()
            if self.server.start():
                self.server_on = True
                self.status_lbl.config(text="Server: ON (Port 9999)", fg=Style.SUCCESS)
                self.server_btn.config(text="STOP SERVER", bg=Style.DANGER)
            else:
                messagebox.showerror("Loi", "Khong khoi dong duoc!")
                
    def _open_chat(self):
        """Open chat window"""
        if not self.server_on:
            messagebox.showwarning("Loi", "Khoi dong server truoc!")
            return
        ChatWindow(self, '127.0.0.1', 9999)
        
    def _close(self):
        """Close"""
        if self.server:
            self.server.stop()
        self.destroy()


if __name__ == "__main__":
    print("=" * 50)
    print("Real-time Chat Application")
    print("=" * 50)
    
    app = MainApp()
    app.protocol("WM_DELETE_WINDOW", app._close)
    app.mainloop()
