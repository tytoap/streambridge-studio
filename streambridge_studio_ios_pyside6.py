"""
StreamBridge Studio iOS (OBS Lite) - PySide6 Edition
----------------------------------------------------
Aplicativo Desktop estilo OBS Lite com visual moderno iOS Dark Mode
para transmitir ao vivo para o YouTube via RTMPS / RTMP usando FFmpeg.

Instalação:
    pip install PySide6 opencv-python pillow numpy mss
"""

import json
import os
import re
import sys
import time
import math
import shutil
import threading
import subprocess

import numpy as np
import cv2

try:
    import mss
    HAS_MSS = True
except ImportError:
    HAS_MSS = False

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

from PySide6.QtCore import Qt, QTimer, Signal, QObject, QRectF
from PySide6.QtGui import QImage, QPixmap, QPainter, QColor, QLinearGradient, QFont
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QSlider,
    QTextEdit,
    QFrame,
    QProgressBar,
    QMessageBox,
    QSizePolicy,
    QFileDialog,
    QDialog,
    QListWidget,
    QListWidgetItem,
    QTabWidget,
    QScrollArea,
)


# =============================================================================
# ESTILO QSS INSPIRADO NO iOS DARK MODE (APPLE HIG)
# =============================================================================
IOS_DARK_QSS = """
QMainWindow, QWidget#RootWindow {
    background-color: #000000;
    color: #F5F5F7;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, sans-serif;
}

/* Cartões estilo iOS Grouped Table / Frosted Glass */
QFrame#IosCard {
    background-color: #1C1C1E;
    border: 1px solid #2C2C2E;
    border-radius: 18px;
}

QFrame#IosTopBar {
    background-color: #121214;
    border-bottom: 1px solid #2C2C2E;
}

QFrame#StatusPill {
    background-color: #1C1C1E;
    border: 1px solid #3A3A3C;
    border-radius: 14px;
}

/* Títulos e Rótulos */
QLabel#SectionHeader {
    color: #8E8E93;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
}

QLabel#FieldLabel {
    color: #AEAEB2;
    font-size: 12px;
    font-weight: 500;
}

/* Campos de Texto estilo iOS */
QLineEdit {
    background-color: #2C2C2E;
    color: #FFFFFF;
    border: 1px solid #3A3A3C;
    border-radius: 12px;
    padding: 8px 12px;
    font-size: 12px;
    selection-background-color: #0A84FF;
}
QLineEdit:focus {
    border: 1.5px solid #0A84FF;
    background-color: #323236;
}

/* ComboBox estilo iOS */
QComboBox {
    background-color: #2C2C2E;
    color: #F5F5F7;
    border: 1px solid #3A3A3C;
    border-radius: 11px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 500;
}
QComboBox:hover {
    background-color: #3A3A3C;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox QAbstractItemView {
    background-color: #2C2C2E;
    color: #F5F5F7;
    border: 1px solid #3A3A3C;
    border-radius: 10px;
    selection-background-color: #0A84FF;
}

/* Botões de Fonte (Tiles estilo Central de Controle do iOS) */
QPushButton#SourceTile {
    background-color: #2C2C2E;
    color: #F5F5F7;
    border: 1px solid #3A3A3C;
    border-radius: 16px;
    padding: 10px 8px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#SourceTile:hover {
    background-color: #3A3A3C;
}
QPushButton#SourceTile[active="true"] {
    background-color: #0A84FF;
    color: #FFFFFF;
    border: 1px solid #409CFF;
}

/* Botão Secundário / Ícone */
QPushButton#IosPillBtn {
    background-color: #2C2C2E;
    color: #F5F5F7;
    border: 1px solid #3A3A3C;
    border-radius: 12px;
    padding: 7px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#IosPillBtn:hover {
    background-color: #3A3A3C;
}
QPushButton#IosPillBtn[recording="true"] {
    background-color: #3A1D20;
    color: #FF453A;
    border: 1px solid #FF453A;
}

/* Botão Principal AO VIVO (iOS System Red) */
QPushButton#LiveActionBtn {
    background-color: #FF3B30;
    color: #FFFFFF;
    border: none;
    border-radius: 14px;
    padding: 11px 16px;
    font-size: 13px;
    font-weight: 700;
}
QPushButton#LiveActionBtn:hover {
    background-color: #FF453A;
}
QPushButton#LiveActionBtn[streaming="true"] {
    background-color: #3A3A3C;
    color: #FFFFFF;
}
QPushButton#LiveActionBtn[streaming="true"]:hover {
    background-color: #48484A;
}

/* Slider estilo iOS */
QSlider::groove:horizontal {
    height: 6px;
    background: #2C2C2E;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #30D158;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #FFFFFF;
    border: 1px solid #D1D1D6;
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
}

/* Console de Log estilo iOS */
QTextEdit#LogConsole {
    background-color: #121214;
    color: #98989D;
    border: 1px solid #2C2C2E;
    border-radius: 12px;
    padding: 8px;
    font-family: "SF Mono", "JetBrains Mono", "Consolas", monospace;
    font-size: 11px;
}
"""


def _find_ffmpeg():
    """Localiza o FFmpeg: PATH do sistema ou embutido ao lado do executável (Windows)."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "ffmpeg.exe"))
    exe_dir = os.path.dirname(os.path.abspath(sys.executable)) if sys.executable else ""
    if exe_dir:
        candidates += [
            os.path.join(exe_dir, "ffmpeg.exe"),
            os.path.join(exe_dir, "ffmpeg"),
            os.path.join(exe_dir, "_internal", "ffmpeg.exe"),
            os.path.join(exe_dir, "_internal", "ffmpeg"),
        ]
    candidates.append(os.path.join(os.getcwd(), "ffmpeg.exe"))
    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    return None


class BridgeSignals(QObject):
    """Sinais thread-safe para atualizar a UI PySide6 a partir de threads."""
    log_message = Signal(str, str)
    stream_died = Signal(int)          # código de saída do FFmpeg
    ffmpeg_stats = Signal(dict)        # telemetria real (-progress): bitrate/fps/drop/speed
    audio_level = Signal(float)        # nível RMS real do áudio (dBFS, via astats)


class VUMeterWidget(QWidget):
    """Medidor de áudio estilo iOS com cantos arredondados e gradiente suave."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(10)
        self.level = 0.0

    def set_level(self, level: float):
        self.level = max(0.0, min(1.0, level))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(0, 0, self.width(), self.height())
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#2C2C2E"))
        painter.drawRoundedRect(rect, 5, 5)

        if self.level > 0.01:
            fill_rect = QRectF(0, 0, self.width() * self.level, self.height())
            grad = QLinearGradient(0, 0, self.width(), 0)
            grad.setColorAt(0.0, QColor("#30D158"))  # iOS Green
            grad.setColorAt(0.72, QColor("#FFD60A"))  # iOS Yellow
            grad.setColorAt(1.0, QColor("#FF453A"))  # iOS Red
            painter.setBrush(grad)
            painter.drawRoundedRect(fill_rect, 5, 5)


