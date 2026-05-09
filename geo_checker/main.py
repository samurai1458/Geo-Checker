"""
GEO Checker — 电商独立站 GEO 检测工具
UI v2.0  ·  Apple Design Language
"""

import sys
import os
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QFrame, QSizePolicy,
    QGraphicsDropShadowEffect, QSpacerItem, QStackedWidget, QGridLayout
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve,
    QRect, QSize, QPoint, QTimer, QRectF, QVariantAnimation
)
from PyQt6.QtGui import (
    QColor, QFont, QFontDatabase, QPalette, QDragEnterEvent, QDropEvent,
    QPainter, QBrush, QPen, QLinearGradient, QRadialGradient,
    QPixmap, QIcon, QPainterPath, QConicalGradient
)
from analyzer import analyze_website, AnalysisResult, GeoIssue


# ─────────────────────────────────────────────────────────────────────────────
#  Apple Design System Tokens
# ─────────────────────────────────────────────────────────────────────────────

# macOS Sequoia Dark — 精确取色自 Apple HIG
C = {
    # 背景层次（Vibrancy 材质感）
    "bg_base":        "#111113",   # 最底层背景
    "bg_elevated":    "#1C1C1E",   # 浮层背景（类 NSVisualEffectView）
    "bg_grouped":     "#2C2C2E",   # 分组背景
    "bg_tertiary":    "#3A3A3C",   # 三级背景
    "bg_fill":        "#48484A",   # 填充背景

    # 分隔线
    "separator":      "#38383A",   # 标准分隔线
    "separator_opaque":"#545458",  # 不透明分隔线

    # 文字层次
    "label":          "#FFFFFF",          # 主文字
    "label_secondary":"#EBEBF599",        # 次要文字（60% 透明）
    "label_tertiary": "#EBEBF54D",        # 三级文字（30%）
    "label_quaternary":"#EBEBF528",       # 四级文字（16%）

    # Apple 系统蓝（强调色）
    "blue":           "#0A84FF",
    "blue_hover":     "#409CFF",
    "blue_pressed":   "#0071E3",
    "blue_subtle":    "#0A84FF1A",  # 10% 透明蓝

    # 语义色
    "red":            "#FF453A",
    "orange":         "#FF9F0A",
    "green":          "#30D158",
    "teal":           "#5AC8FA",
    "indigo":         "#5E5CE6",

    # 语义色（低饱和背景）
    "red_bg":         "#FF453A1A",
    "orange_bg":      "#FF9F0A1A",
    "green_bg":       "#30D1581A",
    "blue_bg":        "#0A84FF1A",
}

SEVERITY_MAP = {
    "critical": {"color": C["red"],    "bg": C["red_bg"],    "label": "严重", "dot": "●"},
    "warning":  {"color": C["orange"], "bg": C["orange_bg"], "label": "警告", "dot": "●"},
    "info":     {"color": C["teal"],   "bg": C["blue_bg"],   "label": "建议", "dot": "●"},
}

