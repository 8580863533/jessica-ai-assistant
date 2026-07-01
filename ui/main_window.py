import sys
import psutil
from PyQt6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QHBoxLayout, QWidget, QLabel, QTextEdit, QProgressBar
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QColor, QPalette, QFont

class SystemMonitor(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.setStyleSheet("color: #00ffcc; font-family: 'Consolas'; font-size: 12px;")
        
        self.cpu_label = QLabel("CPU: 0%")
        self.ram_label = QLabel("RAM: 0%")
        
        self.cpu_bar = QProgressBar()
        self.cpu_bar.setMaximum(100)
        self.cpu_bar.setStyleSheet("QProgressBar { border: 1px solid #00ffcc; background: #111; } QProgressBar::chunk { background: #00ffcc; }")
        
        self.ram_bar = QProgressBar()
        self.ram_bar.setMaximum(100)
        self.ram_bar.setStyleSheet("QProgressBar { border: 1px solid #00ffcc; background: #111; } QProgressBar::chunk { background: #00ffcc; }")

        layout.addWidget(self.cpu_label)
        layout.addWidget(self.cpu_bar)
        layout.addWidget(self.ram_label)
        layout.addWidget(self.ram_bar)
        
        self.setLayout(layout)
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1500)
        
    def update_stats(self):
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        self.cpu_label.setText(f"CPU: {cpu}%")
        self.cpu_bar.setValue(int(cpu))
        self.ram_label.setText(f"RAM: {ram}%")
        self.ram_bar.setValue(int(ram))


class AIOrb(QLabel):
    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setText("◎")
        self.setFont(QFont("Arial", 100))
        self.setStyleSheet("color: #00ffcc;")
        self.setMinimumSize(200, 200)

        # Basic animation by changing opacity/color could go here
        self.pulse_timer = QTimer()
        self.pulse_timer.timeout.connect(self.pulse)
        self.pulse_timer.start(500)
        self.is_bright = True

    def pulse(self):
        if self.is_bright:
            self.setStyleSheet("color: #005544;")
        else:
            self.setStyleSheet("color: #00ffcc;")
        self.is_bright = not self.is_bright
        
    def set_thinking(self):
        self.setStyleSheet("color: #ff00ff;") # Pink for thinking
        
    def set_listening(self):
        self.setStyleSheet("color: #ffff00;") # Yellow for listening

    def set_idle(self):
        self.setStyleSheet("color: #00ffcc;") # Cyan for idle


class JessicaWindow(QMainWindow):
    update_chat_signal = pyqtSignal(str, str) # role, text
    status_signal = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("J.E.S.S.I.C.A")
        self.resize(800, 600)
        self.set_dark_theme()
        
        # Main Widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout()
        
        # Left Panel (System + Orb)
        left_panel = QVBoxLayout()
        
        self.orb = AIOrb()
        left_panel.addWidget(self.orb)
        
        self.status_label = QLabel("Status: Idle")
        self.status_label.setStyleSheet("color: white; font-weight: bold; font-size: 14px;")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_panel.addWidget(self.status_label)
        
        self.sys_monitor = SystemMonitor()
        left_panel.addWidget(self.sys_monitor)
        
        # Right Panel (Chat History)
        right_panel = QVBoxLayout()
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)
        self.chat_history.setStyleSheet("background-color: #111; color: #fff; font-family: 'Consolas'; font-size: 14px; border: 1px solid #333; padding: 10px;")
        right_panel.addWidget(self.chat_history)
        
        main_layout.addLayout(left_panel, 1)
        main_layout.addLayout(right_panel, 2)
        
        central.setLayout(main_layout)
        
        # Connect signals
        self.update_chat_signal.connect(self.append_chat)
        self.status_signal.connect(self.update_status)

    def set_dark_theme(self):
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(15, 15, 15))
        palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
        self.setPalette(palette)

    def append_chat(self, role, text):
        is_assistant = role.lower() in ("jessica", "gilli")
        color = "#00ffcc" if is_assistant else "#ffffff"
        name = "Gilli" if is_assistant else "You"
        self.chat_history.append(f"<span style='color:{color}'><b>{name}:</b> {text}</span><br>")

    def update_status(self, status):
        self.status_label.setText(f"Status: {status}")
        if status == "Listening...":
            self.orb.set_listening()
        elif status == "Thinking...":
            self.orb.set_thinking()
        else:
            self.orb.set_idle()