class StreamBridgeIosApp(QMainWindow):
    """Aplicativo Desktop StreamBridge Studio com visual iOS em PySide6."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("StreamBridge Studio — YouTube Live (iOS Edition)")
        self.resize(1240, 780)
        self.setMinimumSize(980, 640)

        # Sinais thread-safe
        self.signals = BridgeSignals()
        self.signals.log_message.connect(self._append_log_ui)
        self.signals.stream_died.connect(self._on_stream_died)
        self.signals.ffmpeg_stats.connect(self._on_ffmpeg_stats)
        self.signals.audio_level.connect(self._on_audio_level)

        # Estado lido pelas threads de composicao/pacer SEM tocar em widgets Qt
        # (acessar QComboBox/QLineEdit de thread secundaria mata a thread e
        # congela o ultimo quadro -> bitrate despenca -> YouTube sem dados).
        self.pip_corner = "Inf. Direito"
        self.banner_title = "AO VIVO NO YOUTUBE"
        self.banner_sub = "Transmissão via StreamBridge iOS"
        self._res_index = 0

        # Telemetria real do FFmpeg e controle do escritor dedicado (pipe)
        self._ffmpeg_stats = None
        self._stats_warn_at = 0.0
        self._writer_thread = None
        self._writer_stop = threading.Event()
        self._writer_event = threading.Event()
        self._writer_lock = threading.Lock()
        self._writer_frame = None
        self._writer_blocked_at = 0.0
        self._writer_warn_at = 0.0
        self._encoder_probe_cache = {}
        # ABR: degrau atual da escada adaptativa (bitrate/fps) e medição de ritmo
        self._abr_index = 0
        self._abr_restart_pending = False
        self._connect_retries = 0
        self._abr_last_restart = 0.0
        self._abr_unhealthy_since = None
        self._abr_healthy_streak = 0
        self._sent_last_t = 0.0
        self._sent_last_n = 0
        self._writer_fps = None
        self._stat_last_t = 0.0
        self._stat_last_out_us = None
        self._inst_speed = None
        self._level_last_emit = 0.0
        self._preview_last_id = None
        self._standby_cache = {}
        self._banner_cache = {"key": None, "bgra": None, "box": None}
        self._comp_error_at = 0.0
        self._pacer_error_at = 0.0

        # Parâmetros de vídeo
        self.width_px = 1280
        self.height_px = 720
        self.fps = 30

        # Estados das fontes e transmissão
        self.cam_active = False
        self.screen_active = False
        self.media_active = False
        self.pip_enabled = True
        self.banner_active = False
        self.mic_active = False
        self.sys_audio_active = False
        self.media_audio_active = True
        self.media_has_audio = False
        self.sys_sink_choice = "default"  # "default" | "all" | nome do sink | ("app", pid, media)
        self._virtual_sink = "streambridge_virtual"
        self._virtual_module_idx = None
        self._loopback_module_idx = None
        self._moved_sink_inputs = []  # [(input_id, sink_original)] p/ restaurar
        self.mic_gain = 1.0
        self._active_mic_gain = 1.0
        self.is_streaming = False
        self.is_recording = False
        self.running = True

        # Modo e alvo de captura de Tela/Janela/Mídia
        # capture_mode: "monitor" | "window"
        self.capture_mode = "monitor"
        self.selected_monitor_idx = 1
        self.selected_window_info = None  # dict: {"title", "x", "y", "w", "h", "id"}
        self.crop_browser_chrome = True  # Recorta barra de abas/endereço quando for navegador
        self.win_pipe_proc = None
        self.win_pipe_frame = None
        self.win_pipe_lock = threading.Lock()
        self._pipe_kind = None  # "window" | "monitor" | None

        self.media_file_path = None
        self.media_cap = None
        self.media_static_bgr = None

        self.stream_start_time = None
        self.frames_sent = 0
        self.cap = None
        self.ffmpeg_proc = None
        self.video_writer = None
        self.ffmpeg_path = _find_ffmpeg()

        self.frame_lock = threading.Lock()
        self.latest_frame_bgr = None
        self.mss_instance = None

        # Construir interface iOS
        self._build_ui()
        self.setStyleSheet(IOS_DARK_QSS)

        # Widgets -> atributos simples (lidos pelas threads de video)
        self.combo_pip.currentTextChanged.connect(self._on_pip_corner_changed)
        self.input_banner_title.textChanged.connect(self._on_banner_text_changed)
        self.input_banner_sub.textChanged.connect(self._on_banner_text_changed)
        self._on_pip_corner_changed(self.combo_pip.currentText())
        self._on_banner_text_changed()
        self._refresh_sink_combo()
        self._refresh_audio_buttons()

        # Logs iniciais
        self.log(f"Python ativo: {sys.executable}", "#8E8E93")
        if self.ffmpeg_path:
            self.log(f"FFmpeg pronto: {self.ffmpeg_path}", "#30D158")
        else:
            self.log("FFmpeg não encontrado no PATH. Instale para envio RTMPS real.", "#FFD60A")

        # Thread de captura e composição
        self.comp_thread = threading.Thread(target=self._compositor_loop, daemon=True)
        self.comp_thread.start()

        # Thread dedicada de ritmo constante (Frame Pacer) para envio RTMP ao YouTube
        self.rtmp_pacer_thread = threading.Thread(target=self._rtmp_pacer_loop, daemon=True)
        self.rtmp_pacer_thread.start()

        # Aquece a detecção de encoder em background: o primeiro "AO VIVO"
        # não espera o encode-teste.
        def _warm_encoder_probe():
            for kind in ("nvenc", "vaapi"):
                try:
                    self._probe_encoder(kind)
                except Exception:
                    pass
        threading.Thread(target=_warm_encoder_probe, daemon=True).start()

        # Timer de atualização visual da UI (30 FPS)
        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self._refresh_ui)
        self.ui_timer.start(50)

    # =========================================================================
    # CONSTRUÇÃO DA INTERFACE (ESTILO iOS / APPLE DESIGN)
    # =========================================================================
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("RootWindow")
        self.setCentralWidget(root)

        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. BARRA SUPERIOR (ESTILO DYNAMIC ISLAND / iOS NAVIGATION BAR)
        top_bar = QFrame()
        top_bar.setObjectName("IosTopBar")
        top_bar.setFixedHeight(58)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(20, 8, 20, 8)

        # Ícone + Nome do App
        app_badge = QLabel("●")
        app_badge.setFixedSize(26, 26)
        app_badge.setAlignment(Qt.AlignCenter)
        app_badge.setStyleSheet(
            "background-color: #FF3B30; color: white; border-radius: 13px; font-size: 12px; font-weight: bold;"
        )

        title_lbl = QLabel("StreamBridge")
        title_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #FFFFFF; margin-left: 6px;")

        edition_pill = QLabel("iOS Studio")
        edition_pill.setStyleSheet(
            "background-color: #2C2C2E; color: #AEAEB2; border-radius: 10px; padding: 3px 9px; font-size: 11px; font-weight: 600;"
        )

        top_layout.addWidget(app_badge)
        top_layout.addWidget(title_lbl)
        top_layout.addWidget(edition_pill)
        top_layout.addStretch()

        # Dynamic Island Telemetry Pill (Centro/Direita)
        island = QFrame()
        island.setObjectName("StatusPill")
        island_layout = QHBoxLayout(island)
        island_layout.setContentsMargins(14, 5, 14, 5)
        island_layout.setSpacing(14)

        self.lbl_live_status = QLabel("● OFFLINE")
        self.lbl_live_status.setStyleSheet("color: #8E8E93; font-size: 12px; font-weight: 700;")

        self.lbl_timer = QLabel("00:00:00")
        self.lbl_timer.setStyleSheet("color: #F5F5F7; font-size: 12px; font-family: monospace;")

        self.lbl_bitrate = QLabel("0 kbps")
        self.lbl_bitrate.setStyleSheet("color: #30D158; font-size: 12px; font-family: monospace;")

        island_layout.addWidget(self.lbl_live_status)
        island_layout.addWidget(self.lbl_timer)
        island_layout.addWidget(self.lbl_bitrate)

        top_layout.addWidget(island)
        top_layout.addSpacing(12)

        # Seletor de Resolução
        self.combo_res = QComboBox()
        self.combo_res.addItems(["720p HD (1280×720)", "1080p FHD (1920×1080)"])
        self.combo_res.currentIndexChanged.connect(self._on_resolution_changed)
        top_layout.addWidget(self.combo_res)

        main_layout.addWidget(top_bar)

        # 2. ÁREA CENTRAL (STAGE PREVIEW + PAINEL LATERAL YOUTUBE RTMPS)
        center_container = QWidget()
        center_layout = QHBoxLayout(center_container)
        center_layout.setContentsMargins(16, 16, 16, 12)
        center_layout.setSpacing(16)

        # Palco de Preview 16:9 arredondado estilo iOS
        preview_card = QFrame()
        preview_card.setObjectName("IosCard")
        preview_layout = QVBoxLayout(preview_card)
        preview_layout.setContentsMargins(10, 10, 10, 10)

        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumSize(560, 315)
        self.preview_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.preview_label.setStyleSheet("background-color: #000000; border-radius: 12px;")
        preview_layout.addWidget(self.preview_label)

        center_layout.addWidget(preview_card, stretch=7)

        # Painel Lateral Direito: Ponte YouTube Live
        sidebar_card = QFrame()
        sidebar_card.setObjectName("IosCard")
        sidebar_card.setFixedWidth(340)
        sb_layout = QVBoxLayout(sidebar_card)
        sb_layout.setContentsMargins(16, 16, 16, 16)
        sb_layout.setSpacing(10)

        sb_title = QLabel("▶  PONTE YOUTUBE LIVE")
        sb_title.setStyleSheet("color: #FF453A; font-size: 12px; font-weight: 800; letter-spacing: 0.6px;")
        sb_layout.addWidget(sb_title)

        lbl_srv = QLabel("Servidor YouTube (RTMPS 443 / RTMP 1935)")
        lbl_srv.setObjectName("FieldLabel")
        sb_layout.addWidget(lbl_srv)

        self.combo_rtmp = QComboBox()
        self.combo_rtmp.setEditable(True)
        self.combo_rtmp.addItems([
            "rtmps://a.rtmps.youtube.com/live2",
            "rtmps://b.rtmps.youtube.com/live2?backup=1",
            "rtmp://a.rtmp.youtube.com/live2",
            "rtmp://b.rtmp.youtube.com/live2?backup=1",
        ])
        sb_layout.addWidget(self.combo_rtmp)

        lbl_enc = QLabel("Encoder de vídeo (GPU libera a CPU p/ captura)")
        lbl_enc.setObjectName("FieldLabel")
        sb_layout.addWidget(lbl_enc)

        self.combo_encoder = QComboBox()
        self.combo_encoder.addItems([
            "Automático (GPU → CPU)",
            "GPU Intel (VAAPI)",
            "GPU NVIDIA (NVENC)",
            "Software x264 (CPU)",
        ])
        sb_layout.addWidget(self.combo_encoder)

        lbl_key = QLabel("Chave de Transmissão (Stream Key)")
        lbl_key.setObjectName("FieldLabel")
        sb_layout.addWidget(lbl_key)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.input_key = QLineEdit()
        self.input_key.setEchoMode(QLineEdit.Password)
        self.input_key.setPlaceholderText("xxxx-xxxx-xxxx-xxxx-xxxx")
        key_row.addWidget(self.input_key)

        self.btn_eye = QPushButton("👁")
        self.btn_eye.setObjectName("IosPillBtn")
        self.btn_eye.setFixedWidth(40)
        self.btn_eye.clicked.connect(self._toggle_key_visibility)
        key_row.addWidget(self.btn_eye)
        sb_layout.addLayout(key_row)

        # Banner Inferior (Lower Third)
        lbl_banner = QLabel("Texto / Banner no Rodapé")
        lbl_banner.setObjectName("FieldLabel")
        sb_layout.addWidget(lbl_banner)

        self.input_banner_title = QLineEdit("AO VIVO NO YOUTUBE")
        self.input_banner_title.setPlaceholderText("Título principal do banner")
        sb_layout.addWidget(self.input_banner_title)

        self.input_banner_sub = QLineEdit("Transmissão via StreamBridge iOS")
        self.input_banner_sub.setPlaceholderText("Subtítulo / @seu_canal")
        sb_layout.addWidget(self.input_banner_sub)

        # Log da Ponte
        lbl_log = QLabel("Atividade da Ponte")
        lbl_log.setObjectName("FieldLabel")
        sb_layout.addWidget(lbl_log)

        self.log_box = QTextEdit()
        self.log_box.setObjectName("LogConsole")
        self.log_box.setReadOnly(True)
        sb_layout.addWidget(self.log_box, stretch=1)

        center_layout.addWidget(sidebar_card, stretch=3)
        main_layout.addWidget(center_container, stretch=1)

        # 3. DOCK INFERIOR ESTILO CENTRAL DE CONTROLE iOS (3 CARTÕES)
        dock_container = QWidget()
        dock_layout = QHBoxLayout(dock_container)
        dock_layout.setContentsMargins(16, 0, 16, 16)
        dock_layout.setSpacing(14)

        # Cartão 1: Fontes de Vídeo
        card_sources = QFrame()
        card_sources.setObjectName("IosCard")
        src_layout = QVBoxLayout(card_sources)
        src_layout.setContentsMargins(14, 12, 14, 12)
        src_layout.setSpacing(10)

        src_header = QHBoxLayout()
        lbl_src = QLabel("FONTES DE VÍDEO")
        lbl_src.setObjectName("SectionHeader")
        src_header.addWidget(lbl_src)
        src_header.addStretch()

        lbl_pip = QLabel("Canto PiP:")
        lbl_pip.setStyleSheet("color: #8E8E93; font-size: 11px;")
        src_header.addWidget(lbl_pip)

        self.combo_pip = QComboBox()
        self.combo_pip.addItems(["Inf. Direito", "Inf. Esquerdo", "Sup. Direito", "Sup. Esquerdo"])
        src_header.addWidget(self.combo_pip)
        src_layout.addLayout(src_header)

        tiles_row = QHBoxLayout()
        tiles_row.setSpacing(8)

        self.btn_cam = self._create_source_tile("📷\nCâmera", self.toggle_camera)
        self.btn_screen = self._create_source_tile("🖥\nTela / Janela", self.open_capture_picker)
        self.btn_media = self._create_source_tile("🎬\nMídia", self.toggle_media_source)
        self.btn_pip = self._create_source_tile("⧉\nModo PiP", self.toggle_pip, active=True)
        self.btn_banner = self._create_source_tile("🔤\nBanner", self.toggle_banner)

        tiles_row.addWidget(self.btn_cam)
        tiles_row.addWidget(self.btn_screen)
        tiles_row.addWidget(self.btn_media)
        tiles_row.addWidget(self.btn_pip)
        tiles_row.addWidget(self.btn_banner)
        src_layout.addLayout(tiles_row)

        dock_layout.addWidget(card_sources, stretch=5)

        # Cartão 2: Mixer de Áudio
        card_audio = QFrame()
        card_audio.setObjectName("IosCard")
        aud_layout = QVBoxLayout(card_audio)
        aud_layout.setContentsMargins(14, 12, 14, 12)
        aud_layout.setSpacing(10)

        aud_header = QHBoxLayout()
        lbl_aud = QLabel("ÁUDIO DA LIVE")
        lbl_aud.setObjectName("SectionHeader")
        aud_header.addWidget(lbl_aud)
        aud_header.addStretch()

        self.lbl_db = QLabel("-∞ dB")
        self.lbl_db.setStyleSheet("color: #8E8E93; font-size: 11px; font-family: monospace;")
        aud_header.addWidget(self.lbl_db)
        aud_layout.addLayout(aud_header)

        # Resumo explícito do que entra na transmissão (fonte, estado, mix).
        self.lbl_audio_mix = QLabel()
        self.lbl_audio_mix.setWordWrap(True)
        aud_layout.addWidget(self.lbl_audio_mix)

        # Três fontes de áudio, mesmo padrão visual: nome + Ligado/Desligado.
        aud_buttons = QHBoxLayout()
        aud_buttons.setSpacing(8)

        self.btn_mic = QPushButton("🎙 Microfone\nDesligado")
        self.btn_mic.setObjectName("SourceTile")
        self.btn_mic.setCursor(Qt.PointingHandCursor)
        self.btn_mic.clicked.connect(self.toggle_mic)
        aud_buttons.addWidget(self.btn_mic, stretch=1)

        self.btn_sys_audio = QPushButton("🌐 Navegador\nDesligado")
        self.btn_sys_audio.setObjectName("SourceTile")
        self.btn_sys_audio.setCursor(Qt.PointingHandCursor)
        self.btn_sys_audio.clicked.connect(self.toggle_sys_audio)
        aud_buttons.addWidget(self.btn_sys_audio, stretch=1)

        self.btn_media_audio = QPushButton("🎬 Mídia\nDesligado")
        self.btn_media_audio.setObjectName("SourceTile")
        self.btn_media_audio.setCursor(Qt.PointingHandCursor)
        self.btn_media_audio.clicked.connect(self.toggle_media_audio)
        aud_buttons.addWidget(self.btn_media_audio, stretch=1)

        aud_layout.addLayout(aud_buttons)

        self.vu_meter = VUMeterWidget()
        aud_layout.addWidget(self.vu_meter)

        gain_row = QHBoxLayout()
        gain_row.setSpacing(8)
        self.lbl_gain = QLabel("Ganho do mic:")
        self.lbl_gain.setStyleSheet("color: #8E8E93; font-size: 11px;")
        gain_row.addWidget(self.lbl_gain)

        self.slider_gain = QSlider(Qt.Horizontal)
        self.slider_gain.setRange(0, 150)
        self.slider_gain.setValue(100)
        self.slider_gain.valueChanged.connect(
            lambda v: setattr(self, "mic_gain", v / 100.0))
        self.slider_gain.sliderReleased.connect(self._on_gain_released)
        gain_row.addWidget(self.slider_gain, stretch=1)
        aud_layout.addLayout(gain_row)

        sink_row = QHBoxLayout()
        sink_row.setSpacing(8)
        self.lbl_sink = QLabel("Navegador vem de:")
        self.lbl_sink.setStyleSheet("color: #8E8E93; font-size: 11px;")
        sink_row.addWidget(self.lbl_sink)

        self.combo_sink = QComboBox()
        self.combo_sink.addItem("Padrão do sistema", "default")
        self.combo_sink.currentIndexChanged.connect(self._on_sink_changed)
        sink_row.addWidget(self.combo_sink, stretch=1)
        self.btn_refresh_sink = QPushButton("⟳")
        self.btn_refresh_sink.setObjectName("IosPillBtn")
        self.btn_refresh_sink.setFixedWidth(38)
        self.btn_refresh_sink.setToolTip("Atualizar lista de saídas/apps tocando")
        self.btn_refresh_sink.setCursor(Qt.PointingHandCursor)
        self.btn_refresh_sink.clicked.connect(self._on_refresh_sink_clicked)
        sink_row.addWidget(self.btn_refresh_sink)
        aud_layout.addLayout(sink_row)

        dock_layout.addWidget(card_audio, stretch=4)

        # Cartão 3: Controles de Transmissão
        card_ctrl = QFrame()
        card_ctrl.setObjectName("IosCard")
        ctrl_layout = QVBoxLayout(card_ctrl)
        ctrl_layout.setContentsMargins(14, 12, 14, 12)
        ctrl_layout.setSpacing(8)

        lbl_ctrl = QLabel("TRANSMISSÃO")
        lbl_ctrl.setObjectName("SectionHeader")
        ctrl_layout.addWidget(lbl_ctrl)

        self.btn_stream = QPushButton("▶  Iniciar Transmissão")
        self.btn_stream.setObjectName("LiveActionBtn")
        self.btn_stream.setProperty("streaming", False)
        self.btn_stream.setCursor(Qt.PointingHandCursor)
        self.btn_stream.clicked.connect(self.toggle_stream)
        ctrl_layout.addWidget(self.btn_stream)

        self.btn_record = QPushButton("●  Gravar Backup Local")
        self.btn_record.setObjectName("IosPillBtn")
        self.btn_record.setProperty("recording", False)
        self.btn_record.setCursor(Qt.PointingHandCursor)
        self.btn_record.clicked.connect(self.toggle_recording)
        ctrl_layout.addWidget(self.btn_record)

        dock_layout.addWidget(card_ctrl, stretch=3)
        main_layout.addWidget(dock_container)

    def _create_source_tile(self, text: str, callback, active: bool = False) -> QPushButton:
        btn = QPushButton(text)
        btn.setObjectName("SourceTile")
        btn.setProperty("active", active)
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(callback)
        return btn

    def _refresh_widget_style(self, widget: QWidget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    # =========================================================================
    # LOGS E CONTROLES DA INTERFACE
    # =========================================================================
    def log(self, message: str, color: str = "#98989D"):
        self.signals.log_message.emit(message, color)

    def _append_log_ui(self, message: str, color: str):
        ts = time.strftime("%H:%M:%S")
        self.log_box.append(f'<span style="color:#636366;">[{ts}]</span> <span style="color:{color};">{message}</span>')

    def _toggle_key_visibility(self):
        if self.input_key.echoMode() == QLineEdit.Password:
            self.input_key.setEchoMode(QLineEdit.Normal)
        else:
            self.input_key.setEchoMode(QLineEdit.Password)

    def _on_pip_corner_changed(self, text: str):
        self.pip_corner = text

    def _on_banner_text_changed(self, *_args):
        # Chamado na GUI thread; threads de video leem so os atributos.
        self.banner_title = self.input_banner_title.text()
        self.banner_sub = self.input_banner_sub.text()

    def _on_resolution_changed(self, index: int):
        if self.is_streaming:
            # Trocar o tamanho no meio da live quebra o pipe rawvideo do FFmpeg
            # (ele espera o tamanho antigo) e congela/corrompe a transmissão.
            self.log("Pare a transmissão antes de trocar a resolução.", "#FFD60A")
            self.combo_res.blockSignals(True)
            self.combo_res.setCurrentIndex(self._res_index)
            self.combo_res.blockSignals(False)
            return
        self._res_index = index
        if index == 1:
            self.width_px, self.height_px = 1920, 1080
        else:
            self.width_px, self.height_px = 1280, 720
        self.log(f"Resolução ajustada para {self.width_px}×{self.height_px}.", "#0A84FF")

    def toggle_camera(self):
        if self.cam_active:
            self.cam_active = False
            if self.cap is not None:
                self.cap.release()
                self.cap = None
            self.btn_cam.setProperty("active", False)
            self._refresh_widget_style(self.btn_cam)
            self.log("Câmera desativada.")
            return

        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            cap.set(cv2.CAP_PROP_FPS, 30)
            # Buffer de 1 quadro: sem isso a webcam acumula quadros atrasados
            # e read() devolve imagem velha (live com lag/congelamento).
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            self.cap = cap
            self.cam_active = True
            self.btn_cam.setProperty("active", True)
            self._refresh_widget_style(self.btn_cam)
            self.log("Câmera física conectada.", "#30D158")
            return

        cap.release()
        self.cap = None
        self.cam_active = True
        self.btn_cam.setProperty("active", True)
        self._refresh_widget_style(self.btn_cam)
        self.log("Webcam física não detectada — Câmera Virtual ativada.", "#FFD60A")

    def _list_open_windows(self):
        """Lista janelas abertas e abas do navegador no Linux (wmctrl/xwininfo) ou Windows."""
        windows = []
        if sys.platform.startswith("linux"):
            # Tenta wmctrl -lG (fornece ID, desktop, X, Y, W, H, host, título)
            if shutil.which("wmctrl"):
                try:
                    out = subprocess.check_output(["wmctrl", "-lG"], text=True, stderr=subprocess.DEVNULL)
                    for line in out.splitlines():
                        parts = line.split(None, 7)
                        if len(parts) >= 8:
                            win_id, desk, x, y, w, h, _host, title = parts
                            if desk != "-1" and int(w) > 80 and int(h) > 80 and "StreamBridge" not in title:
                                windows.append({
                                    "id": win_id,
                                    "title": title.strip(),
                                    "x": int(x),
                                    "y": int(y),
                                    "w": int(w),
                                    "h": int(h),
                                })
                except Exception:
                    pass
            # Fallback para xwininfo -root -tree
            if not windows and shutil.which("xwininfo"):
                try:
                    out = subprocess.check_output(["xwininfo", "-root", "-tree"], text=True, stderr=subprocess.DEVNULL)
                    for line in out.splitlines():
                        line = line.strip()
                        if '"' in line and "+" in line:
                            try:
                                win_id = line.split()[0]
                                title = line.split('"')[1]
                                geom_part = line.split('"')[2].strip().split()[0]
                                size_part, pos_part = geom_part.split("+", 1)
                                w_str, h_str = size_part.split("x")
                                x_str, y_str = pos_part.split("+")
                                w_val, h_val = int(w_str), int(h_str)
                                if title and w_val > 120 and h_val > 120 and "StreamBridge" not in title:
                                    windows.append({
                                        "id": win_id,
                                        "title": title,
                                        "x": int(x_str),
                                        "y": int(y_str),
                                        "w": w_val,
                                        "h": h_val,
                                    })
                            except Exception:
                                continue
                except Exception:
                    pass
        elif sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes

                user32 = ctypes.windll.user32
                EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

                def foreach_window(hwnd, _lparam):
                    if user32.IsWindowVisible(hwnd):
                        length = user32.GetWindowTextLengthW(hwnd)
                        if length > 0:
                            buff = ctypes.create_unicode_buffer(length + 1)
                            user32.GetWindowTextW(hwnd, buff, length + 1)
                            title = buff.value
                            rect = wintypes.RECT()
                            user32.GetWindowRect(hwnd, ctypes.byref(rect))
                            w_val = rect.right - rect.left
                            h_val = rect.bottom - rect.top
                            if w_val > 100 and h_val > 100 and "StreamBridge" not in title:
                                windows.append({
                                    "id": int(hwnd),
                                    "title": title,
                                    "x": rect.left,
                                    "y": rect.top,
                                    "w": w_val,
                                    "h": h_val,
                                })
                    return True

                user32.EnumWindows(EnumWindowsProc(foreach_window), 0)
            except Exception:
                pass
        return windows

    def _capture_thumbnail_pixmap(self, mode: str, payload, thumb_w: int = 240, thumb_h: int = 135) -> QPixmap:
        """Captura uma miniatura ao vivo do monitor ou da janela/aba especificada."""
        if HAS_MSS:
            try:
                with mss.mss() as sct:
                    if mode == "monitor":
                        idx = min(payload, len(sct.monitors) - 1)
                        mon = sct.monitors[max(1, idx)]
                        shot = sct.grab(mon)
                    else:
                        region = {
                            "left": max(0, payload["x"]),
                            "top": max(0, payload["y"]),
                            "width": max(16, payload["w"]),
                            "height": max(16, payload["h"]),
                        }
                        shot = sct.grab(region)
                    bgr = np.array(shot)[:, :, :3]
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    h, w, ch = rgb.shape
                    qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
                    return QPixmap.fromImage(qimg).scaled(
                        thumb_w, thumb_h, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
            except Exception:
                pass

        # Fallback visual caso mss não esteja instalado
        fallback = QPixmap(thumb_w, thumb_h)
        fallback.fill(QColor("#121214"))
        return fallback

    def open_capture_picker(self):
        """Abre seletor estilo iOS/macOS com grade de miniaturas ao vivo em tempo real.

        Ao trocar de fonte, a seleção atual CONTINUA valendo (tela/janela e
        pipe seguem rodando) ate o clique em "Compartilhar Selecionado";
        Cancelar nao muda nada, e "Parar compartilhamento" desliga de vez.
        """
        trocando_fonte = self.screen_active

        dlg = QDialog(self)
        dlg.setWindowTitle("Escolher Fonte de Tela, Janela ou Aba")
        dlg.resize(820, 560)
        dlg.setStyleSheet(IOS_DARK_QSS + """
            QDialog { background-color: #1C1C1E; color: #F5F5F7; }
            QTabWidget::pane { border: 1px solid #2C2C2E; border-radius: 14px; background: #121214; }
            QTabBar::tab { background: #2C2C2E; color: #AEAEB2; padding: 8px 18px; border-top-left-radius: 10px; border-top-right-radius: 10px; margin-right: 4px; font-weight: 600; }
            QTabBar::tab:selected { background: #0A84FF; color: #FFFFFF; }
            QScrollArea { border: none; background: transparent; }
            QWidget#GridContainer { background: transparent; }
            QFrame#ThumbCard {
                background-color: #1C1C1E;
                border: 2px solid #2C2C2E;
                border-radius: 14px;
            }
            QFrame#ThumbCard:hover {
                border: 2px solid #48484A;
                background-color: #242426;
            }
            QFrame#ThumbCard[selected="true"] {
                border: 2px solid #0A84FF;
                background-color: #1A2B3C;
            }
        """)

        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        hdr_row = QHBoxLayout()
        hdr_texto = "Selecione a Tela, Janela ou Aba do Navegador:"
        if trocando_fonte:
            hdr_texto += " (a atual continua até você clicar Compartilhar)"
        hdr = QLabel(hdr_texto)
        hdr.setStyleSheet("font-size: 15px; font-weight: 700; color: #FFFFFF;")
        hdr_row.addWidget(hdr)
        hdr_row.addStretch()

        live_pill = QLabel("● PREVIEW AO VIVO")
        live_pill.setStyleSheet(
            "background-color: #1A3324; color: #30D158; border-radius: 10px; padding: 4px 10px; font-size: 11px; font-weight: 700;"
        )
        hdr_row.addWidget(live_pill)
        layout.addLayout(hdr_row)

        tabs = QTabWidget()
        selected_choice = {"mode": None, "payload": None}
        all_cards = []  # lista de dicts: {"card", "thumb_lbl", "mode", "payload"}

        def _select_card(target_card, mode, payload):
            selected_choice["mode"] = mode
            selected_choice["payload"] = payload
            for item in all_cards:
                is_sel = item["card"] is target_card
                item["card"].setProperty("selected", is_sel)
                self._refresh_widget_style(item["card"])

        def _build_thumbnail_grid(items_list):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            container = QWidget()
            container.setObjectName("GridContainer")
            grid = QGridLayout(container)
            grid.setContentsMargins(12, 12, 12, 12)
            grid.setSpacing(12)

            cols = 3
            for idx, (mode, payload, title_text, badge_text) in enumerate(items_list):
                card = QFrame()
                card.setObjectName("ThumbCard")
                card.setProperty("selected", False)
                card.setCursor(Qt.PointingHandCursor)
                card.setFixedSize(242, 184)

                c_layout = QVBoxLayout(card)
                c_layout.setContentsMargins(8, 8, 8, 8)
                c_layout.setSpacing(6)

                thumb_lbl = QLabel()
                thumb_lbl.setFixedSize(222, 125)
                thumb_lbl.setAlignment(Qt.AlignCenter)
                thumb_lbl.setStyleSheet("background-color: #000000; border-radius: 8px;")
                thumb_lbl.setPixmap(self._capture_thumbnail_pixmap(mode, payload, 222, 125))
                c_layout.addWidget(thumb_lbl)

                title_lbl = QLabel(f"{badge_text} {title_text}")
                title_lbl.setStyleSheet("color: #F5F5F7; font-size: 11px; font-weight: 600;")
                title_lbl.setWordWrap(False)
                c_layout.addWidget(title_lbl)

                # Eventos de clique e duplo clique no cartão
                def _make_handlers(c=card, m=mode, p=payload):
                    def on_press(_ev):
                        _select_card(c, m, p)
                    def on_double(_ev):
                        _select_card(c, m, p)
                        _confirm_selection()
                    return on_press, on_double

                press_fn, dbl_fn = _make_handlers()
                card.mousePressEvent = press_fn
                card.mouseDoubleClickEvent = dbl_fn

                all_cards.append({
                    "card": card,
                    "thumb_lbl": thumb_lbl,
                    "mode": mode,
                    "payload": payload,
                })
                grid.addWidget(card, idx // cols, idx % cols)

            grid.setRowStretch((len(items_list) // cols) + 1, 1)
            scroll.setWidget(container)
            return scroll

        # Preparar itens da Aba 1: Monitores (Tela Inteira)
        monitor_items = []
        if HAS_MSS:
            with mss.mss() as sct:
                for idx, mon in enumerate(sct.monitors[1:], start=1):
                    monitor_items.append(
                        ("monitor", idx, f"Monitor {idx} ({mon['width']}×{mon['height']})", "🖥")
                    )
        else:
            monitor_items.append(("monitor", 1, "Monitor Principal", "🖥"))

        tab_monitors = _build_thumbnail_grid(monitor_items)
        tabs.addTab(tab_monitors, f"Tela Inteira ({len(monitor_items)})")

        # Preparar itens da Aba 2: Janelas e Abas do Navegador
        open_wins = self._list_open_windows()
        browser_keywords = ("chrome", "firefox", "edge", "brave", "opera", "safari", "youtube", "chromium")
        window_items = []
        for win in open_wins:
            low = win["title"].lower()
            is_browser = any(k in low for k in browser_keywords)
            badge = "🌐" if is_browser else "🪟"
            short_t = win["title"][:28] + ("…" if len(win["title"]) > 28 else "")
            window_items.append(("window", win, short_t, badge))

        if window_items:
            tab_windows = _build_thumbnail_grid(window_items)
        else:
            empty_box = QWidget()
            eb_layout = QVBoxLayout(empty_box)
            empty_lbl = QLabel(
                "Nenhuma janela externa detectada.\n(No Linux, instale 'sudo apt install wmctrl' para listar janelas e abas)"
            )
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setStyleSheet("color: #8E8E93; font-size: 13px;")
            eb_layout.addWidget(empty_lbl)
            tab_windows = empty_box

        tabs.addTab(tab_windows, f"Janelas / Abas ({len(window_items)})")
        layout.addWidget(tabs)

        # Pré-seleção: a fonte atual (se houver) já vem marcada; senão, a primeira.
        alvo = None
        if trocando_fonte:
            for item in all_cards:
                if item["mode"] != self.capture_mode:
                    continue
                if self.capture_mode == "monitor" and item["payload"] == self.selected_monitor_idx:
                    alvo = item
                    break
                if (self.capture_mode == "window" and self.selected_window_info
                        and str(item["payload"].get("id")) == str(self.selected_window_info.get("id"))):
                    alvo = item
                    break
            if alvo is not None:
                tabs.setCurrentIndex(0 if alvo["mode"] == "monitor" else 1)
        if alvo is None and all_cards:
            alvo = all_cards[0]
        if alvo is not None:
            _select_card(alvo["card"], alvo["mode"], alvo["payload"])

        # Timer em tempo real para atualizar as miniaturas enquanto o seletor estiver aberto
        thumb_timer = QTimer(dlg)

        def _update_live_thumbnails():
            active_tab = tabs.currentIndex()
            for item in all_cards:
                if (active_tab == 0 and item["mode"] == "monitor") or (
                    active_tab == 1 and item["mode"] == "window"
                ):
                    pix = self._capture_thumbnail_pixmap(item["mode"], item["payload"], 222, 125)
                    item["thumb_lbl"].setPixmap(pix)

        thumb_timer.timeout.connect(_update_live_thumbnails)
        thumb_timer.start(350)  # Atualiza miniaturas ~3x por segundo em tempo real

        # Botões inferiores
        btn_row = QHBoxLayout()
        self.chk_crop_tabs = QPushButton("✂ Recortar Barra de Abas (Apenas Conteúdo)")
        self.chk_crop_tabs.setObjectName("SourceTile")
        self.chk_crop_tabs.setProperty("active", self.crop_browser_chrome)
        self.chk_crop_tabs.setCursor(Qt.PointingHandCursor)

        def _toggle_crop_tabs():
            self.crop_browser_chrome = not self.crop_browser_chrome
            self.chk_crop_tabs.setProperty("active", self.crop_browser_chrome)
            self._refresh_widget_style(self.chk_crop_tabs)

        self.chk_crop_tabs.clicked.connect(_toggle_crop_tabs)

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.setObjectName("IosPillBtn")
        btn_cancel.clicked.connect(dlg.reject)

        btn_confirm = QPushButton("Compartilhar Selecionado")
        btn_confirm.setObjectName("LiveActionBtn")
        btn_confirm.setStyleSheet(
            "background-color: #0A84FF; color: white; border-radius: 12px; padding: 9px 18px; font-weight: 700;"
        )

        def _confirm_selection():
            mode = selected_choice["mode"]
            payload = selected_choice["payload"]
            if not mode:
                return
            self.capture_mode = mode
            if mode == "monitor":
                self.selected_monitor_idx = payload
                self.selected_window_info = None
                self._start_monitor_pipe()
                self.btn_screen.setText(f"🖥\nMonitor {payload}")
                self.log(f"Compartilhando Monitor {payload} (Tela Inteira).", "#30D158")
            else:
                self.selected_window_info = payload
                self._start_window_pipe(payload)
                short_name = payload["title"][:14] + ("…" if len(payload["title"]) > 14 else "")
                self.btn_screen.setText(f"🪟\n{short_name}")
                self.log(f"Capturando janela/aba isolada: {payload['title']}", "#30D158")

            self.screen_active = True
            self.btn_screen.setProperty("active", True)
            self._refresh_widget_style(self.btn_screen)
            dlg.accept()

        btn_confirm.clicked.connect(_confirm_selection)

        if trocando_fonte:
            btn_stop_share = QPushButton("Parar compartilhamento")
            btn_stop_share.setObjectName("IosPillBtn")

            def _stop_sharing():
                self.screen_active = False
                self._stop_window_pipe()
                self.btn_screen.setProperty("active", False)
                self.btn_screen.setText("🖥\nTela / Janela")
                self._refresh_widget_style(self.btn_screen)
                self.log("Captura de tela/janela encerrada.", "#FF9F0A")
                dlg.accept()

            btn_stop_share.clicked.connect(_stop_sharing)
        else:
            btn_stop_share = None

        btn_row.addWidget(self.chk_crop_tabs)
        if btn_stop_share is not None:
            btn_row.addWidget(btn_stop_share)
        btn_row.addStretch()
        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_confirm)
        layout.addLayout(btn_row)

        if trocando_fonte:
            self.log("Trocando fonte: a tela atual continua até você clicar Compartilhar "
                     "(Cancelar mantém tudo como está).", "#0A84FF")
        dlg.exec()
        thumb_timer.stop()

    def toggle_media_source(self):
        """Seleciona um arquivo de vídeo (.mp4/.mkv/.webm/.mov) ou imagem (.png/.jpg) para transmitir."""
        if self.media_active:
            tinha_audio = self.media_audio_active and self.media_has_audio
            self.media_active = False
            self.media_has_audio = False
            if self.media_cap is not None:
                self.media_cap.release()
                self.media_cap = None
            self.media_static_bgr = None
            self.btn_media.setProperty("active", False)
            self.btn_media.setText("🎬\nMídia")
            self._refresh_widget_style(self.btn_media)
            self._refresh_media_audio_tile()
            self.log("Fonte de mídia desativada.")
            if tinha_audio:
                self._audio_changed_restart("Áudio da mídia")
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar Vídeo ou Imagem para Transmissão",
            "",
            "Mídia (*.mp4 *.mkv *.webm *.mov *.avi *.png *.jpg *.jpeg *.bmp);;Todos os arquivos (*)",
        )
        if not file_path:
            return

        lower = file_path.lower()
        if lower.endswith((".png", ".jpg", ".jpeg", ".bmp", ".webp")):
            img = cv2.imread(file_path)
            if img is None:
                QMessageBox.warning(self, "Erro na Mídia", "Não foi possível abrir esta imagem.")
                return
            self.media_static_bgr = img
            self.media_cap = None
            self.media_has_audio = False
        else:
            cap = cv2.VideoCapture(file_path)
            if not cap.isOpened():
                QMessageBox.warning(self, "Erro na Mídia", "Não foi possível abrir este arquivo de vídeo.")
                return
            self.media_cap = cap
            self.media_static_bgr = None
            self.media_has_audio = self._probe_media_audio(file_path)

        self.media_file_path = file_path
        self.media_active = True
        short_name = file_path.split("/")[-1].split("\\")[-1][:13]
        self.btn_media.setText(f"🎬\n{short_name}")
        self.btn_media.setProperty("active", True)
        self._refresh_widget_style(self.btn_media)
        self._refresh_media_audio_tile()
        audio_msg = " (com trilha de áudio)" if self.media_has_audio else " (sem trilha de áudio)"
        self.log(f"Mídia carregada: {file_path}{audio_msg}", "#30D158")
        if self.media_audio_active and self.media_has_audio:
            self._audio_changed_restart("Áudio da mídia")

    def _probe_media_audio_ffmpeg(self, path: str) -> bool:
        """Fallback sem ffprobe (ex.: Windows só com ffmpeg.exe): lê o -i do FFmpeg."""
        if not self.ffmpeg_path:
            return False
        try:
            r = subprocess.run([self.ffmpeg_path, "-hide_banner", "-i", path],
                               capture_output=True, text=True, timeout=10)
            return " Audio:" in (r.stderr or "")
        except Exception:
            return False

    def _probe_media_audio(self, path: str) -> bool:
        """O arquivo de mídia tem trilha de áudio? (ffprobe rápido; fallback ffmpeg)"""
        ffprobe = shutil.which("ffprobe")
        if not ffprobe and self.ffmpeg_path:
            cand = self.ffmpeg_path.replace("ffmpeg", "ffprobe")
            if os.path.isfile(cand):
                ffprobe = cand
        if ffprobe:
            try:
                out = subprocess.check_output(
                    [ffprobe, "-v", "error", "-select_streams", "a",
                     "-show_entries", "stream=index", "-of", "csv=p=0", path],
                    text=True, timeout=5, stderr=subprocess.DEVNULL)
                return bool(out.strip())
            except Exception:
                pass
        return self._probe_media_audio_ffmpeg(path)

    def _set_audio_btn(self, btn, icone: str, nome: str, texto_estado: str, ligado: bool):
        btn.setText(f"{icone} {nome}\n{texto_estado}")
        btn.setProperty("active", ligado)
        self._refresh_widget_style(btn)

    def _refresh_audio_buttons(self):
        """Estados visuais das 3 fontes + resumo do mix (fonte única de verdade)."""
        midia_efetiva = self.media_audio_active and self.media_active and self.media_has_audio
        self._set_audio_btn(self.btn_mic, "🎙", "Microfone",
                            "Ligado" if self.mic_active else "Desligado", self.mic_active)
        self._set_audio_btn(self.btn_sys_audio, "🌐", "Navegador",
                            "Ligado" if self.sys_audio_active else "Desligado", self.sys_audio_active)
        if midia_efetiva:
            estado_mid, ligado_mid = "Ligado", True
        elif self.media_audio_active:
            estado_mid, ligado_mid = "Sem áudio", False
        else:
            estado_mid, ligado_mid = "Desligado", False
        self._set_audio_btn(self.btn_media_audio, "🎬", "Mídia", estado_mid, ligado_mid)

        # Controles só fazem sentido com a fonte ligada (cinza = desligado).
        self.slider_gain.setEnabled(self.mic_active)
        self.lbl_gain.setEnabled(self.mic_active)
        self.combo_sink.setEnabled(self.sys_audio_active)
        self.lbl_sink.setEnabled(self.sys_audio_active)
        self.btn_refresh_sink.setEnabled(self.sys_audio_active)

        fontes = []
        if self.mic_active:
            fontes.append("Microfone")
        if self.sys_audio_active:
            fontes.append("Navegador/Player")
        if midia_efetiva:
            fontes.append("Mídia (arquivo)")
        if fontes:
            self.lbl_audio_mix.setText(f"● Som da live: {' + '.join(fontes)}")
            self.lbl_audio_mix.setStyleSheet(
                "color: #30D158; font-size: 12px; font-weight: 600;")
        else:
            self.lbl_audio_mix.setText("○ Live muda: ligue Microfone, Navegador ou Mídia")
            self.lbl_audio_mix.setStyleSheet(
                "color: #FF9F0A; font-size: 12px; font-weight: 600;")
            self.vu_meter.set_level(0.0)
            self.lbl_db.setText("-∞ dB")

    def _refresh_media_audio_tile(self):
        self._refresh_audio_buttons()

    def toggle_media_audio(self):
        tinha_audio = self.media_active and self.media_has_audio
        self.media_audio_active = not self.media_audio_active
        self._refresh_media_audio_tile()
        if self.media_audio_active:
            if self.media_has_audio:
                self.log("Mídia LIGADA (trilha do arquivo vai ao ar).", "#30D158")
            else:
                self.log("Mídia ligada, mas nenhum arquivo com áudio carregado — use 🎬 Mídia.", "#FFD60A")
        else:
            self.log("Mídia DESLIGADA (trilha do arquivo não vai ao ar).")
        if tinha_audio:
            self._audio_changed_restart("Áudio da mídia")

    def toggle_pip(self):
        self.pip_enabled = not self.pip_enabled
        self.btn_pip.setProperty("active", self.pip_enabled)
        self._refresh_widget_style(self.btn_pip)

    def toggle_banner(self):
        self.banner_active = not self.banner_active
        self.btn_banner.setProperty("active", self.banner_active)
        self._refresh_widget_style(self.btn_banner)

    def _pulse_source_name(self) -> str:
        try:
            out = subprocess.check_output(
                ["pactl", "get-default-source"], text=True, timeout=3).strip()
            if out:
                return out
        except Exception:
            pass
        return "@DEFAULT_SOURCE@"

    # ------------------------------------------------------------------
    # Áudio no Windows: microfone via DirectShow, som do navegador/player
    # via WASAPI loopback do endpoint de saída (mesmo grafo de mixagem).
    # ------------------------------------------------------------------
    def _win_list_devices(self, kind: str):
        cache = getattr(self, "_win_devices_cache", None)
        if cache is None:
            self._win_devices_cache = cache = {}
        if kind in cache:
            return cache[kind]
        resultado = {"audio": [], "video": [], "output": [], "input": [], "all": []}
        if self.ffmpeg_path:
            try:
                r = subprocess.run(
                    [self.ffmpeg_path, "-hide_banner", "-list_devices", "true",
                     "-f", kind, "-i", "dummy"],
                    capture_output=True, text=True, timeout=15)
                texto = (r.stderr or "") + (r.stdout or "")
                secao = None
                for linha in texto.splitlines():
                    low = linha.lower()
                    if "audio devices" in low:
                        secao = "audio"
                    elif "video devices" in low:
                        secao = "video"
                    m = re.search(r'"([^"]+)"\s*\(([^)]+)\)', linha)
                    if not m:
                        continue
                    nome, tipo = m.group(1), m.group(2).lower()
                    if nome in resultado["all"]:
                        continue
                    resultado["all"].append(nome)
                    if "audio" in tipo:
                        resultado["audio"].append(nome)
                    elif "video" in tipo:
                        resultado["video"].append(nome)
                    elif "out" in tipo or "render" in tipo or "speaker" in tipo:
                        resultado["output"].append(nome)
                    elif "in" in tipo or "capture" in tipo or "mic" in tipo:
                        resultado["input"].append(nome)
                    elif secao in ("audio", "video"):
                        resultado[secao].append(nome)
                    elif kind == "dshow":
                        resultado["audio"].append(nome)
                    # wasapi sem classificação: fica só em "all" (fallback trata)
            except Exception:
                pass
        cache[kind] = resultado
        return resultado

    def _win_endpoint_names(self, capture: bool):
        """Nomes amigáveis WASAPI via registro (fallback de enumeração no Windows)."""
        try:
            import winreg
        except Exception:
            return []
        chave = "Capture" if capture else "Render"
        nomes = []
        try:
            base = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                rf"SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Device\{chave}")
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(base, i)
                except OSError:
                    break
                i += 1
                try:
                    dev = winreg.OpenKey(base, sub)
                    estado, _ = winreg.QueryValueEx(dev, "DeviceState")
                    if estado != 1:
                        continue
                    props = winreg.OpenKey(dev, "Properties")
                    nome, _ = winreg.QueryValueEx(
                        props, "{b3f8fa53-0004-438e-9003-51a46e139bfc},6")
                    if nome:
                        nomes.append(nome)
                except Exception:
                    continue
        except Exception:
            pass
        return nomes

    def _win_mic_device(self):
        lst = self._win_list_devices("dshow")["audio"]
        if not lst:
            lst = self._win_list_devices("wasapi")["input"]
        if not lst:
            lst = self._win_endpoint_names(capture=True)
        return lst[0] if lst else None

    def _win_mic_spec(self):
        """(kind, nome) p/ gravar o mic no Windows: DirectShow ou WASAPI."""
        lst = self._win_list_devices("dshow")["audio"]
        if lst:
            return ("dshow", lst[0])
        lst = self._win_list_devices("wasapi")["input"] or self._win_endpoint_names(capture=True)
        if lst:
            return ("wasapi", lst[0])
        return None

    def _win_speakers(self):
        res = self._win_list_devices("wasapi")
        if res["output"]:
            return res["output"]
        resto = [n for n in res["all"] if n not in res["input"]]
        if resto:
            return resto
        return self._win_endpoint_names(capture=False) or res["all"]

    def _win_speaker_names_for_choice(self):
        speakers = self._win_speakers()
        escolha = self.sys_sink_choice
        if escolha == "all":
            return list(speakers)
        if isinstance(escolha, str) and escolha in speakers:
            return [escolha]
        return speakers[:1]

    def _mic_display_name(self):
        if sys.platform == "win32":
            return self._win_mic_device() or "microfone não encontrado"
        return self._pulse_source_name()

    def _sys_source_names_for_log(self):
        if sys.platform == "win32":
            return self._win_speaker_names_for_choice()
        return self._sys_monitor_names()

    def _refresh_sink_combo_windows(self):
        speakers = self._win_speakers()
        self.combo_sink.blockSignals(True)
        self.combo_sink.clear()
        if not speakers:
            self.combo_sink.addItem("Nenhuma saída WASAPI encontrada", "__none__")
            try:
                self.combo_sink.model().item(0).setEnabled(False)
            except Exception:
                pass
        else:
            for nome in speakers:
                self.combo_sink.addItem(nome, nome)
            self.combo_sink.addItem("Todas as saídas", "all")
        sel = 0
        for i in range(self.combo_sink.count()):
            if self.combo_sink.itemData(i) == self.sys_sink_choice:
                sel = i
                break
        self.combo_sink.setCurrentIndex(sel)
        self.combo_sink.blockSignals(False)

    def _pulse_monitor_name(self):
        try:
            out = subprocess.check_output(
                ["pactl", "get-default-sink"], text=True, timeout=3).strip()
            if out:
                return out + ".monitor"
        except Exception:
            pass
        return None

    def _list_sinks(self):
        """Nomes dos sinks de saída (p/ monitorar o áudio do navegador/player)."""
        try:
            out = subprocess.check_output(
                ["pactl", "list", "short", "sinks"], text=True, timeout=3,
                stderr=subprocess.DEVNULL)
            names = []
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    names.append(parts[1])
            return names
        except Exception:
            return []

    def _list_sink_inputs(self):
        """Streams tocando agora: [{id, app, media, pid, sink}] via pactl.

        Prefere JSON (independente de idioma); fallback p/ texto com headers
        genéricos ("Sink Input #N" / "Entrada do destino #N" conforme locale).
        """
        try:
            out = subprocess.check_output(
                ["pactl", "--format=json", "list", "sink-inputs"],
                text=True, timeout=3, stderr=subprocess.DEVNULL)
            result = []
            for item in json.loads(out):
                props = item.get("properties") or {}
                result.append({
                    "id": item.get("index"),
                    "app": props.get("application.name")
                           or props.get("application.process.binary") or "App",
                    "media": props.get("media.name") or "áudio",
                    "pid": props.get("application.process.id"),
                    "sink": item.get("sink"),
                })
            return result
        except Exception:
            pass
        try:
            out = subprocess.check_output(
                ["pactl", "list", "sink-inputs"], text=True, timeout=3,
                stderr=subprocess.DEVNULL)
        except Exception:
            return []
        result = []
        heads = list(re.finditer(r"(?m)^[^\n]*#(\d+)[ \t]*$", out))
        for i, hm in enumerate(heads):
            block = out[hm.end(): heads[i + 1].start() if i + 1 < len(heads) else len(out)]
            def _prop(key, default=""):
                mm = re.search(rf'{re.escape(key)}\s*=\s*"([^"]*)"', block)
                return mm.group(1) if mm else default
            result.append({
                "id": int(hm.group(1)),
                "app": _prop("application.name") or _prop("application.process.binary") or "App",
                "media": _prop("media.name") or "áudio",
                "pid": _prop("application.process.id"),
                "sink": None,
            })
        return result

    def _default_monitor_list(self):
        mon = self._pulse_monitor_name()
        return [mon] if mon else []

    def _ensure_virtual_sink(self) -> bool:
        if self._virtual_sink in self._list_sinks():
            return True
        try:
            out = subprocess.check_output(
                ["pactl", "load-module", "module-null-sink",
                 f"sink_name={self._virtual_sink}",
                 "sink_properties=device.description=StreamBridgeVirtual"],
                text=True, timeout=5, stderr=subprocess.DEVNULL).strip()
            try:
                self._virtual_module_idx = int(out.splitlines()[0])
            except Exception:
                self._virtual_module_idx = None
            return self._virtual_sink in self._list_sinks()
        except Exception:
            return False

    def _sink_name_by_id(self, sink_id):
        try:
            out = subprocess.check_output(
                ["pactl", "list", "short", "sinks"], text=True, timeout=3,
                stderr=subprocess.DEVNULL)
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] == str(sink_id):
                    return parts[1]
        except Exception:
            pass
        return None

    def _move_app_to_virtual(self, pid, media_hint: str) -> bool:
        """Move o stream do app (pid+media) p/ o sink virtual: só ele é capturado."""
        inputs = self._list_sink_inputs()
        alvo = None
        for inp in inputs:
            if str(inp["pid"]) == str(pid) and (not media_hint or media_hint in inp["media"]):
                alvo = inp
                break
        if alvo is None:
            for inp in inputs:
                if str(inp["pid"]) == str(pid):
                    alvo = inp
                    break
        if alvo is None:
            return False
        orig = None
        try:
            short = subprocess.check_output(
                ["pactl", "list", "short", "sink-inputs"], text=True, timeout=3,
                stderr=subprocess.DEVNULL)
            for line in short.splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[0] == str(alvo["id"]):
                    orig = self._sink_name_by_id(parts[1])
                    break
        except Exception:
            pass
        try:
            r = subprocess.run(
                ["pactl", "move-sink-input", str(alvo["id"]), self._virtual_sink],
                timeout=5, capture_output=True)
            if r.returncode == 0:
                self._moved_sink_inputs.append((alvo["id"], orig))
                return True
        except Exception:
            pass
        return False

    def _restore_moved_sink_inputs(self):
        for iid, orig in self._moved_sink_inputs:
            if orig:
                try:
                    subprocess.run(["pactl", "move-sink-input", str(iid), orig],
                                   timeout=3, capture_output=True)
                except Exception:
                    pass
        self._moved_sink_inputs = []

    def _start_local_loopback(self):
        """Toca o sink virtual nas caixas: você ouve o app isolado normalmente.

        A captura da live lê o monitor do virtual; o loopback só repete p/ a
        saída padrão — sem realimentação (não volta p/ o virtual).
        """
        if self._loopback_module_idx is not None:
            return
        try:
            out = subprocess.check_output(
                ["pactl", "load-module", "module-loopback",
                 f"source={self._virtual_sink}.monitor",
                 "sink=@DEFAULT_SINK@", "latency_msec=120"],
                text=True, timeout=5, stderr=subprocess.DEVNULL).strip()
            self._loopback_module_idx = int(out.splitlines()[0])
        except Exception:
            self._loopback_module_idx = None

    def _stop_local_loopback(self):
        if self._loopback_module_idx is not None:
            try:
                subprocess.run(["pactl", "unload-module", str(self._loopback_module_idx)],
                               timeout=3, capture_output=True)
            except Exception:
                pass
            self._loopback_module_idx = None

    @staticmethod
    def _pretty_sink(name: str) -> str:
        n = name
        for prefix in ("alsa_output.", "bluez_output.", "pipewire_output."):
            if n.startswith(prefix):
                n = n[len(prefix):]
                break
        for suffix in (".analog-stereo", ".hdmi-stereo", ".analog-surround-40",
                       ".stereo", ".mono"):
            if n.endswith(suffix):
                n = n[:-len(suffix)]
                break
        return n.replace("_", " ").replace("-", " ").strip() or name

    def _refresh_sink_combo(self):
        if sys.platform == "win32":
            self._refresh_sink_combo_windows()
            return
        sinks = self._list_sinks()
        padrao = ""
        try:
            padrao = subprocess.check_output(
                ["pactl", "get-default-sink"], text=True, timeout=3,
                stderr=subprocess.DEVNULL).strip()
        except Exception:
            pass
        self.combo_sink.blockSignals(True)
        self.combo_sink.clear()
        self.combo_sink.addItem("Padrão do sistema", "default")
        for nome in sinks:
            rotulo = self._pretty_sink(nome)
            if nome == padrao:
                rotulo += " (padrão)"
            self.combo_sink.addItem(rotulo, nome)
        self.combo_sink.addItem("Todas as saídas", "all")
        # Apps tocando agora: isola SÓ esse stream (ex.: a aba do Meet) no
        # sink virtual, sem capturar as outras abas/apps que estão abertos.
        vistos = set()
        apps = []
        for inp in self._list_sink_inputs():
            chave = (inp["pid"], inp["media"])
            if chave in vistos:
                continue
            vistos.add(chave)
            apps.append(inp)
        if apps:
            sep_idx = self.combo_sink.count()
            self.combo_sink.addItem("— só um app/aba específico —", "__sep__")
            try:
                self.combo_sink.model().item(sep_idx).setEnabled(False)
            except Exception:
                pass
            rotulos = [f"{i['app']} — {i['media']}"[:54] for i in apps]
            for inp, rotulo in zip(apps, rotulos):
                if rotulos.count(rotulo) > 1 and inp["pid"]:
                    rotulo = f"{rotulo} (pid {inp['pid']})"
                self.combo_sink.addItem(rotulo, ("app", inp["pid"], inp["media"]))
        for i in range(self.combo_sink.count()):
            if self.combo_sink.itemData(i) == self.sys_sink_choice:
                self.combo_sink.setCurrentIndex(i)
                break
        self.combo_sink.blockSignals(False)

    def _on_refresh_sink_clicked(self):
        if hasattr(self, "_win_devices_cache"):
            self._win_devices_cache = {}
        self._refresh_sink_combo()

    def _on_sink_changed(self, _index: int):
        dados = self.combo_sink.currentData()
        if dados and dados not in ("__sep__", "__none__"):
            # str: "default"/"all"/nome do sink; tuple ("app", pid, media): app específico
            self.sys_sink_choice = dados
        if self.sys_audio_active:
            self._audio_changed_restart("Áudio do navegador")

    def _sys_monitor_names(self):
        """Monitores PulseAudio a capturar conforme a escolha (sem efeitos colaterais)."""
        escolha = self.sys_sink_choice
        if isinstance(escolha, tuple):
            return [self._virtual_sink + ".monitor"]
        if escolha == "all":
            return [n + ".monitor" for n in self._list_sinks()] or self._default_monitor_list()
        if escolha not in ("default", "", None):
            return [str(escolha) + ".monitor"]
        return self._default_monitor_list()

    def _audio_changed_restart(self, what: str):
        """Áudio entrou/saiu no meio da live: reconecta com a nova configuração."""
        if self.is_streaming:
            self.log(f"{what} alterado — reconectando p/ aplicar (1-2s).", "#0A84FF")
            self.stop_stream()
            self._abr_restart_pending = True
            QTimer.singleShot(600, self._abr_reconnect)

    def _on_gain_released(self):
        if self.is_streaming and abs(self.mic_gain - self._active_mic_gain) > 0.01:
            self._audio_changed_restart("Ganho do microfone")

    def _on_audio_level(self, db: float):
        # Nível RMS real vindo do astats do FFmpeg (não é mais simulado).
        if db is None or math.isnan(db) or math.isinf(db) or db <= -59:
            self.vu_meter.set_level(0.0)
            self.lbl_db.setText("-∞ dB")
            return
        linear = 10 ** (db / 20.0)
        self.vu_meter.set_level(min(1.0, linear * 2.5))
        self.lbl_db.setText(f"{db:.0f} dB")

    def toggle_mic(self):
        self.mic_active = not self.mic_active
        self._refresh_audio_buttons()
        if self.mic_active:
            self.log(f"Microfone LIGADO (vai ao ar): {self._mic_display_name()}", "#30D158")
        else:
            self.log("Microfone DESLIGADO (não vai ao ar).")
        self._audio_changed_restart("Microfone")

    def toggle_sys_audio(self):
        self.sys_audio_active = not self.sys_audio_active
        if self.sys_audio_active:
            self._refresh_sink_combo()
            mons = self._sys_source_names_for_log()
            self._refresh_audio_buttons()
            self.log(f"Navegador/Player LIGADO (vai ao ar): {', '.join(mons) if mons else 'monitor não encontrado'}", "#30D158")
        else:
            self._refresh_audio_buttons()
            self.log("Navegador/Player DESLIGADO (não vai ao ar).")
        self._audio_changed_restart("Navegador/Player")

    # =========================================================================
    # TRANSMISSÃO RTMPS / RTMP VIA FFMPEG E GRAVAÇÃO LOCAL
    # =========================================================================
    def toggle_stream(self):
        if self.is_streaming:
            self.stop_stream()
        else:
            self.start_stream()

    # =========================================================================
    # ENCODER: prova curta e escolhe o que funciona (GPU libera a CPU)
    # =========================================================================
    def _vaapi_device(self):
        import glob
        nodes = sorted(glob.glob("/dev/dri/renderD*"))
        if "/dev/dri/renderD128" in nodes:
            return "/dev/dri/renderD128"
        return nodes[0] if nodes else None

    def _probe_encoder(self, kind: str) -> bool:
        """Encode-teste de 5 quadros p/ saber se o encoder realmente abre aqui."""
        if kind == "x264":
            return True
        if kind in self._encoder_probe_cache:
            return self._encoder_probe_cache[kind]
        dev = self._vaapi_device()
        if kind == "vaapi" and not dev:
            self._encoder_probe_cache[kind] = False
            return False
        cmd = [self.ffmpeg_path, "-hide_banner", "-loglevel", "error"]
        if kind == "vaapi":
            cmd += ["-vaapi_device", dev]
        cmd += ["-f", "lavfi", "-i", "testsrc=size=320x180:rate=10", "-frames:v", "5"]
        if kind == "vaapi":
            cmd += ["-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi"]
        elif kind == "nvenc":
            cmd += ["-vf", "format=nv12", "-c:v", "h264_nvenc", "-preset", "p1"]
        cmd += ["-f", "null", "-"]
        ok = False
        try:
            ok = subprocess.run(cmd, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=10).returncode == 0
        except Exception:
            ok = False
        self._encoder_probe_cache[kind] = ok
        return ok

    def _resolve_encoder(self):
        """Retorna ('nvenc'|'vaapi'|'x264', dispositivo_vaapi_ou_None)."""
        idx = self.combo_encoder.currentIndex()
        forced = {1: "vaapi", 2: "nvenc", 3: "x264"}.get(idx)
        if forced:
            if self._probe_encoder(forced):
                return forced, self._vaapi_device()
            self.log(f"Encoder {forced} indisponível nesta máquina — usando x264 (CPU).", "#FFD60A")
            return "x264", None
        for kind in ("nvenc", "vaapi"):  # Automático: GPU primeiro, CPU por último
            if self._probe_encoder(kind):
                return kind, self._vaapi_device()
        return "x264", None

    def _target_video_kbps(self) -> int:
        # Faixas recomendadas pelo YouTube p/ live (30 fps): 720p 2500-4000, 1080p 4000-6000.
        return 5500 if self.height_px >= 1080 else 3500

    def _abr_ladder(self):
        """Escada adaptativa (kbps, fps): desce até o ritmo voltar a 1x em tempo real.

        Se captura+encoder+upload não sustentam o topo, o YouTube recebe menos
        dados que o stream-time promete e reclama de buffer. Degrau menor =
        entrega garantida; reconexão RTMP é rápida e a live continua.
        """
        if self.height_px >= 1080:
            return [(5500, 30), (4500, 30), (3500, 24), (2600, 20)]
        return [(3500, 30), (2800, 30), (2200, 24), (1600, 20)]

    def _abr_reconnect(self):
        if not self._abr_restart_pending or self.is_streaming:
            return
        self._abr_restart_pending = False
        self.start_stream(abr_reset=False)

    def start_stream(self, abr_reset: bool = True):
        if self.is_streaming:
            return
        if abr_reset:
            self._abr_index = 0
            self._connect_retries = 0
        key = self.input_key.text().strip()
        url = self.combo_rtmp.currentText().strip().rstrip("/")
        if not key:
            QMessageBox.warning(
                self,
                "Chave Necessária",
                "Por favor, insira sua Chave de Transmissão (Stream Key) do YouTube Studio.",
            )
            self.input_key.setFocus()
            return

        full_rtmp = f"{url}/{key}"
        self.is_streaming = True
        self.stream_start_time = time.time()
        self.frames_sent = 0

        self.btn_stream.setText("■  Encerrar Transmissão")
        self.btn_stream.setProperty("streaming", True)
        self._refresh_widget_style(self.btn_stream)

        self.lbl_live_status.setText("● AO VIVO")
        self.lbl_live_status.setStyleSheet("color: #FF3B30; font-size: 12px; font-weight: 800;")
        self.log(f"Conectando ponte YouTube em {url}...", "#0A84FF")

        if self.ffmpeg_path:
            ladder = self._abr_ladder()
            self._abr_index = min(self._abr_index, len(ladder) - 1)
            vkbps, self.fps = ladder[self._abr_index]
            self._abr_unhealthy_since = None
            self._writer_fps = None
            self._inst_speed = None
            self._stat_last_t = time.monotonic()
            self._stat_last_out_us = None
            self._sent_last_t = time.monotonic()
            self._sent_last_n = 0
            kind, vaapi_dev = self._resolve_encoder()

            # --- Fontes de áudio reais (Linux: Pulse/PipeWire; Windows: DirectShow/WASAPI) ---
            audio_specs = []  # [(tipo, nome, eh_microfone)]
            if self.mic_active:
                if sys.platform == "win32":
                    spec_mic = self._win_mic_spec()
                    if spec_mic:
                        audio_specs.append((spec_mic[0], spec_mic[1], True))
                    else:
                        self.log("Nenhum microfone encontrado neste Windows.", "#FFD60A")
                else:
                    audio_specs.append(("pulse", self._pulse_source_name(), True))
            if self.sys_audio_active and sys.platform == "win32":
                nomes_spk = self._win_speaker_names_for_choice()
                if nomes_spk:
                    for nome_spk in nomes_spk:
                        audio_specs.append(("wasapi", nome_spk, False))
                else:
                    self.log("Nenhuma saída WASAPI encontrada p/ capturar o som do navegador/player.", "#FFD60A")
            elif self.sys_audio_active:
                mons = []
                escolha = self.sys_sink_choice
                if isinstance(escolha, tuple) and escolha[0] == "app":
                    if self._ensure_virtual_sink() and self._move_app_to_virtual(escolha[1], escolha[2]):
                        mons = [self._virtual_sink + ".monitor"]
                        self._start_local_loopback()
                        self.log(f"Áudio isolado só deste app ({escolha[2]}): outras abas/apps ficam de fora. "
                                 f"Você continua ouvindo pelo loopback local.", "#30D158")
                    else:
                        self.log("Não consegui isolar esse app — usando a saída padrão do sistema.", "#FFD60A")
                        mons = self._default_monitor_list()
                else:
                    mons = self._sys_monitor_names()
                if mons:
                    for mon in mons:
                        audio_specs.append(("pulse", mon, False))
                else:
                    self.log("Monitor de saída não encontrado — som do sistema indisponível.", "#FFD60A")
            if (self.media_audio_active and self.media_active and self.media_has_audio
                    and self.media_file_path):
                audio_specs.append(("file", self.media_file_path, False))
            if not audio_specs:
                audio_specs.append(("silence", "anullsrc=channel_layout=stereo:sample_rate=44100", False))
            audio_active = audio_specs[0][0] in ("pulse", "file", "dshow", "wasapi")
            if audio_specs[0][0] == "silence":
                audio_desc = "silêncio (ative Mic/Sistema/Áudio Mídia)"
            else:
                partes = []
                if self.mic_active:
                    partes.append("microfone")
                if self.sys_audio_active:
                    partes.append("sistema")
                if any(s[0] == "file" for s in audio_specs):
                    partes.append("mídia")
                audio_desc = " + ".join(partes) if partes else "áudio"
            self._active_mic_gain = self.mic_gain
            # VU real: astats publica o RMS via ametadata (stderr, exige loglevel info)
            astats = "astats=metadata=1:reset=1,ametadata=mode=print:key=lavfi.astats.Overall.RMS_level"
            if len(audio_specs) > 1:
                af_common = None
                branches = []
                for idx_i, (_ak, _an, eh_mic) in enumerate(audio_specs, start=1):
                    vol = f"volume={self.mic_gain:.2f}," if eh_mic else ""
                    branches.append(
                        f"[{idx_i}:a]{vol}aresample=44100,"
                        f"aformat=sample_fmts=fltp:channel_layouts=stereo[out{idx_i}]")
                mix_ins = "".join(f"[out{i}]" for i in range(1, len(audio_specs) + 1))
                filter_complex = (
                    ";".join(branches) + ";" +
                    f"{mix_ins}amix=inputs={len(audio_specs)}:duration=longest:"
                    f"dropout_transition=0:normalize=0,aresample=async=1:first_pts=0,{astats}[outa]"
                )
            elif audio_specs[0][2]:  # só microfone (com ganho do slider)
                af_common = f"volume={self.mic_gain:.2f},aresample=async=1:first_pts=0,{astats}"
                filter_complex = None
            elif audio_active:  # só sistema ou só mídia
                af_common = f"aresample=async=1:first_pts=0,{astats}"
                filter_complex = None
            else:  # silêncio
                af_common = "aresample=async=1:first_pts=0"
                filter_complex = None

            cmd = [
                self.ffmpeg_path,
                "-y",
                "-nostats",
                # info só quando há áudio real (ametadata do VU); warning no silêncio.
                "-loglevel", "info" if audio_active else "warning",
                "-stats_period", "1",
                "-progress", "pipe:1",   # telemetria real (bitrate/fps/drop) via stdout
            ]
            if kind == "vaapi":
                cmd += ["-vaapi_device", vaapi_dev]
            cmd += [
                "-fflags", "+genpts",
                # Fila moderada: absorve soluços de ~2s sem mascarar backpressure
                # por 30s+ (1024 quadros de 2,7MB lidos adiantado escondiam o ritmo real).
                "-thread_queue_size", "64",
                "-f", "rawvideo",
                "-vcodec", "rawvideo",
                "-pix_fmt", "bgr24",
                "-s", f"{self.width_px}x{self.height_px}",
                "-r", str(self.fps),
                "-i", "-",
                # Sem "-re": o relógio da live é o pacer (30 fps no pipe de vídeo).
                # O antigo "-re" estava só no áudio (silêncio) e dessincronizava
                # áudio/vídeo quando um quadro atrasava, travando o muxer.
            ]
            for a_kind, a_name, _eh_mic in audio_specs:
                cmd += ["-thread_queue_size", "512"]
                if a_kind == "pulse":
                    cmd += ["-f", "pulse", "-i", a_name]
                elif a_kind == "dshow":
                    cmd += ["-f", "dshow", "-i", f"audio={a_name}"]
                elif a_kind == "wasapi":
                    cmd += ["-f", "wasapi", "-i", a_name]
                elif a_kind == "file":
                    # Trilha do arquivo de mídia em loop (sincroniza com o loop
                    # de vídeo do compositor, que também reinicia o arquivo).
                    cmd += ["-stream_loop", "-1", "-i", a_name]
                else:
                    cmd += ["-f", "lavfi", "-i", a_name]
            if filter_complex:
                cmd += ["-filter_complex", filter_complex, "-map", "0:v", "-map", "[outa]"]
            else:
                cmd += ["-map", "0:v", "-map", "1:a"]
            if kind == "vaapi":
                cmd += ["-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi",
                        "-profile:v", "main", "-rc_mode", "CBR"]
            elif kind == "nvenc":
                cmd += ["-vf", "format=nv12", "-c:v", "h264_nvenc",
                        "-preset", "p1", "-tune", "ull", "-rc", "cbr",
                        "-profile:v", "main"]
            else:
                cmd += ["-c:v", "libx264",
                        "-profile:v", "main", "-level", "4.1",
                        "-preset", "ultrafast", "-tune", "zerolatency",
                        # nal-hrd=cbr: preenche com filler e mantém o CBR mesmo
                        # em cena parada (sem isso o bitrate colapsa p/ ~250k
                        # e o YouTube fica sem dados -> live congela).
                        "-x264-params", "nal-hrd=cbr:force-cfr=1",
                        "-pix_fmt", "yuv420p"]
            cmd += [
                "-fps_mode", "cfr",
                "-b:v", f"{vkbps}k",
                "-maxrate", f"{vkbps}k",
                "-bufsize", f"{vkbps * 2}k",
                "-g", str(self.fps * 2),
                "-keyint_min", str(self.fps * 2),
                "-sc_threshold", "0",
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "44100", "-ac", "2",
                "-max_muxing_queue_size", "1024",
                "-flvflags", "no_duration_filesize",
                "-f", "flv",
                full_rtmp,
            ]
            if af_common:
                cmd[-1:-1] = ["-af", af_common]  # antes da URL de saída
            try:
                self._ffmpeg_stats = None
                self._writer_stop.clear()
                self._writer_event.clear()
                with self._writer_lock:
                    self._writer_frame = None
                self.ffmpeg_proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                )
                threading.Thread(
                    target=self._watch_ffmpeg_stderr,
                    args=(self.ffmpeg_proc,), daemon=True,
                ).start()
                threading.Thread(
                    target=self._watch_ffmpeg_stdout,
                    args=(self.ffmpeg_proc,), daemon=True,
                ).start()
                self._writer_thread = threading.Thread(
                    target=self._ffmpeg_writer_loop,
                    args=(self.ffmpeg_proc,), daemon=True,
                )
                self._writer_thread.start()
                nome = {"nvenc": "NVENC (GPU)", "vaapi": "VAAPI (GPU)", "x264": "x264 (CPU)"}[kind]
                abr_msg = f" (degrau adaptativo {self._abr_index + 1}/{len(ladder)})" if self._abr_index else ""
                self.log(f"FFmpeg conectado! Encoder {nome} a {vkbps} kbps/{self.fps}fps (CBR) + AAC 128k{abr_msg}. "
                         f"Áudio: {audio_desc}. "
                         f"Upload precisa de ~{int(vkbps * 1.45 / 100) * 100 + 500} kbps ou mais.", "#30D158")
            except Exception as exc:
                self.ffmpeg_proc = None
                self.log(f"Falha ao abrir FFmpeg: {exc}", "#FF453A")
        else:
            self.log("Modo telemetria ativo (FFmpeg ausente).", "#FFD60A")

    @staticmethod
    def _read_chunks(stream):
        """Lê um pipe em pedaços (linhas de stats usam \\r, não \\n)."""
        fd = stream.fileno()
        while True:
            try:
                chunk = os.read(fd, 4096)
            except Exception:
                return
            if not chunk:
                return
            yield chunk

    def _watch_ffmpeg_stderr(self, proc: subprocess.Popen):
        if not proc.stderr:
            return
        buf = ""
        keywords = ("error", "failed", "invalid", "broken", "timed out",
                    "connection", "queue", "drop", "fatal", "denied")
        try:
            for chunk in self._read_chunks(proc.stderr):
                buf += chunk.decode("utf-8", errors="replace").replace("\r", "\n")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if "RMS_level=" in line:
                        # VU real (astats): emite throttled p/ a GUI thread.
                        try:
                            db = float(line.split("RMS_level=", 1)[1].strip().split()[0])
                        except Exception:
                            db = -float("inf")
                        now_m = time.monotonic()
                        if now_m - self._level_last_emit >= 0.08:
                            self._level_last_emit = now_m
                            self.signals.audio_level.emit(db)
                        continue
                    if line and any(k in line.lower() for k in keywords):
                        self.log(f"[FFmpeg] {line[:200]}", "#FFD60A")
        except Exception:
            pass
        if self.ffmpeg_proc is proc and self.is_streaming:
            self.signals.stream_died.emit(proc.poll() or 0)

    def _watch_ffmpeg_stdout(self, proc: subprocess.Popen):
        """Parseia o -progress (pipe:1): bitrate/fps/drop/speed reais."""
        if not proc.stdout:
            return
        buf = ""
        cur = {}
        try:
            for chunk in self._read_chunks(proc.stdout):
                buf += chunk.decode("utf-8", errors="replace")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    if "=" not in line:
                        continue
                    key, val = line.split("=", 1)
                    cur[key.strip()] = val.strip()
                    if key.strip() == "progress":
                        stats = {}
                        for k in ("fps", "speed"):
                            try:
                                # speed vem como "0.67x" — o sufixo quebrava o float()
                                stats[k] = float(str(cur.get(k, "N/A")).rstrip("x"))
                            except ValueError:
                                stats[k] = None
                        try:
                            stats["out_time_us"] = int(cur.get("out_time_us", "0"))
                        except ValueError:
                            stats["out_time_us"] = 0
                        for k in ("drop_frames", "dup_frames", "total_size"):
                            try:
                                stats[k] = int(cur.get(k, "0"))
                            except ValueError:
                                stats[k] = 0
                        br = cur.get("bitrate", "N/A")
                        try:
                            stats["bitrate_kbps"] = float(br.replace("kbits/s", ""))
                        except ValueError:
                            stats["bitrate_kbps"] = None
                        cur = {}
                        if self.ffmpeg_proc is proc:
                            self.signals.ffmpeg_stats.emit(stats)
        except Exception:
            pass

    def _on_ffmpeg_stats(self, stats: dict):
        self._ffmpeg_stats = stats
        now = time.monotonic()
        dropped = stats.get("drop_frames") or 0
        speed = stats.get("speed")
        if now - self._stats_warn_at >= 15:
            if dropped:
                self._stats_warn_at = now
                self.log(f"[FFmpeg] {dropped} quadros descartados — CPU ou upload sobrecarregados.", "#FFD60A")
            elif speed is not None and 0 < speed < 0.92:
                self._stats_warn_at = now
                self.log(f"[FFmpeg] ritmo em {speed:.2f}x (<1x): a live está atrasando "
                         f"(CPU fraca p/ o encoder ou upload baixo).", "#FFD60A")

        # --- ABR: mede o ritmo real de entrega e desce de degrau se persistir ---
        # Ritmo do escritor = quadros que entraram no FFmpeg por segundo de relógio.
        writer_fps = None
        if self._sent_last_t:
            dt = now - self._sent_last_t
            if dt >= 2.0:
                writer_fps = (self.frames_sent - self._sent_last_n) / dt
                self._writer_fps = writer_fps
                self._sent_last_t = now
                self._sent_last_n = self.frames_sent
        # Velocidade instantânea de saída: Δout_time/Δrelógio entre amostras.
        inst_speed = None
        out_us = stats.get("out_time_us") or 0
        if self._stat_last_out_us is not None and out_us > self._stat_last_out_us:
            dt = now - self._stat_last_t
            if dt >= 1.5:
                inst_speed = ((out_us - self._stat_last_out_us) / 1_000_000) / dt
                self._inst_speed = inst_speed
                self._stat_last_t = now
                self._stat_last_out_us = out_us
        elif self._stat_last_out_us is None and out_us:
            self._stat_last_t = now
            self._stat_last_out_us = out_us
        if not self.is_streaming or self.stream_start_time is None:
            return
        # Carência no início (probe, conexão, primeiro GOP) não conta.
        if time.time() - self.stream_start_time < 10:
            self._abr_unhealthy_since = None
            return
        self._connect_retries = 0  # passou da fase de conexão: zera p/ a próxima
        prog_fps = stats.get("fps") or 0
        unhealthy = ((speed is not None and 0 < speed < 0.95)
                     or (inst_speed is not None and inst_speed < 0.93)
                     or (writer_fps is not None and writer_fps < 0.82 * self.fps)
                     or (prog_fps and prog_fps < 0.88 * self.fps))
        if not unhealthy:
            # Histerese: 1 amostra boa isolada não cancela o problema (o ritmo
            # oscila na fronteira quando os buffers esvaziam/enchim).
            self._abr_healthy_streak += 1
            if self._abr_healthy_streak >= 3:
                self._abr_unhealthy_since = None
            return
        self._abr_healthy_streak = 0
        if self._abr_unhealthy_since is None:
            self._abr_unhealthy_since = now
            return
        ladder = self._abr_ladder()
        if (now - self._abr_unhealthy_since > 6
                and now - self._abr_last_restart > 20
                and self._abr_index < len(ladder) - 1):
            self._abr_index += 1
            self._abr_last_restart = now
            self._abr_unhealthy_since = None
            self._abr_healthy_streak = 0
            novo_vkbps, novo_fps = ladder[self._abr_index]
            ritmo = f"speed={speed:.2f}x " if speed else ""
            ritmo += f"instant={inst_speed:.2f}x " if inst_speed else ""
            ritmo += f"escrita={writer_fps:.0f}fps " if writer_fps else ""
            self.log(f"Ritmo insuficiente ({ritmo.strip()}) — descendo p/ {novo_vkbps} kbps/{novo_fps}fps "
                     f"e reconectando (a live continua; pode piscar 1-2s).", "#FF9F0A")
            self.stop_stream()
            # Respiro antes de reconectar no mesmo servidor/chave (evita
            # recusa por sessão anterior ainda fechando no ingest).
            self._abr_restart_pending = True
            QTimer.singleShot(1200, self._abr_reconnect)

    def _on_stream_died(self, code: int):
        if not self.is_streaming:
            return
        self.log(f"FFmpeg encerrou (código {code}). Verifique a chave/servidor e o upload.", "#FF453A")
        # Morreu ao conectar (ingest oscilando/recusando sessão anterior)?
        # Tenta de novo algumas vezes em vez de abandonar a live na hora.
        uptime = time.time() - self.stream_start_time if self.stream_start_time else 999
        if uptime < 5 and self._connect_retries < 2:
            self._connect_retries += 1
            self.log(f"Tentativa {self._connect_retries}/2 de reconexão em 2s…", "#FFD60A")
            self.stop_stream()
            self._abr_restart_pending = True
            QTimer.singleShot(2000, self._abr_reconnect)
            return
        try:
            self.stop_stream()
        except Exception:
            pass

    def _ffmpeg_writer_loop(self, proc: subprocess.Popen):
        """Único lugar que escreve no pipe: o pacer nunca bloqueia no FFmpeg.

        Guarda só o quadro mais novo (staale perde): se o FFmpeg/rede atrasar,
        o escritor bloqueia sozinho sem congelar captura nem o ritmo da live.
        """
        died_notified = False
        while self.running:
            if self._writer_stop.is_set() and self._writer_frame is None:
                break
            if not self._writer_event.wait(timeout=0.1):
                if proc.poll() is not None:
                    break
                continue
            with self._writer_lock:
                frame = self._writer_frame
                self._writer_frame = None
            self._writer_event.clear()
            if frame is None:
                continue
            if proc.poll() is not None:
                break
            if not frame.flags["C_CONTIGUOUS"]:
                frame = np.ascontiguousarray(frame)
            t_write = time.monotonic()
            try:
                proc.stdin.write(frame)
            except Exception:
                break
            blocked = time.monotonic() - t_write
            if blocked > 1.5 and time.monotonic() - self._writer_warn_at > 10:
                self._writer_warn_at = time.monotonic()
                self.log(f"Escrita no FFmpeg bloqueou {blocked:.1f}s — encoder/rede lento; "
                         f"quadros atrasados serão descartados, não acumulados.", "#FFD60A")
            self.frames_sent += 1
        if (not self._writer_stop.is_set() and self.ffmpeg_proc is proc
                and self.is_streaming and not died_notified):
            self.signals.stream_died.emit(proc.poll() or 0)

    def stop_stream(self):
        self.is_streaming = False
        self._abr_restart_pending = False
        self._writer_stop.set()
        self._writer_event.set()
        proc = self.ffmpeg_proc
        if proc is not None:
            try:
                proc.terminate()
            except Exception:
                pass
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            if self._writer_thread is not None:
                self._writer_thread.join(timeout=1.0)
                self._writer_thread = None
            self.ffmpeg_proc = None
        self._ffmpeg_stats = None
        # Devolve o app isolado p/ a saída original e para o loopback local.
        self._restore_moved_sink_inputs()
        self._stop_local_loopback()

        self.btn_stream.setText("▶  Iniciar Transmissão")
        self.btn_stream.setProperty("streaming", False)
        self._refresh_widget_style(self.btn_stream)

        self.lbl_live_status.setText("● OFFLINE")
        self.lbl_live_status.setStyleSheet("color: #8E8E93; font-size: 12px; font-weight: 700;")
        self.lbl_bitrate.setText("0 kbps")
        self.log("Transmissão encerrada.", "#FF9F0A")

    def toggle_recording(self):
        if self.is_recording:
            self.is_recording = False
            if self.video_writer is not None:
                self.video_writer.release()
                self.video_writer = None
            self.btn_record.setText("●  Gravar Backup Local")
            self.btn_record.setProperty("recording", False)
            self._refresh_widget_style(self.btn_record)
            self.log("Gravação local salva em disco.", "#30D158")
            return

        filename = f"stream_ios_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self.video_writer = cv2.VideoWriter(filename, fourcc, self.fps, (self.width_px, self.height_px))
        self.is_recording = True
        self.btn_record.setText("■  Parar Gravação")
        self.btn_record.setProperty("recording", True)
        self._refresh_widget_style(self.btn_record)
        self.log(f"Gravando backup local: {filename}", "#FF453A")

    # =========================================================================
    # MOTOR DE COMPOSIÇÃO DE VÍDEO (THREAD EM BACKGROUND)
    # =========================================================================
    def _grab_media_bgr(self, target_w: int, target_h: int):
        """Lê o próximo quadro do vídeo em loop ou da imagem estática selecionada."""
        if self.media_static_bgr is not None:
            return cv2.resize(self.media_static_bgr, (target_w, target_h))
        if self.media_cap is not None and self.media_cap.isOpened():
            ret, frame = self.media_cap.read()
            if not ret or frame is None:
                # Reinicia o vídeo em loop contínuo
                self.media_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ret, frame = self.media_cap.read()
            if ret and frame is not None:
                return cv2.resize(frame, (target_w, target_h))
        return None

    def _stop_window_pipe(self):
        """Encerra o leitor dedicado de janela isolada (ximagesrc) se estiver ativo."""
        if self.win_pipe_proc is not None:
            try:
                self.win_pipe_proc.terminate()
            except Exception:
                pass
            self.win_pipe_proc = None
        with self.win_pipe_lock:
            self.win_pipe_frame = None
        self._pipe_kind = None

    def _start_capture_pipe(self, cmd: list, frame_w: int, frame_h: int, kind: str):
        """Sobe o FFmpeg de captura (x11grab) já escalando p/ o tamanho da live.

        Escalar na captura (C) é muito mais barato que mss (cópia BGRA de
        1920x1080) + cv2.resize em Python a cada quadro.
        """
        self._stop_window_pipe()
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=frame_w * frame_h * 3 * 2,
            )
        except Exception:
            self.win_pipe_proc = None
            return
        self.win_pipe_proc = proc
        self._pipe_kind = kind

        def _reader():
            frame_bytes = frame_w * frame_h * 3
            while self.running and self.win_pipe_proc is proc and proc.poll() is None:
                raw = proc.stdout.read(frame_bytes)
                if not raw or len(raw) < frame_bytes:
                    break
                arr = np.frombuffer(raw, dtype=np.uint8).reshape((frame_h, frame_w, 3)).copy()
                with self.win_pipe_lock:
                    self.win_pipe_frame = arr

        threading.Thread(target=_reader, daemon=True).start()

    def _start_monitor_pipe(self):
        """Monitor inteiro via x11grab com offset do monitor (multi-monitor ok)."""
        if not (sys.platform.startswith("linux") and self.ffmpeg_path):
            return
        mon = None
        if HAS_MSS:
            try:
                with mss.mss() as sct:
                    idx = min(self.selected_monitor_idx, len(sct.monitors) - 1)
                    mon = sct.monitors[max(1, idx)]
            except Exception:
                mon = None
        if not mon:
            return  # sem geometria: _grab_screen_bgr cai no fallback mss
        mw, mh = int(mon["width"]), int(mon["height"])
        if mw < 16 or mh < 16:
            return
        tw = max(16, (self.width_px // 2) * 2)
        th = max(16, (self.height_px // 2) * 2)
        display = os.environ.get("DISPLAY", ":0")
        cmd = [
            self.ffmpeg_path,
            "-loglevel", "error",
            "-f", "x11grab",
            "-video_size", f"{mw}x{mh}",
            "-grab_x", str(max(0, int(mon.get("left", 0)))),
            "-grab_y", str(max(0, int(mon.get("top", 0)))),
            "-framerate", str(self.fps),
            "-i", display,
            "-vf", f"scale={tw}:{th}",
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",
            "-",
        ]
        self._start_capture_pipe(cmd, tw, th, "monitor")

    def _start_window_pipe(self, win_info: dict):
        """No Linux X11, captura exclusivamente o ID da janela via FFmpeg ximagesrc (mesmo em segundo plano)."""
        self._stop_window_pipe()
        if not (sys.platform.startswith("linux") and self.ffmpeg_path and win_info.get("id")):
            return

        win_id = str(win_info["id"])
        w_even = max(16, (int(win_info["w"]) // 2) * 2)
        h_even = max(16, (int(win_info["h"]) // 2) * 2)

        cmd = [
            self.ffmpeg_path,
            "-loglevel", "error",
            "-f", "x11grab",
            "-window_id", win_id,
            "-framerate", str(self.fps),
            "-i", os.environ.get("DISPLAY", ":0"),
            "-vf", f"scale={w_even}:{h_even}",
            "-f", "rawvideo",
            "-pix_fmt", "bgr24",
            "-",
        ]
        self._start_capture_pipe(cmd, w_even, h_even, "window")

    def _apply_browser_content_crop(self, img_bgr, title: str):
        """Remove a barra superior de abas/URL do navegador quando o modo 'Apenas Conteúdo' está ativo."""
        if not self.crop_browser_chrome or img_bgr is None:
            return img_bgr
        low = title.lower()
        browser_keywords = ("chrome", "firefox", "edge", "brave", "opera", "chromium", "meet", "whatsapp")
        if any(k in low for k in browser_keywords):
            h, w, _ = img_bgr.shape
            top_crop = min(int(h * 0.11), 96)  # ~85-96px típicos da barra de abas + URL
            if h - top_crop > 120:
                return img_bgr[top_crop:, :, :]
        return img_bgr

    def _grab_screen_bgr(self, target_w: int, target_h: int):
        try:
            if self.mss_instance is None and HAS_MSS:
                self.mss_instance = mss.mss()

            if self.capture_mode == "window" and self.selected_window_info:
                win = self.selected_window_info
                # 1. Tenta ler do pipe isolado por ID da janela (não captura janelas por cima!)
                with self.win_pipe_lock:
                    isolated = self.win_pipe_frame.copy() if self.win_pipe_frame is not None else None
                if isolated is not None:
                    cropped = self._apply_browser_content_crop(isolated, win.get("title", ""))
                    return cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

                # 2. Fallback via mss reutilizável recortando exatamente a região da janela
                if self.mss_instance is not None:
                    region = {
                        "left": max(0, win["x"]),
                        "top": max(0, win["y"]),
                        "width": max(16, win["w"]),
                        "height": max(16, win["h"]),
                    }
                    shot = self.mss_instance.grab(region)
                    img = np.array(shot)[:, :, :3]
                    cropped = self._apply_browser_content_crop(img, win.get("title", ""))
                    return cv2.resize(cropped, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

            # 1. Pipe do monitor (x11grab já entrega no tamanho da live)
            if self._pipe_kind == "monitor":
                with self.win_pipe_lock:
                    pipe_frame = self.win_pipe_frame.copy() if self.win_pipe_frame is not None else None
                if pipe_frame is not None:
                    if pipe_frame.shape[1] == target_w and pipe_frame.shape[0] == target_h:
                        return pipe_frame
                    return cv2.resize(pipe_frame, (target_w, target_h), interpolation=cv2.INTER_LINEAR)

            # 2. Fallback mss
            if self.mss_instance is not None:
                idx = min(self.selected_monitor_idx, len(self.mss_instance.monitors) - 1)
                monitor = self.mss_instance.monitors[max(1, idx)]
                shot = self.mss_instance.grab(monitor)
                img = np.array(shot)[:, :, :3]
                return cv2.resize(img, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
        except Exception:
            self.mss_instance = None
        return None

    def _grab_cam_bgr(self, target_w: int, target_h: int):
        if self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                frame = cv2.flip(frame, 1)
                return cv2.resize(frame, (target_w, target_h))

        # Câmera Virtual estilo iOS
        frame = np.zeros((target_h, target_w, 3), dtype=np.uint8)
        frame[:] = (30, 28, 28)  # #1C1C1E em BGR
        cx, cy = target_w // 2, target_h // 2 - 15
        pulse = int(abs(math.sin(time.time() * 4)) * 12)
        cv2.circle(frame, (cx, cy), 68 + pulse, (255, 132, 10), 3)  # iOS Blue
        cv2.circle(frame, (cx, cy), 56, (46, 44, 44), -1)
        cv2.circle(frame, (cx, cy - 16), 18, (247, 245, 245), -1)
        cv2.ellipse(frame, (cx, cy + 32), (32, 22), 0, 180, 360, (247, 245, 245), -1)
        cv2.putText(
            frame,
            "CAMERA VIRTUAL iOS",
            (cx - 105, target_h - 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (88, 209, 48),
            2,
        )
        return frame

    def _build_standby_frame(self, w: int, h: int):
        # Template cacheado: redesenhar grade+texto todo quadro custa CPU à toa.
        key = (w, h)
        tmpl = self._standby_cache.get(key)
        if tmpl is None:
            tmpl = self._render_standby_frame(w, h)
            self._standby_cache[key] = tmpl
        return tmpl.copy()

    def _render_standby_frame(self, w: int, h: int):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:] = (18, 18, 20)
        for x in range(0, w, 48):
            cv2.line(frame, (x, 0), (x, h), (30, 30, 34), 1)
        for y in range(0, h, 48):
            cv2.line(frame, (0, y), (w, y), (30, 30, 34), 1)
        cv2.putText(
            frame,
            "Nenhuma fonte de video ativa",
            (w // 2 - 210, h // 2 - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.85,
            (245, 245, 247),
            2,
        )
        cv2.putText(
            frame,
            "Toque em Camera ou Tela na Central de Controle abaixo",
            (w // 2 - 255, h // 2 + 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (142, 142, 147),
            1,
        )
        return frame

    def _draw_lower_third_bgr(self, frame):
        if not HAS_PIL:
            return frame
        h, w, _ = frame.shape
        margin = int(w * 0.03)
        box_h = int(h * 0.115)
        box_y = h - box_h - margin
        box_w = min(int(w * 0.56), 680)
        box = (margin, box_y, margin + box_w, box_y + box_h)

        # Lê só atributos (nunca o QLineEdit a partir desta thread) e só
        # redesenha o overlay do PIL quando o texto/tamanho muda; por quadro
        # faz apenas o blend da caixinha (~680x90), não do quadro inteiro.
        title = (self.banner_title or "").strip() or "AO VIVO"
        sub = (self.banner_sub or "").strip()
        cache_key = (w, h, title, sub)
        if self._banner_cache["key"] != cache_key:
            pil_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(pil_img, "RGBA")
            draw.rounded_rectangle([box[0], box[1], box[2], box[3]],
                                   radius=18, fill=(28, 28, 30, 235))
            draw.rounded_rectangle([box[0] + 8, box[1] + 10, box[0] + 15, box[3] - 10],
                                   radius=4, fill=(255, 59, 48, 255))
            draw.text((box[0] + 28, box[1] + int(box_h * 0.2)), title,
                      fill=(255, 255, 255, 255))
            if sub:
                draw.text((box[0] + 28, box[1] + int(box_h * 0.56)), sub,
                          fill=(174, 174, 178, 255))
            rgba = np.array(pil_img)
            self._banner_cache = {
                "key": cache_key,
                "bgra": np.ascontiguousarray(rgba[:, :, [2, 1, 0, 3]]),
                "box": box,
            }

        x0, y0, x1, y1 = self._banner_cache["box"]
        roi = self._banner_cache["bgra"][y0:y1, x0:x1]
        alpha = roi[:, :, 3:4].astype(np.float32) / 255.0
        if np.any(alpha):  # overlay tem área transparente fora da caixinha
            region = frame[y0:y1, x0:x1].astype(np.float32)
            frame[y0:y1, x0:x1] = (
                roi[:, :, :3].astype(np.float32) * alpha + region * (1.0 - alpha)
            ).astype(np.uint8)
        return frame

    def _compositor_loop(self):
        while self.running:
            frame_interval = 1.0 / self.fps  # dinâmico: o degrau adaptativo pode mudar o fps
            t0 = time.time()
            try:
                w, h = self.width_px, self.height_px

                # Determina a camada principal (Mídia > Tela/Janela > Câmera > Standby)
                base_frame = None
                has_primary_stage = False

                if self.media_active:
                    base_frame = self._grab_media_bgr(w, h)
                    has_primary_stage = base_frame is not None

                if base_frame is None and self.screen_active:
                    base_frame = self._grab_screen_bgr(w, h)
                    has_primary_stage = base_frame is not None

                if base_frame is None and not self.cam_active:
                    composed = self._build_standby_frame(w, h)
                elif not has_primary_stage and self.cam_active:
                    composed = self._grab_cam_bgr(w, h)
                else:
                    composed = base_frame if base_frame is not None else self._build_standby_frame(w, h)
                    # Sobrepõe a Câmera em Picture-in-Picture (PiP) sobre a Mídia ou Tela/Janela
                    if self.cam_active and self.pip_enabled:
                        pip_w = int(w * 0.24)
                        pip_h = int(pip_w * 9 / 16)
                        margin = int(w * 0.025)
                        cam_pip = self._grab_cam_bgr(pip_w, pip_h)

                        corner = self.pip_corner  # atributo, nunca o widget nesta thread
                        px = w - pip_w - margin
                        py = h - pip_h - margin
                        if corner == "Inf. Esquerdo":
                            px, py = margin, h - pip_h - margin
                        elif corner == "Sup. Direito":
                            px, py = w - pip_w - margin, margin
                        elif corner == "Sup. Esquerdo":
                            px, py = margin, margin

                        composed[py : py + pip_h, px : px + pip_w] = cam_pip
                        cv2.rectangle(composed, (px, py), (px + pip_w, py + pip_h), (245, 245, 247), 2)

                if self.banner_active:
                    composed = self._draw_lower_third_bgr(composed)

                with self.frame_lock:
                    self.latest_frame_bgr = composed
            except Exception as exc:
                # NUNCA morrer: thread morta = pacer repetindo o último quadro
                # para sempre, bitrate colapsando e live congelada no YouTube.
                now = time.monotonic()
                if now - self._comp_error_at > 5:
                    self._comp_error_at = now
                    self.log(f"Erro no compositor (seguindo com o último quadro): {exc}", "#FFD60A")
                time.sleep(0.01)

            elapsed = time.time() - t0
            sleep_time = frame_interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)

    def _rtmp_pacer_loop(self):
        """Ritmo CFR de 30 FPS: só entrega o quadro mais novo ao escritor.

        Antes o pacer escrevia 2,7-6,2 MB com tobytes() direto no pipe —
        se o FFmpeg/rede travava, o pacer travava junto e o relógio da live
        (contagem de quadros do rawvideo) deslanchava. Agora quem escreve é
        a thread do escritor; o pacer nunca bloqueia.
        """
        next_tick = time.perf_counter()

        while self.running:
            frame_interval = 1.0 / self.fps  # dinâmico (degrau adaptativo)
            try:
                now = time.perf_counter()
                if now < next_tick:
                    time.sleep(next_tick - now)
                next_tick += frame_interval
                # Evita acúmulo de atraso caso o sistema sofra uma pausa momentânea
                if time.perf_counter() - next_tick > 0.25:
                    next_tick = time.perf_counter() + frame_interval

                if not self.is_streaming or self.ffmpeg_proc is None:
                    continue

                with self.frame_lock:
                    frame = self.latest_frame_bgr
                if frame is None:
                    continue

                # Garante que o frame tenha exatamente a resolução esperada pelo FFmpeg
                if frame.shape[1] != self.width_px or frame.shape[0] != self.height_px:
                    frame = cv2.resize(frame, (self.width_px, self.height_px))

                # Gravação local no ritmo da transmissão
                if self.is_recording and self.video_writer is not None:
                    try:
                        self.video_writer.write(frame)
                    except Exception:
                        pass

                with self._writer_lock:
                    self._writer_frame = frame  # o mais novo substitui o pendente
                self._writer_event.set()
            except Exception as exc:
                now = time.monotonic()
                if now - self._pacer_error_at > 5:
                    self._pacer_error_at = now
                    self.log(f"Erro no pacer (seguindo): {exc}", "#FFD60A")
                time.sleep(0.01)

    # =========================================================================
    # ATUALIZAÇÃO DA UI PY6SIDE (QIMAGE / QPIXMAP)
    # =========================================================================
    def _pixmap_of(self, label, frame):
        # Reduz em BGR e só então converte (converte poucos pixels): monitor
        # nao pode roubar CPU da live.
        h, w = frame.shape[:2]
        pw = max(16, label.width())
        ph = max(16, label.height())
        scale = min(pw / w, ph / h, 1.0)
        if scale < 1.0:
            frame = cv2.resize(frame, (max(2, int(w * scale)), max(2, int(h * scale))),
                               interpolation=cv2.INTER_AREA)
            h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        ch = rgb.shape[2]
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888)
        return QPixmap.fromImage(qimg)

    def _refresh_ui(self):
        frame = None
        with self.frame_lock:
            frame = self.latest_frame_bgr

        if frame is not None and id(frame) != self._preview_last_id:
            self._preview_last_id = id(frame)
            self.preview_label.setPixmap(self._pixmap_of(self.preview_label, frame))

        if self.is_streaming and self.stream_start_time is not None:
            secs = int(time.time() - self.stream_start_time)
            hrs = secs // 3600
            mins = (secs % 3600) // 60
            rem = secs % 60
            self.lbl_timer.setText(f"{hrs:02d}:{mins:02d}:{rem:02d}")
            stats = self._ffmpeg_stats or {}
            real_kbps = stats.get("bitrate_kbps")
            fps_real = stats.get("fps") or 0
            if real_kbps:
                self.lbl_bitrate.setText(f"{real_kbps:.0f} kbps • {fps_real:.0f} fps")
                speed = stats.get("speed") or 1.0
                cor = "#FF9F0A" if speed < 0.92 else "#30D158"
            else:
                self.lbl_bitrate.setText("conectando…")
                cor = "#FFD60A"
            self.lbl_bitrate.setStyleSheet(f"color: {cor}; font-size: 12px; font-family: monospace;")

        # VU/dB vêm do áudio real via sinal audio_level (astats) — sem simulação.

    def closeEvent(self, event):
        self.running = False
        self._stop_window_pipe()
        if self.is_streaming:
            self.stop_stream()
        self._restore_moved_sink_inputs()
        self._stop_local_loopback()
        if self._virtual_module_idx is not None:
            try:
                subprocess.run(["pactl", "unload-module", str(self._virtual_module_idx)],
                               timeout=3, capture_output=True)
                self._virtual_module_idx = None
            except Exception:
                pass
        if self.video_writer is not None:
            self.video_writer.release()
        if self.cap is not None:
            self.cap.release()
        if self.media_cap is not None:
            self.media_cap.release()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = StreamBridgeIosApp()
    window.show()
    sys.exit(app.exec())