# SF Pro 字体层级（回退到系统字体）
def sf(size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    f = QFont()
    f.setFamilies(["-apple-system", "SF Pro Display", "SF Pro Text",
                   "Helvetica Neue", "PingFang SC", "Microsoft YaHei", "Arial"])
    f.setPixelSize(size)
    f.setWeight(weight)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


# ─────────────────────────────────────────────────────────────────────────────
#  后台分析线程
# ─────────────────────────────────────────────────────────────────────────────
class AnalyzerThread(QThread):
    finished = pyqtSignal(object)
    status   = pyqtSignal(str)

    def __init__(self, url: str):
        super().__init__()
        self.url = url

    def run(self):
        self.status.emit("正在连接...")
        result = analyze_website(self.url)
        self.finished.emit(result)


# ─────────────────────────────────────────────────────────────────────────────
#  评分圆环（Apple Watch 风格）
# ─────────────────────────────────────────────────────────────────────────────
class RingWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.score = 0
        self.setFixedSize(96, 96)

    def set_score(self, score: int):
        self.score = score
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        m = 8
        r = min(w, h) - 2 * m
        cx, cy = w / 2, h / 2
        stroke = 7

        # 轨道（暗色）
        pen = QPen(QColor(C["bg_fill"]), stroke)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(QRectF(m, m, r, r))

        # 进度弧（渐变色）
        if self.score > 0:
            if self.score >= 70:
                c1, c2 = QColor(C["green"]), QColor("#34C759")
            elif self.score >= 40:
                c1, c2 = QColor(C["orange"]), QColor("#FFD60A")
            else:
                c1, c2 = QColor(C["red"]), QColor("#FF6961")

            grad = QConicalGradient(cx, cy, 90)
            grad.setColorAt(0.0, c1)
            grad.setColorAt(1.0, c2)

            pen = QPen(QBrush(grad), stroke)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            span = int(-self.score / 100 * 360 * 16)
            p.drawArc(QRectF(m, m, r, r), 90 * 16, span)

        # 中心数字
        p.setPen(QColor(C["label"]))
        p.setFont(sf(22, QFont.Weight.Bold))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, str(self.score))
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  动效按钮（缩放 + 涟漪 + 颜色过渡）
# ─────────────────────────────────────────────────────────────────────────────
class AnimatedButton(QWidget):
    """
    自定义动效按钮：
    - 按下：整体缩放至 0.93 + 背景色立即加深
    - 松开：弹性回弹至 1.0（spring 曲线）
    - 涟漪：从点击位置向外扩散的半透明圆形
    """
    clicked = pyqtSignal()

    def __init__(self, text: str, style: str = "primary", parent=None):
        super().__init__(parent)
        self.text    = text
        self.style   = style          # "primary" | "ghost"
        self._scale  = 1.0
        self._ripple_radius   = 0.0
        self._ripple_opacity  = 0.0
        self._ripple_center   = QPoint(0, 0)
        self._enabled = True
        self.setFixedHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        # 缩放动画
        self._scale_anim = QVariantAnimation(self)
        self._scale_anim.setDuration(160)
        self._scale_anim.valueChanged.connect(self._on_scale)

        # 涟漪半径动画
        self._ripple_anim = QVariantAnimation(self)
        self._ripple_anim.setStartValue(0.0)
        self._ripple_anim.setDuration(380)
        self._ripple_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ripple_anim.valueChanged.connect(self._on_ripple_r)
        self._ripple_anim.finished.connect(self._on_ripple_done)

        # 涟漪透明度淡出动画
        self._fade_anim = QVariantAnimation(self)
        self._fade_anim.setStartValue(0.28)
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.setDuration(260)
        self._fade_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self._fade_anim.valueChanged.connect(self._on_ripple_fade)

    # ── 颜色配置 ──────────────────────────────────────────────────────────────
    def _colors(self):
        if self.style == "primary":
            return {
                "bg":       QColor(C["blue"]),
                "bg_press": QColor(C["blue_pressed"]),
                "text":     QColor("#FFFFFF"),
                "ripple":   QColor("#FFFFFF"),
            }
        else:  # ghost
            return {
                "bg":       QColor(C["bg_grouped"]),
                "bg_press": QColor(C["bg_fill"]),
                "text":     QColor(C["label_secondary"]),
                "ripple":   QColor("#FFFFFF"),
            }

    # ── 动画回调 ──────────────────────────────────────────────────────────────
    def _on_scale(self, v):        self._scale = v;              self.update()
    def _on_ripple_r(self, v):     self._ripple_radius = v;      self.update()
    def _on_ripple_fade(self, v):  self._ripple_opacity = v;     self.update()
    def _on_ripple_done(self):     self._fade_anim.start()

    # ── 交互事件 ──────────────────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if not self._enabled:
            return
        # 缩放：1.0 → 0.93
        self._scale_anim.stop()
        self._scale_anim.setStartValue(self._scale)
        self._scale_anim.setEndValue(0.93)
        self._scale_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        self._scale_anim.start()
        # 涟漪起点
        self._ripple_center = e.pos()
        self._ripple_opacity = 0.28
        max_r = (self.width() ** 2 + self.height() ** 2) ** 0.5
        self._ripple_anim.stop()
        self._ripple_anim.setEndValue(float(max_r))
        self._ripple_anim.start()

    def mouseReleaseEvent(self, e):
        if not self._enabled:
            return
        # 弹性回弹：0.93 → 1.0
        self._scale_anim.stop()
        self._scale_anim.setStartValue(self._scale)
        self._scale_anim.setEndValue(1.0)
        self._scale_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._scale_anim.setDuration(320)
        self._scale_anim.start()
        if e.button() == Qt.MouseButton.LeftButton:
            if self.rect().contains(e.pos()):
                self.clicked.emit()

    # ── 绘制 ──────────────────────────────────────────────────────────────────
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        colors = self._colors()

        # 缩放变换（以中心为原点）
        p.translate(cx, cy)
        p.scale(self._scale, self._scale)
        p.translate(-cx, -cy)

        # 背景圆角矩形
        bg_color = colors["bg_press"] if self._scale < 0.97 else colors["bg"]
        if not self._enabled:
            bg_color = QColor(C["bg_fill"])
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 9, 9)
        p.fillPath(path, bg_color)

        # 涟漪
        if self._ripple_radius > 0 and self._ripple_opacity > 0:
            rc = colors["ripple"]
            rc.setAlphaF(self._ripple_opacity)
            p.setClipPath(path)
            p.setBrush(QBrush(rc))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(
                self._ripple_center,
                int(self._ripple_radius),
                int(self._ripple_radius)
            )
            p.setClipping(False)

        # 文字
        txt_color = QColor(C["label_tertiary"]) if not self._enabled else colors["text"]
        p.setPen(txt_color)
        p.setFont(sf(13, QFont.Weight.Medium))
        p.drawText(QRectF(0, 0, w, h), Qt.AlignmentFlag.AlignCenter, self.text)
        p.end()

    def set_enabled(self, v: bool):
        self._enabled = v
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if v else Qt.CursorShape.ArrowCursor
        )
        self.update()

    def set_text(self, t: str):
        self.text = t
        self.update()


# ─────────────────────────────────────────────────────────────────────────────
#  拖拽区域
# ─────────────────────────────────────────────────────────────────────────────
class DropZone(QWidget):
    url_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setMinimumHeight(120)
        self.setMaximumHeight(136)
        self._hover = False
        self._setup()

    def _setup(self):
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(6)
        lay.setContentsMargins(0, 0, 0, 0)

        self.icon_lbl = QLabel("↓")
        self.icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_lbl.setFont(sf(28, QFont.Weight.Light))
        self.icon_lbl.setStyleSheet(f"color: {C['blue']};")

        self.main_lbl = QLabel("将网址拖拽至此")
        self.main_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.main_lbl.setFont(sf(14, QFont.Weight.Medium))
        self.main_lbl.setStyleSheet(f"color: {C['label']};")

        self.sub_lbl = QLabel("支持从浏览器地址栏直接拖入")
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_lbl.setFont(sf(11))
        self.sub_lbl.setStyleSheet(f"color: {C['label_tertiary']};")

        lay.addWidget(self.icon_lbl)
        lay.addWidget(self.main_lbl)
        lay.addWidget(self.sub_lbl)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 12, 12)

        # 背景
        bg = QColor(C["blue_subtle"] if self._hover else C["bg_grouped"])
        p.fillPath(path, bg)

        # 虚线边框
        dash_color = QColor(C["blue"] if self._hover else C["separator_opaque"])
        pen = QPen(dash_color, 1.0, Qt.PenStyle.DashLine)
        pen.setDashPattern([4, 3])
        p.setPen(pen)
        p.drawPath(path)
        p.end()

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasText() or e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._hover = True
            self.main_lbl.setText("松开以开始检测")
            self.update()

    def dragLeaveEvent(self, e):
        self._hover = False
        self.main_lbl.setText("将网址拖拽至此")
        self.update()

    def dropEvent(self, e: QDropEvent):
        self._hover = False
        self.main_lbl.setText("将网址拖拽至此")
        self.update()
        url = ""
        if e.mimeData().hasUrls():
            url = e.mimeData().urls()[0].toString()
        elif e.mimeData().hasText():
            url = e.mimeData().text().strip()
        if url:
            self.url_dropped.emit(url)


# ─────────────────────────────────────────────────────────────────────────────
#  问题卡片（可折叠）
# ─────────────────────────────────────────────────────────────────────────────
class IssueCard(QWidget):
    def __init__(self, issue: GeoIssue, index: int, parent=None):
        super().__init__(parent)
        self.issue = issue
        self._expanded = False
        self._sev = SEVERITY_MAP.get(issue.severity, SEVERITY_MAP["info"])
        self._setup(index)

    def _setup(self, index: int):
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── 卡片容器 ──
        self.card = QFrame()
        self.card.setObjectName(f"card_{index}")
        card_lay = QVBoxLayout(self.card)
        card_lay.setContentsMargins(16, 13, 16, 13)
        card_lay.setSpacing(0)

        # 标题行
        header = QHBoxLayout()
        header.setSpacing(10)

        # 彩色小圆点
        dot = QLabel(self._sev["dot"])
        dot.setFont(sf(9))
        dot.setFixedWidth(12)
        dot.setStyleSheet(f"color: {self._sev['color']};")

        # 分类 + 标题
        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        cat_lbl = QLabel(self.issue.category)
        cat_lbl.setFont(sf(10))
        cat_lbl.setStyleSheet(f"color: {C['label_tertiary']};")

        title_lbl = QLabel(self.issue.title)
        title_lbl.setFont(sf(13, QFont.Weight.Medium))
        title_lbl.setStyleSheet(f"color: {C['label']};")
        title_lbl.setWordWrap(True)

        text_col.addWidget(cat_lbl)
        text_col.addWidget(title_lbl)

        # 严重度标签（右侧）
        sev_pill = QLabel(self._sev["label"])
        sev_pill.setFont(sf(10, QFont.Weight.Medium))
        sev_pill.setFixedHeight(20)
        sev_pill.setContentsMargins(7, 0, 7, 0)
        sev_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sev_pill.setStyleSheet(f"""
            color: {self._sev['color']};
            background: {self._sev['bg']};
            border-radius: 10px;
        """)

        # 展开箭头
        self.arrow = QLabel("›")
        self.arrow.setFont(sf(16, QFont.Weight.Light))
        self.arrow.setStyleSheet(f"color: {C['label_tertiary']};")
        self.arrow.setFixedWidth(14)
        self.arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header.addWidget(dot)
        header.addLayout(text_col, 1)
        header.addWidget(sev_pill)
        header.addSpacing(6)
        header.addWidget(self.arrow)
        card_lay.addLayout(header)

        # ── 展开详情区 ──
        self.detail_widget = QWidget()
        self.detail_widget.setVisible(False)
        det_lay = QVBoxLayout(self.detail_widget)
        det_lay.setContentsMargins(22, 12, 0, 2)
        det_lay.setSpacing(10)

        # 分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {C['separator']}; border: none;")
        det_lay.addWidget(sep)

        # 问题描述
        detail_lbl = QLabel(self.issue.detail)
        detail_lbl.setFont(sf(12))
        detail_lbl.setStyleSheet(f"color: {C['label_secondary']};")
        detail_lbl.setWordWrap(True)
        det_lay.addWidget(detail_lbl)

        # 建议区块
        sug_box = QFrame()
        sug_box.setStyleSheet(f"""
            QFrame {{
                background: {C['blue_subtle']};
                border-radius: 8px;
                border-left: 2px solid {C['blue']};
            }}
        """)
        sug_lay = QVBoxLayout(sug_box)
        sug_lay.setContentsMargins(12, 10, 12, 10)
        sug_lay.setSpacing(4)

        sug_title = QLabel("优化建议")
        sug_title.setFont(sf(11, QFont.Weight.Medium))
        sug_title.setStyleSheet(f"color: {C['blue_hover']};")

        sug_text = QLabel(self.issue.suggestion)
        sug_text.setFont(sf(12))
        sug_text.setStyleSheet(f"color: {C['label']};")
        sug_text.setWordWrap(True)

        sug_lay.addWidget(sug_title)
        sug_lay.addWidget(sug_text)
        det_lay.addWidget(sug_box)

        card_lay.addWidget(self.detail_widget)
        outer.addWidget(self.card)
        self._update_card_style()

    def _update_card_style(self):
        radius = "10px"
        bg = C["bg_elevated"] if not self._expanded else C["bg_grouped"]
        self.card.setStyleSheet(f"""
            QFrame {{
                background: {bg};
                border-radius: {radius};
            }}
        """)

    def mousePressEvent(self, e):
        self._expanded = not self._expanded
        self.detail_widget.setVisible(self._expanded)
        self.arrow.setText("⌄" if self._expanded else "›")
        self._update_card_style()


# ─────────────────────────────────────────────────────────────────────────────
#  右侧结果面板
# ─────────────────────────────────────────────────────────────────────────────
class ResultPanel(QScrollArea):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                background: transparent; width: 4px; margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {C['bg_fill']}; border-radius: 2px; min-height: 30px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        self._container = QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._lay = QVBoxLayout(self._container)
        self._lay.setContentsMargins(28, 28, 28, 40)
        self._lay.setSpacing(0)
        self.setWidget(self._container)
        self._show_empty()

    def _clear(self):
        while self._lay.count():
            item = self._lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _show_empty(self):
        self._clear()
        self._lay.addStretch()
        wrap = QWidget()
        wrap_lay = QVBoxLayout(wrap)
        wrap_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wrap_lay.setSpacing(8)

        icon = QLabel("◎")
        icon.setFont(sf(36, QFont.Weight.Thin))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {C['bg_fill']};")

        hint = QLabel("输入或拖入网址开始检测")
        hint.setFont(sf(14))
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color: {C['label_quaternary']};")

        wrap_lay.addWidget(icon)
        wrap_lay.addWidget(hint)
        self._lay.addWidget(wrap)
        self._lay.addStretch()

    def show_loading(self, url: str):
        self._clear()
        self._lay.addStretch()
        wrap = QWidget()
        w_lay = QVBoxLayout(wrap)
        w_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        w_lay.setSpacing(12)

        self._spin_lbl = QLabel("◌")
        self._spin_lbl.setFont(sf(40, QFont.Weight.Thin))
        self._spin_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._spin_lbl.setStyleSheet(f"color: {C['blue']};")

        self.status_lbl = QLabel("正在分析…")
        self.status_lbl.setFont(sf(13))
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_lbl.setStyleSheet(f"color: {C['label_secondary']};")

        url_lbl = QLabel(url)
        url_lbl.setFont(sf(11))
        url_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        url_lbl.setStyleSheet(f"color: {C['label_tertiary']};")
        url_lbl.setWordWrap(True)

        w_lay.addWidget(self._spin_lbl)
        w_lay.addWidget(self.status_lbl)
        w_lay.addWidget(url_lbl)
        self._lay.addWidget(wrap)
        self._lay.addStretch()

        # 旋转动画（字符轮换模拟）
        self._spin_chars = ["◌", "◎", "●", "◉", "◎"]
        self._spin_idx = 0
        self._spin_timer = QTimer()
        self._spin_timer.timeout.connect(self._tick_spin)
        self._spin_timer.start(180)

    def _tick_spin(self):
        if hasattr(self, "_spin_lbl") and self._spin_lbl:
            self._spin_idx = (self._spin_idx + 1) % len(self._spin_chars)
            self._spin_lbl.setText(self._spin_chars[self._spin_idx])

    def _stop_spin(self):
        if hasattr(self, "_spin_timer"):
            self._spin_timer.stop()

    def show_error(self, url: str, error: str):
        self._stop_spin()
        self._clear()
        self._lay.addStretch()
        wrap = QWidget()
        w_lay = QVBoxLayout(wrap)
        w_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        w_lay.setSpacing(10)

        icon = QLabel("⊗")
        icon.setFont(sf(36, QFont.Weight.Thin))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"color: {C['red']};")

        msg = QLabel(f"无法访问该网站\n\n{error}")
        msg.setFont(sf(13))
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        msg.setWordWrap(True)
        msg.setStyleSheet(f"color: {C['label_secondary']};")

        w_lay.addWidget(icon)
        w_lay.addWidget(msg)
        self._lay.addWidget(wrap)
        self._lay.addStretch()

    def show_result(self, result: AnalysisResult):
        self._stop_spin()
        self._clear()

        # ── 网站信息头部 ──────────────────────────────────────────────────────
        header_widget = QWidget()
        h_lay = QVBoxLayout(header_widget)
        h_lay.setContentsMargins(0, 0, 0, 0)
        h_lay.setSpacing(3)

        site_title = QLabel(result.title)
        site_title.setFont(sf(20, QFont.Weight.Bold))
        site_title.setStyleSheet(f"color: {C['label']};")
        site_title.setWordWrap(True)

        site_url = QLabel(result.url)
        site_url.setFont(sf(12))
        site_url.setStyleSheet(f"color: {C['blue']};")
        site_url.setWordWrap(True)

        h_lay.addWidget(site_title)
        h_lay.addWidget(site_url)
        self._lay.addWidget(header_widget)
        self._lay.addSpacing(20)

        # ── 得分卡（毛玻璃感）────────────────────────────────────────────────
        score_card = QFrame()
        score_card.setStyleSheet(f"""
            QFrame {{
                background: {C['bg_elevated']};
                border-radius: 14px;
            }}
        """)
        sc_lay = QHBoxLayout(score_card)
        sc_lay.setContentsMargins(20, 18, 20, 18)
        sc_lay.setSpacing(20)

        ring = RingWidget()
        ring.set_score(result.score)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        if result.score >= 70:
            level, lc = "良好", C["green"]
        elif result.score >= 40:
            level, lc = "待改善", C["orange"]
        else:
            level, lc = "需重点优化", C["red"]

        score_label = QLabel("GEO 综合得分")
        score_label.setFont(sf(11))
        score_label.setStyleSheet(f"color: {C['label_tertiary']};")

        level_label = QLabel(level)
        level_label.setFont(sf(22, QFont.Weight.Bold))
        level_label.setStyleSheet(f"color: {lc};")

        # 问题统计 pills
        pills_row = QHBoxLayout()
        pills_row.setSpacing(6)
        pills_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        counts = {
            "critical": sum(1 for i in result.issues if i.severity == "critical"),
            "warning":  sum(1 for i in result.issues if i.severity == "warning"),
            "info":     sum(1 for i in result.issues if i.severity == "info"),
        }
        for sev, cnt in counts.items():
            if cnt == 0:
                continue
            s = SEVERITY_MAP[sev]
            pill = QLabel(f"{s['dot']} {s['label']} {cnt}")
            pill.setFont(sf(11, QFont.Weight.Medium))
            pill.setContentsMargins(8, 3, 8, 3)
            pill.setStyleSheet(f"color:{s['color']}; background:{s['bg']}; border-radius:9px;")
            pills_row.addWidget(pill)

        info_col.addWidget(score_label)
        info_col.addWidget(level_label)
        info_col.addLayout(pills_row)
        info_col.addStretch()

        sc_lay.addWidget(ring)
        sc_lay.addLayout(info_col, 1)
        self._lay.addWidget(score_card)
        self._lay.addSpacing(16)

        # ── AI 总结卡 ─────────────────────────────────────────────────────────
        if result.ai_summary:
            ai_card = QFrame()
            ai_card.setStyleSheet(f"""
                QFrame {{
                    background: {C['bg_elevated']};
                    border-radius: 14px;
                    border-left: 3px solid {C['indigo']};
                }}
            """)
            ai_lay = QVBoxLayout(ai_card)
            ai_lay.setContentsMargins(18, 14, 18, 16)
            ai_lay.setSpacing(8)

            ai_header = QHBoxLayout()
            ai_icon = QLabel("✦")
            ai_icon.setFont(sf(12))
            ai_icon.setStyleSheet(f"color: {C['indigo']};")
            ai_title_lbl = QLabel("AI 综合分析")
            ai_title_lbl.setFont(sf(12, QFont.Weight.Medium))
            ai_title_lbl.setStyleSheet(f"color: {C['indigo']};")
            ai_header.addWidget(ai_icon)
            ai_header.addWidget(ai_title_lbl)
            ai_header.addStretch()

            ai_text = QLabel(result.ai_summary)
            ai_text.setFont(sf(13))
            ai_text.setStyleSheet(f"color: {C['label_secondary']};")
            ai_text.setWordWrap(True)

            ai_lay.addLayout(ai_header)
            ai_lay.addWidget(ai_text)
            self._lay.addWidget(ai_card)
            self._lay.addSpacing(16)

        # ── 问题列表 ──────────────────────────────────────────────────────────
        if result.issues:
            section_lbl = QLabel(f"检测问题  {len(result.issues)}")
            section_lbl.setFont(sf(11, QFont.Weight.Medium))
            section_lbl.setStyleSheet(f"color: {C['label_tertiary']};")
            self._lay.addWidget(section_lbl)
            self._lay.addSpacing(8)

            sorted_issues = sorted(
                result.issues,
                key=lambda x: {"critical": 0, "warning": 1, "info": 2}.get(x.severity, 3)
            )

            # 卡片列表（圆角组合，相邻卡片无间隙，首尾圆角）
            cards_wrap = QWidget()
            cards_lay = QVBoxLayout(cards_wrap)
            cards_lay.setContentsMargins(0, 0, 0, 0)
            cards_lay.setSpacing(1)  # 1px 分隔线感

            for idx, issue in enumerate(sorted_issues):
                card = IssueCard(issue, idx)
                cards_lay.addWidget(card)

            self._lay.addWidget(cards_wrap)
        else:
            ok_card = QFrame()
            ok_card.setStyleSheet(f"""
                QFrame {{
                    background: {C['green_bg']};
                    border-radius: 12px;
                }}
            """)
            ok_lay = QHBoxLayout(ok_card)
            ok_lay.setContentsMargins(16, 14, 16, 14)
            ok_lbl = QLabel("✓  未发现明显 GEO 问题，继续保持！")
            ok_lbl.setFont(sf(13, QFont.Weight.Medium))
            ok_lbl.setStyleSheet(f"color: {C['green']};")
            ok_lay.addWidget(ok_lbl)
            self._lay.addWidget(ok_card)

        self._lay.addStretch()


# ─────────────────────────────────────────────────────────────────────────────
#  主窗口
# ─────────────────────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GEO Checker")
        self.setMinimumSize(920, 620)
        self.resize(1120, 720)
        self._thread = None
        self._apply_base_style()
        self._build_ui()

    def _apply_base_style(self):
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background: {C['bg_base']};
                color: {C['label']};
                font-family: -apple-system, "SF Pro Text", "PingFang SC",
                             "Microsoft YaHei", Arial, sans-serif;
            }}
            QLineEdit {{
                background: {C['bg_grouped']};
                color: {C['label']};
                border: 1px solid {C['separator_opaque']};
                border-radius: 9px;
                padding: 9px 14px;
                font-size: 13px;
                selection-background-color: {C['blue']};
            }}
            QLineEdit:focus {{
                border: 1.5px solid {C['blue']};
                background: {C['bg_elevated']};
            }}
            QLineEdit::placeholder {{
                color: {C['label_quaternary']};
            }}
            QPushButton#primaryBtn {{
                background: {C['blue']};
                color: white;
                border: none;
                border-radius: 9px;
                padding: 9px 0;
                font-size: 13px;
                font-weight: 500;
            }}
            QPushButton#primaryBtn:hover {{
                background: {C['blue_hover']};
            }}
            QPushButton#primaryBtn:pressed {{
                background: {C['blue_pressed']};
            }}
            QPushButton#primaryBtn:disabled {{
                background: {C['bg_fill']};
                color: {C['label_tertiary']};
            }}
            QPushButton#ghostBtn {{
                background: {C['bg_grouped']};
                color: {C['label_secondary']};
                border: none;
                border-radius: 9px;
                padding: 9px 0;
                font-size: 13px;
            }}
            QPushButton#ghostBtn:hover {{
                background: {C['bg_tertiary']};
                color: {C['label']};
            }}
        """)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_lay = QHBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # ── 左侧边栏 ──────────────────────────────────────────────────────────
        sidebar = QWidget()
        sidebar.setFixedWidth(320)
        sidebar.setStyleSheet(f"background: {C['bg_elevated']};")
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(24, 32, 24, 24)
        sb_lay.setSpacing(0)

        # App 标题
        app_name = QLabel("GEO Checker")
        app_name.setFont(sf(20, QFont.Weight.Bold))
        app_name.setStyleSheet(f"color: {C['label']};")

        app_sub = QLabel("AI 搜索引擎优化检测")
        app_sub.setFont(sf(12))
        app_sub.setStyleSheet(f"color: {C['label_tertiary']};")
        app_sub.setContentsMargins(0, 2, 0, 0)

        sb_lay.addWidget(app_name)
        sb_lay.addWidget(app_sub)
        sb_lay.addSpacing(28)

        # 拖拽区
        self.drop_zone = DropZone()
        self.drop_zone.url_dropped.connect(self._on_url)
        sb_lay.addWidget(self.drop_zone)
        sb_lay.addSpacing(14)

        # 输入框
        input_hint = QLabel("或手动输入网址")
        input_hint.setFont(sf(11))
        input_hint.setStyleSheet(f"color: {C['label_tertiary']};")
        sb_lay.addWidget(input_hint)
        sb_lay.addSpacing(6)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://your-store.com")
        self.url_input.setFont(sf(13))
        self.url_input.returnPressed.connect(self._on_analyze)
        sb_lay.addWidget(self.url_input)
        sb_lay.addSpacing(10)

        # 按钮行
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.analyze_btn = AnimatedButton("开始检测", style="primary")
        self.analyze_btn.clicked.connect(self._on_analyze)

        self.clear_btn = AnimatedButton("清空", style="ghost")
        self.clear_btn.setFixedWidth(72)
        self.clear_btn.clicked.connect(self._on_clear)

        btn_row.addWidget(self.analyze_btn, 1)
        btn_row.addWidget(self.clear_btn)
        sb_lay.addLayout(btn_row)
        sb_lay.addSpacing(28)

        # 分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {C['separator']}; border: none;")
        sb_lay.addWidget(sep)
        sb_lay.addSpacing(20)

        # 检测维度列表
        dims_title = QLabel("检测维度")
        dims_title.setFont(sf(11, QFont.Weight.Medium))
        dims_title.setStyleSheet(f"color: {C['label_tertiary']};")
        sb_lay.addWidget(dims_title)
        sb_lay.addSpacing(10)

        dims = [
            ("结构化数据",    "JSON-LD · Schema.org"),
            ("页面元数据",    "Title · Description · OG"),
            ("内容质量",      "深度 · 标题层级"),
            ("权威与可信度",  "E-E-A-T 信号"),
            ("技术优化",      "Canonical · hreflang · Alt"),
            ("内容新鲜度",    "时间戳 · 更新信号"),
            ("引用与链接",    "外链质量 · 内容营销"),
        ]
        for name, desc in dims:
            row = QHBoxLayout()
            row.setSpacing(0)
            row.setContentsMargins(0, 3, 0, 3)

            dot = QLabel("·")
            dot.setFont(sf(16))
            dot.setFixedWidth(16)
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot.setStyleSheet(f"color: {C['blue']};")

            name_lbl = QLabel(name)
            name_lbl.setFont(sf(12, QFont.Weight.Medium))
            name_lbl.setStyleSheet(f"color: {C['label_secondary']};")
            name_lbl.setFixedWidth(100)

            desc_lbl = QLabel(desc)
            desc_lbl.setFont(sf(11))
            desc_lbl.setStyleSheet(f"color: {C['label_tertiary']};")

            row.addWidget(dot)
            row.addSpacing(6)
            row.addWidget(name_lbl)
            row.addWidget(desc_lbl, 1)
            sb_lay.addLayout(row)

        sb_lay.addStretch()

        # 底部版本号
        ver = QLabel("GEO Checker  v2.0")
        ver.setFont(sf(10))
        ver.setStyleSheet(f"color: {C['label_quaternary']};")
        sb_lay.addWidget(ver)

        # ── 竖向分隔线 ────────────────────────────────────────────────────────
        vline = QFrame()
        vline.setFrameShape(QFrame.Shape.VLine)
        vline.setFixedWidth(1)
        vline.setStyleSheet(f"background: {C['separator']}; border: none;")

        # ── 右侧主区域 ────────────────────────────────────────────────────────
        right = QWidget()
        right.setStyleSheet(f"background: {C['bg_base']};")
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(0)

        # 顶栏（标题栏风格）
        topbar = QWidget()
        topbar.setFixedHeight(52)
        topbar.setStyleSheet(f"""
            background: {C['bg_elevated']};
            border-bottom: 1px solid {C['separator']};
        """)
        tb_lay = QHBoxLayout(topbar)
        tb_lay.setContentsMargins(24, 0, 24, 0)

        tb_title = QLabel("检测结果")
        tb_title.setFont(sf(14, QFont.Weight.Medium))
        tb_title.setStyleSheet(f"color: {C['label']};")

        self.tb_status = QLabel("等待输入")
        self.tb_status.setFont(sf(12))
        self.tb_status.setStyleSheet(f"color: {C['label_tertiary']};")

        tb_lay.addWidget(tb_title)
        tb_lay.addStretch()
        tb_lay.addWidget(self.tb_status)

        r_lay.addWidget(topbar)

        # 结果面板
        self.result_panel = ResultPanel()
        r_lay.addWidget(self.result_panel)

        # 组合
        root_lay.addWidget(sidebar)
        root_lay.addWidget(vline)
        root_lay.addWidget(right, 1)

    # ── 事件 ──────────────────────────────────────────────────────────────────
    def _on_url(self, url: str):
        self.url_input.setText(url)
        self._start(url)

    def _on_analyze(self):
        url = self.url_input.text().strip()
        if url:
            self._start(url)

    def _on_clear(self):
        self.url_input.clear()
        self.result_panel._show_empty()
        self.tb_status.setText("等待输入")

    def _start(self, url: str):
        if self._thread and self._thread.isRunning():
            return
        self.analyze_btn.set_enabled(False)
        self.analyze_btn.set_text("检测中…")
        self.tb_status.setText(f"正在分析 {url}")
        self.result_panel.show_loading(url)

        self._thread = AnalyzerThread(url)
        self._thread.finished.connect(self._on_done)
        self._thread.start()

    def _on_done(self, result: AnalysisResult):
        self.analyze_btn.set_enabled(True)
        self.analyze_btn.set_text("开始检测")
        if result.error:
            self.tb_status.setText("分析失败")
            self.result_panel.show_error(result.url, result.error)
        else:
            self.tb_status.setText(
                f"得分 {result.score}/100  ·  {len(result.issues)} 项问题"
            )
            self.result_panel.show_result(result)


# ─────────────────────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("GEO Checker")
    app.setStyle("Fusion")

    # Fusion 暗色 Palette
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,          QColor(C["bg_base"]))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor(C["label"]))
    pal.setColor(QPalette.ColorRole.Base,            QColor(C["bg_elevated"]))
    pal.setColor(QPalette.ColorRole.AlternateBase,   QColor(C["bg_grouped"]))
    pal.setColor(QPalette.ColorRole.Text,            QColor(C["label"]))
    pal.setColor(QPalette.ColorRole.Button,          QColor(C["bg_grouped"]))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor(C["label"]))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor(C["blue"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(C["label_quaternary"]))
    app.setPalette(pal)

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
