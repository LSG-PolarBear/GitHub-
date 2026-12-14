
import os
import subprocess

from PyQt5.QtCore import (
    QObject,
    QPointF,
    QRectF,
    QRunnable,
    Qt,
    QThreadPool,
    QTimer,
    QUrl,
    pyqtSignal,
)
from PyQt5.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PyQt5.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QInputDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.downloader import DownloadWorker
from app.mirrors import all_mirrors, append_to_pool, human_speed, pool_file, probe
from app.url_tool import (
    LinkError,
    apply_mirror,
    clean_input,
    default_download_dir,
    mirror_supported,
    resolve_target,
)

C = {
    "rail": "#121821",
    "accent": "#2F6BFF",
    "accent2": "#5B8CFF",
    "text": "#191C23",
    "sub": "#7C8698",
    "line": "#E5E8EF",
    "page": "#F5F6F9",
    "card": "#FFFFFF",
    "fill": "#F7F8FB",
    "ok": "#22C55E",
    "bad": "#EF4444",
}

FONT_STACK = '"PingFang SC","HarmonyOS Sans SC","Microsoft YaHei UI","Segoe UI","Noto Sans CJK SC"'

QSS = """
QWidget {
    color: %(text)s;
    font-family: %(font)s;
    font-size: 13px;
}
QWidget#page { background: %(page)s; }
QFrame#rail { background: %(rail)s; }
QFrame#card {
    background: %(card)s;
    border: 1px solid %(line)s;
    border-radius: 12px;
}
QLabel#secTitle { font-size: 15px; font-weight: 600; }
QLabel#secHint  { color: %(sub)s; font-size: 11px; }
QLabel#num {
    color: %(accent)s;
    background: #EDF2FF;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 7px;
}
QLabel#status    { color: %(sub)s; font-size: 11px; }
QLabel#statusBad { color: %(bad)s; font-size: 11px; }
QLabel#metric    { color: %(sub)s; font-size: 11px; }
QLabel#railBrand { color: #FFFFFF; font-size: 15px; font-weight: 600; }
QLabel#railSub   { color: #758399; font-size: 11px; }
QLabel#railTip   { color: #5E6A7C; font-size: 10px; }
QLineEdit {
    background: %(fill)s;
    border: 1px solid %(line)s;
    border-radius: 8px;
    padding: 0 12px;
    color: %(text)s;
    selection-background-color: %(accent)s;
}
QLineEdit:focus { border: 1px solid #9FBBFF; background: #FFFFFF; }
QPushButton#primary {
    color: #FFFFFF;
    font-weight: 600;
    border: none;
    border-radius: 8px;
    background: %(accent)s;
}
QPushButton#primary:hover { background: #4479FF; }
QPushButton#primary:pressed { background: #2357DA; }
QPushButton#primary:disabled { background: #C9D5EE; color: #F4F7FD; }
QPushButton#outline {
    background: #FFFFFF;
    border: 1px solid %(line)s;
    border-radius: 8px;
    color: #3D4757;
}
QPushButton#outline:hover { border: 1px solid #C4D0E4; background: #FAFBFE; }
QPushButton#outline:disabled { color: #AEB6C4; }
QLabel#railSection { color: #5E6B80; font-size: 10px; letter-spacing: 1px; }
QLabel#railNote { color: #67748A; font-size: 10px; }
QPushButton#railBtn {
    color: #CBD6E6;
    font-size: 12px;
    text-align: left;
    padding: 0 10px;
    border: 1px solid #22303F;
    border-radius: 7px;
    background: #18202B;
}
QPushButton#railBtn:hover { border-color: #2F4A6B; background: #1D2836; color: #FFFFFF; }
QPushButton#railBtn:pressed { background: #151C26; }
QPushButton#railBtn:disabled { color: #4B5666; border-color: #1C2531; background: #151B24; }
QPushButton#ghost {
    border: none;
    color: #5B6678;
    font-weight: 500;
}
QPushButton#ghost:hover { color: %(accent)s; }
QPushButton#ghost:disabled { color: #B4BCC9; }
QScrollArea { border: none; }
QScrollBar:vertical { background: #FFFFFF; width: 8px; margin: 2px 0; }
QScrollBar::handle:vertical { background: #D9DEE8; border-radius: 4px; min-height: 26px; }
QScrollBar::handle:vertical:hover { background: #C3CBD9; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: #FFFFFF; }
""" % {
    "text": C["text"], "font": FONT_STACK, "page": C["page"], "rail": C["rail"],
    "card": C["card"], "line": C["line"], "sub": C["sub"], "accent": C["accent"],
    "fill": C["fill"], "bad": C["bad"],
}


def app_icon(size=64):
    pix = QPixmap(size, size)
    pix.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0.0, QColor("#5B8CFF"))
    gradient.setColorAt(1.0, QColor("#2F6BFF"))
    plate = QPainterPath()
    plate.addRoundedRect(QRectF(3, 3, size - 6, size - 6), size * 0.24, size * 0.24)
    painter.fillPath(plate, gradient)
    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(size * 0.085)
    painter.setPen(pen)
    painter.drawLine(QPointF(size / 2, size * 0.28), QPointF(size / 2, size * 0.62))
    arrow = QPainterPath()
    arrow.moveTo(size * 0.33, size * 0.5)
    arrow.lineTo(size / 2, size * 0.66)
    arrow.lineTo(size * 0.67, size * 0.5)
    painter.drawPath(arrow)
    painter.end()
    return pix


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")


class ProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._value = 0.0
        self._indeterminate = False
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def set_value(self, ratio):
        self._value = max(0.0, min(1.0, ratio))
        if not self._indeterminate:
            self.update()

    def set_indeterminate(self, flag):
        if flag == self._indeterminate:
            return
        self._indeterminate = flag
        if flag:
            self._phase = 0.0
            self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _tick(self):
        self._phase = (self._phase + 0.04) % 1.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        radius = self.height() / 2.0
        track = QPainterPath()
        track.addRoundedRect(QRectF(0, 0, self.width(), self.height()), radius, radius)
        painter.fillPath(track, QColor("#E9ECF2"))
        if self._indeterminate:
            span = 0.32
            start = self._phase * (1.0 + span)
            bar = QRectF(min(start, 1.0 - span) * self.width(), 0, span * self.width(), self.height())
        else:
            if self._value <= 0:
                return
            bar = QRectF(0, 0, max(self.height(), self.width() * self._value), self.height())
        fill = QPainterPath()
        fill.addRoundedRect(bar, radius, radius)
        gradient = QLinearGradient(bar.left(), 0, bar.right(), 0)
        gradient.setColorAt(0.0, QColor(C["accent"]))
        gradient.setColorAt(1.0, QColor(C["accent2"]))
        painter.fillPath(fill, gradient)


class StepItem(QWidget):
    def __init__(self, index, title, desc, parent=None):
        super().__init__(parent)
        self._index = index

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(11)

        self.badge = QLabel(str(index + 1))
        self.badge.setFixedSize(24, 24)
        self.badge.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.badge, 0, Qt.AlignTop)

        text_box = QVBoxLayout()
        text_box.setContentsMargins(0, 1, 0, 0)
        text_box.setSpacing(2)
        self.title = QLabel(title)
        self.desc = QLabel(desc)
        text_box.addWidget(self.title)
        text_box.addWidget(self.desc)
        layout.addLayout(text_box, 1)

        self.set_state("idle")

    def set_state(self, state):
        if state == "active":
            badge = "background:#2F6BFF;color:#FFFFFF;border-radius:12px;font-size:11px;font-weight:600;"
            title = "color:#FFFFFF;font-size:12px;font-weight:600;"
            desc = "color:#8FA0BB;font-size:10px;"
        elif state == "done":
            badge = "background:#1D2B3D;color:#4ADE80;border-radius:12px;font-size:11px;font-weight:600;"
            title = "color:#B7C2D2;font-size:12px;"
            desc = "color:#5E6B80;font-size:10px;"
        else:
            badge = "background:#1C2532;color:#66738A;border-radius:12px;font-size:11px;font-weight:600;"
            title = "color:#6E7A8C;font-size:12px;"
            desc = "color:#4C5769;font-size:10px;"
        self.badge.setStyleSheet(badge)
        self.badge.setText("✓" if state == "done" else str(self._index + 1))
        self.title.setStyleSheet(title)
        self.desc.setStyleSheet(desc)


class MirrorRow(QFrame):
    clicked = pyqtSignal(str)

    HEIGHT = 58

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self._selected = False
        self._hover = False
        self.setFixedHeight(self.HEIGHT)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def select(self, flag):
        if self._selected != flag:
            self._selected = flag
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()

    def leaveEvent(self, event):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.data["name"])

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        if self._selected:
            fill, border = QColor("#F1F6FF"), QColor("#B7CCFF")
        elif self._hover:
            fill, border = QColor("#F8FAFE"), QColor("#DDE4EF")
        else:
            fill, border = QColor("#FFFFFF"), QColor("#E7EAF1")

        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        painter.fillPath(path, fill)
        painter.setPen(QPen(border, 1))
        painter.drawPath(path)

        if self._selected:
            bar = QPainterPath()
            bar.addRoundedRect(QRectF(rect.left() + 1, rect.top() + 8, 3, rect.height() - 16), 1.5, 1.5)
            painter.fillPath(bar, QColor(C["accent"]))

        data = self.data
        center_y = rect.center().y()
        if self._selected:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(C["accent"]))
            painter.drawEllipse(QPointF(26, center_y), 6.0, 6.0)
            painter.setPen(QPen(QColor("#FFFFFF"), 1.6))
            check = QPainterPath()
            check.moveTo(23.6, center_y)
            check.lineTo(25.3, center_y + 2.0)
            check.lineTo(28.6, center_y - 1.9)
            painter.drawPath(check)
        else:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(C["ok"] if data.get("ok") else C["bad"]))
            painter.drawEllipse(QPointF(26, center_y), 4.0, 4.0)

        name_font = QFont(self.font())
        name_font.setPixelSize(14)
        name_font.setBold(True)
        painter.setFont(name_font)
        painter.setPen(QColor(C["text"]))
        painter.drawText(QRectF(44, 7, rect.width() - 300, 22), Qt.AlignLeft | Qt.AlignVCenter, data["name"])

        note_font = QFont(self.font())
        note_font.setPixelSize(11)
        painter.setFont(note_font)
        metrics = QFontMetrics(note_font)
        painter.setPen(QColor("#8A94A6"))
        painter.drawText(
            QRectF(44, 28, rect.width() - 300, 19),
            Qt.AlignLeft | Qt.AlignVCenter,
            metrics.elidedText(data.get("note", ""), Qt.ElideRight, int(rect.width() - 310)),
        )

        speed_font = QFont(self.font())
        speed_font.setPixelSize(13)
        speed_font.setBold(True)
        painter.setFont(speed_font)
        reliable = data.get("reliable", True)
        painter.setPen(QColor(C["accent"] if reliable else "#9AA5B8"))
        painter.drawText(
            QRectF(rect.width() - 206, 7, 176, 22),
            Qt.AlignRight | Qt.AlignVCenter,
            human_speed(data.get("speed", 0)) if reliable else "小文件",
        )

        painter.setFont(note_font)
        painter.setPen(QColor("#8A94A6"))
        painter.drawText(
            QRectF(rect.width() - 206, 28, 176, 19),
            Qt.AlignRight | Qt.AlignVCenter,
            "%d ms · %s" % (int(data.get("latency", 0)), data.get("kind_label", "代理")),
        )


class _ProbeSignals(QObject):
    result = pyqtSignal(int, dict)


class _ProbeJob(QRunnable):
    def __init__(self, generation, mirror, target, signals, gen_getter):
        super().__init__()
        self.generation = generation
        self.mirror = mirror
        self.target = target
        self.signals = signals
        self._gen_getter = gen_getter

    def run(self):
        result = probe(
            self.mirror,
            self.target,
            cancel=lambda: self._gen_getter() != self.generation,
        )
        self.signals.result.emit(self.generation, result)


class MainWindow(QWidget):
    MIN_W, MIN_H = 900, 660

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GitHub 加速下载器")
        self.setWindowIcon(QIcon(app_icon(64)))
        self.setMinimumSize(self.MIN_W, self.MIN_H)
        self.resize(1010, 810)

        self._gen = 0
        self._pending = 0
        self._results = []
        self._rows = []
        self._selected = None
        self._target = ""
        self._suggest_name = ""
        self._worker = None
        self._last_path = ""
        self._total_mirrors = 0

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(24)
        self._probe_signals = _ProbeSignals(self)
        self._probe_signals.result.connect(self._on_probe)

        self._build_ui()
        self._set_step(0)

    # ----------------------------------------------------- 布局

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_rail())

        page = QWidget()
        page.setObjectName("page")
        root.addWidget(page, 1)

        column = QVBoxLayout(page)
        column.setContentsMargins(26, 22, 26, 22)
        column.setSpacing(16)
        column.addWidget(self._build_link_card())
        column.addWidget(self._build_mirror_card(), 1)
        column.addWidget(self._build_save_card())

    def _build_rail(self):
        rail = QFrame()
        rail.setObjectName("rail")
        rail.setFixedWidth(226)

        box = QVBoxLayout(rail)
        box.setContentsMargins(24, 26, 24, 22)
        box.setSpacing(0)
        box.setAlignment(Qt.AlignTop)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(app_icon(38))
        brand_row.addWidget(mark, 0, Qt.AlignVCenter)

        name_box = QVBoxLayout()
        name_box.setSpacing(3)
        brand = QLabel("GitHub 加速")
        brand.setObjectName("railBrand")
        sub = QLabel("镜像测速 · 断点续传")
        sub.setObjectName("railSub")
        name_box.addWidget(brand)
        name_box.addWidget(sub)
        brand_row.addLayout(name_box, 1)
        box.addLayout(brand_row)

        box.addSpacing(34)

        steps_title = QLabel("操作步骤")
        steps_title.setStyleSheet("color:#5E6B80;font-size:10px;letter-spacing:1px;")
        box.addWidget(steps_title)
        box.addSpacing(12)

        self.steps = []
        labels = (
            ("输入链接", "粘贴仓库或 Release 地址"),
            ("选择镜像", "测速后挑一个能用的"),
            ("保存下载", "选目录，支持续传"),
        )
        for index, (title, desc) in enumerate(labels):
            item = StepItem(index, title, desc)
            self.steps.append(item)
            box.addWidget(item)
            box.addSpacing(18)

        box.addSpacing(6)
        box.addWidget(self._rail_divider())
        box.addSpacing(14)

        pool_title = QLabel("镜像池")
        pool_title.setObjectName("railSection")
        box.addWidget(pool_title)
        box.addSpacing(9)

        self.pool_btn = QPushButton("打开镜像池文件")
        self.pool_btn.setObjectName("railBtn")
        self.pool_btn.setFixedHeight(30)
        self.pool_btn.setCursor(Qt.PointingHandCursor)
        self.pool_btn.setToolTip("用记事本打开镜像池，改完点「重新测速」")
        self.pool_btn.clicked.connect(self._open_pool)
        box.addWidget(self.pool_btn)
        box.addSpacing(7)

        self.add_btn = QPushButton("＋  添加一条前缀镜像")
        self.add_btn.setObjectName("railBtn")
        self.add_btn.setFixedHeight(30)
        self.add_btn.setCursor(Qt.PointingHandCursor)
        self.add_btn.setToolTip("往镜像池追加一条前缀镜像")
        self.add_btn.clicked.connect(self._add_mirror)
        box.addWidget(self.add_btn)
        box.addSpacing(6)

        self.pool_note = QLabel("加一条前缀镜像：\n把域名拼在原链接前面\nghfast.top/ + github.com/…\n换自己的域名也照样测速")
        self.pool_note.setObjectName("railNote")
        self.pool_note.setWordWrap(True)
        box.addWidget(self.pool_note)
        box.addSpacing(10)

        self.retest_btn = QPushButton("重新测速")
        self.retest_btn.setObjectName("railBtn")
        self.retest_btn.setFixedHeight(30)
        self.retest_btn.setCursor(Qt.PointingHandCursor)
        self.retest_btn.setToolTip("让全部镜像重新跑一遍速度测试")
        self.retest_btn.clicked.connect(self.start_convert)
        box.addWidget(self.retest_btn)

        box.addStretch(1)
        return rail

    def _rail_divider(self):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#1E2836;")
        return line

    def _section_head(self, number, title, hint, extra=None):
        head = QHBoxLayout()
        head.setSpacing(9)
        chip = QLabel(number)
        chip.setObjectName("num")
        head.addWidget(chip, 0, Qt.AlignVCenter)
        name = QLabel(title)
        name.setObjectName("secTitle")
        head.addWidget(name, 0, Qt.AlignVCenter)
        if hint:
            note = QLabel(hint)
            note.setObjectName("secHint")
            head.addWidget(note, 0, Qt.AlignVCenter)
            head.addSpacing(2)
        head.addStretch(1)
        if extra:
            head.addSpacing(4)
            for index, widget in enumerate(extra):
                if index:
                    head.addSpacing(6)
                head.addWidget(widget, 0, Qt.AlignVCenter)
        return head

    def _build_link_card(self):
        card = Card()
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(11)

        box.addLayout(self._section_head("01", "资源链接", "仓库 / Release / raw 文件都可以"))

        row = QHBoxLayout()
        row.setSpacing(10)
        self.input = QLineEdit()
        self.input.setFixedHeight(38)
        self.input.setPlaceholderText("https://github.com/用户名/仓库/releases/download/v1.0/app.zip")
        self.input.returnPressed.connect(self.start_convert)
        row.addWidget(self.input, 1)

        self.paste_btn = QPushButton("粘贴")
        self.paste_btn.setObjectName("outline")
        self.paste_btn.setFixedSize(62, 38)
        self.paste_btn.setCursor(Qt.PointingHandCursor)
        self.paste_btn.clicked.connect(self._paste)
        row.addWidget(self.paste_btn)

        self.convert_btn = QPushButton("开始转换")
        self.convert_btn.setObjectName("primary")
        self.convert_btn.setFixedSize(110, 38)
        self.convert_btn.setCursor(Qt.PointingHandCursor)
        self.convert_btn.clicked.connect(self.start_convert)
        row.addWidget(self.convert_btn)
        box.addLayout(row)

        self.link_status = QLabel("输入链接后点击「开始转换」，会并行测速全部内置镜像")
        self.link_status.setObjectName("status")
        box.addWidget(self.link_status)
        return card

    def _build_mirror_card(self):
        card = Card()
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 16, 20, 14)
        box.setSpacing(10)

        self.mirror_count = QLabel("未测速")
        self.mirror_count.setObjectName("secHint")

        box.addLayout(
            self._section_head(
                "02", "加速镜像", "按速度排序，点一行选中", [self.mirror_count]
            )
        )

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        holder = QWidget()
        holder.setAutoFillBackground(False)
        self.row_layout = QVBoxLayout(holder)
        self.row_layout.setContentsMargins(0, 0, 6, 0)
        self.row_layout.setSpacing(7)

        self.empty_tag = QLabel("输入链接并开始转换后，测速结果会按速度排序显示在这里")
        self.empty_tag.setObjectName("secHint")
        self.empty_tag.setAlignment(Qt.AlignCenter)
        self.empty_tag.setMinimumHeight(220)
        self.row_layout.addWidget(self.empty_tag)

        self.row_layout.addStretch(1)
        self.scroll.setWidget(holder)

        viewport = self.scroll.viewport()
        palette = viewport.palette()
        palette.setColor(QPalette.Base, QColor("#FFFFFF"))
        palette.setColor(QPalette.Window, QColor("#FFFFFF"))
        viewport.setPalette(palette)
        viewport.setAutoFillBackground(True)
        viewport.setStyleSheet("background: #FFFFFF;")

        box.addWidget(self.scroll, 1)
        return card

    def _build_save_card(self):
        card = Card()
        box = QVBoxLayout(card)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(11)

        box.addLayout(self._section_head("03", "保存与下载", "中断后再点一次下载会接着传"))

        row = QHBoxLayout()
        row.setSpacing(10)
        self.path_edit = QLineEdit()
        self.path_edit.setFixedHeight(38)
        self.path_edit.setPlaceholderText("选择保存位置…")
        row.addWidget(self.path_edit, 1)

        self.browse_btn = QPushButton("浏览")
        self.browse_btn.setObjectName("outline")
        self.browse_btn.setFixedSize(62, 38)
        self.browse_btn.setCursor(Qt.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse)
        row.addWidget(self.browse_btn)
        box.addLayout(row)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(14)
        self.bar = ProgressBar()
        progress_row.addWidget(self.bar, 1)
        self.metric = QLabel("待开始")
        self.metric.setObjectName("metric")
        self.metric.setMinimumWidth(200)
        self.metric.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        progress_row.addWidget(self.metric)
        box.addLayout(progress_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(10)
        self.stage = QLabel("")
        self.stage.setObjectName("status")
        action_row.addWidget(self.stage, 1)

        self.open_btn = QPushButton("打开文件夹")
        self.open_btn.setObjectName("ghost")
        self.open_btn.setFixedHeight(38)
        self.open_btn.setCursor(Qt.PointingHandCursor)
        self.open_btn.clicked.connect(self._open_folder)
        self.open_btn.setVisible(False)
        action_row.addWidget(self.open_btn)

        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setObjectName("ghost")
        self.cancel_btn.setFixedHeight(38)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self._cancel_download)
        self.cancel_btn.setVisible(False)
        action_row.addWidget(self.cancel_btn)

        self.dl_btn = QPushButton("开始下载")
        self.dl_btn.setObjectName("primary")
        self.dl_btn.setFixedSize(110, 38)
        self.dl_btn.setCursor(Qt.PointingHandCursor)
        self.dl_btn.clicked.connect(self.start_download)
        action_row.addWidget(self.dl_btn)
        box.addLayout(action_row)
        return card

    # ----------------------------------------------------- 状态

    def _set_step(self, active):
        for index, item in enumerate(self.steps):
            if index < active:
                item.set_state("done")
            elif index == active:
                item.set_state("active")
            else:
                item.set_state("idle")

    def _apply_state(self):
        busy = self._worker is not None and self._worker.isRunning()
        converting = self._pending > 0
        ready = self._selected is not None and not converting

        self.convert_btn.setEnabled(not converting and not busy)
        self.convert_btn.setText("测速中…" if converting else "开始转换")
        self.retest_btn.setEnabled(not converting and not busy and bool(self._target))
        self.dl_btn.setEnabled(ready and not busy)
        self.dl_btn.setText("下载中…" if busy else "开始下载")
        self.cancel_btn.setVisible(busy)
        self.browse_btn.setEnabled(not busy)

    def _set_status(self, text, bad=False):
        self.link_status.setText(text)
        self.link_status.setObjectName("statusBad" if bad else "status")
        self.link_status.style().unpolish(self.link_status)
        self.link_status.style().polish(self.link_status)

    # ----------------------------------------------------- 转换 / 测速

    def _paste(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.input.setText(text)

    def start_convert(self):
        if self._pending > 0:
            return
        try:
            url = clean_input(self.input.text())
            target, note, suggest = resolve_target(url)
        except LinkError as exc:
            self._set_status(str(exc), bad=True)
            return

        self._target = target
        self._suggest_name = suggest
        self.input.setText(url)
        self._set_status("%s · 正在并行测速…" % note)

        if not self.path_edit.text().strip():
            self.path_edit.setText(os.path.join(default_download_dir(), suggest))

        self._gen += 1
        generation = self._gen
        self._results = []
        self._selected = None
        self._clear_rows()

        candidates = [m for m in all_mirrors() if mirror_supported(m, target)]
        if not candidates:
            self._set_status("没有镜像支持这类链接", bad=True)
            self._apply_state()
            return

        self._pending = len(candidates)
        self._total_mirrors = len(candidates)
        self.empty_tag.setVisible(True)
        self.empty_tag.setText("正在测速 0 / %d…" % self._pending)
        self.mirror_count.setText("测速中")
        self._set_step(1)
        self._apply_state()

        for mirror in candidates:
            job = _ProbeJob(generation, mirror, target, self._probe_signals, lambda: self._gen)
            self._pool.start(job)

    def _on_probe(self, generation, result):
        if generation != self._gen:
            return
        self._pending = max(0, self._pending - 1)
        if result.get("ok"):
            self._results.append(result)
        self.mirror_count.setText("已就绪 %d 个" % len(self._results))
        total = self._total_mirrors
        self.empty_tag.setText("正在测速 · 已完成 %d / %d" % (total - self._pending, total))
        if self._pending == 0:
            self._finalize()

    def _finalize(self):
        results = sorted(self._results, key=lambda item: item.get("score", 0), reverse=True)
        for item in results:
            item["kind_label"] = "域名替换" if item["kind"] == "host" else "前缀代理"

        self._clear_rows()
        if not results:
            self.empty_tag.setVisible(True)
            self.empty_tag.setText("所有镜像都没测通，检查网络后点「重新测速」")
            self.mirror_count.setText("可用 0 / %d" % self._total_mirrors)
            self._set_status("没有可用镜像", bad=True)
            self._apply_state()
            return

        self.empty_tag.setVisible(False)
        for item in results:
            row = MirrorRow(item)
            row.clicked.connect(self._select_mirror)
            self.row_layout.insertWidget(self.row_layout.count() - 1, row)
            self._rows.append(row)

        self.mirror_count.setText("可用 %d / %d" % (len(results), self._total_mirrors))
        self._select_mirror(results[0]["name"])
        best = results[0]
        self._set_status("推荐 %s：%d ms，%s" % (best["name"], int(best["latency"]), human_speed(best["speed"])))
        if not self.path_edit.text().strip():
            self.path_edit.setText(os.path.join(default_download_dir(), self._suggest_name))
        self._set_step(1)
        self._apply_state()

    def _select_mirror(self, name):
        pick = None
        base = ""
        for item in self._results:
            if item["name"] == name:
                pick = item
                break
        if not pick:
            return
        for mirror in all_mirrors():
            if mirror["name"] == name:
                base = mirror["base"]
                break
        self._selected = {"name": pick["name"], "kind": pick["kind"], "base": base}
        for row in self._rows:
            row.select(row.data["name"] == name)
        self._apply_state()

    def _clear_rows(self):
        for row in self._rows:
            row.setParent(None)
            row.deleteLater()
        self._rows = []

    def _open_pool(self):
        """用独立进程拉起记事本，绝不在 GUI 线程里等 DDE 或 ShellExecute。"""
        try:
            path = pool_file()
        except OSError as exc:
            self._set_status("镜像池文件创建失败：%s" % exc, bad=True)
            return

        count = len(all_mirrors())
        self._set_status("已打开镜像池（%d 条）：%s ，改完点「重新测速」" % (count, path))

        try:
            if os.name == "nt":
                subprocess.Popen(
                    ["notepad.exe", path],
                    close_fds=True,
                    creationflags=0x00000008 | 0x00000200,  # DETACHED_PROCESS | NEW_PROCESS_GROUP
                )
            else:
                subprocess.Popen(["xdg-open", path], close_fds=True)
        except Exception:  # noqa: BLE001
            try:
                if os.name == "nt":
                    os.startfile(path)  # noqa: S606
                else:
                    QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            except Exception as exc:  # noqa: BLE001
                self._set_status("打不开镜像池文件，手动打开这个路径：%s（%s）" % (path, exc), bad=True)

    def _add_mirror(self):
        text, ok = QInputDialog.getText(
            self,
            "添加镜像",
            "粘贴镜像前缀地址（会被拼成 前缀 + 原始链接）：\n例如 https://ghproxy.net/",
        )
        if not ok or not text.strip():
            return
        try:
            record = append_to_pool(text.strip())
        except ValueError as exc:
            self._set_status(str(exc), bad=True)
            return
        self._set_status("已写入镜像池：%s，正在重新测速" % record["name"])
        if self._target:
            self.start_convert()

    # ----------------------------------------------------- 下载

    def _browse(self):
        start_dir = self.path_edit.text().strip() or os.path.join(
            default_download_dir(), self._suggest_name or "download"
        )
        path, _ = QFileDialog.getSaveFileName(self, "选择保存位置", start_dir, "所有文件 (*.*)")
        if path:
            self.path_edit.setText(path)

    def start_download(self):
        if not self._selected or not self._target:
            self._set_status("先选一个镜像", bad=True)
            return
        target_path = self.path_edit.text().strip()
        if not target_path:
            self._set_status("先选保存位置", bad=True)
            return

        folder = os.path.dirname(target_path) or default_download_dir()
        file_name = os.path.basename(target_path)
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as exc:
            self._set_status("目录不可写：%s" % exc, bad=True)
            return

        try:
            url = apply_mirror(self._selected, self._target)
        except LinkError as exc:
            self._set_status(str(exc), bad=True)
            return

        if self._worker is not None and self._worker.isRunning():
            return

        self.bar.set_value(0.0)
        self.bar.set_indeterminate(True)
        self.metric.setText("准备中…")
        self.stage.setText("连接 %s…" % self._selected["name"])
        self.open_btn.setVisible(False)

        worker = DownloadWorker(url, folder, file_name, parent=self)
        worker.progress.connect(self._on_progress)
        worker.stage.connect(self.stage.setText)
        worker.finished_ok.connect(self._on_done)
        worker.finished_error.connect(self._on_error)
        worker.canceled.connect(self._on_canceled)
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        self._set_step(2)
        self._apply_state()
        worker.start()

    def _on_progress(self, done, total, speed):
        if total > 0:
            self.bar.set_indeterminate(False)
            self.bar.set_value(done / float(total))
            text = "%d%% · %s / %s · %s" % (
                int(done * 100.0 / total), _size(done), _size(total), human_speed(speed)
            )
            if speed > 0:
                text += " · 剩余 %s" % _eta(max(total - done, 0) / speed)
        else:
            self.bar.set_indeterminate(True)
            text = "%s · %s" % (_size(done), human_speed(speed))
        self.metric.setText(text)

    def _on_done(self, path):
        self._last_path = path
        self.bar.set_indeterminate(False)
        self.bar.set_value(1.0)
        size = os.path.getsize(path) if os.path.exists(path) else 0
        self.metric.setText("完成 · %s" % _size(size))
        self.stage.setText("已保存到 %s" % path)
        self.open_btn.setVisible(True)

    def _on_error(self, message):
        self.bar.set_indeterminate(False)
        self.bar.set_value(0.0)
        self.metric.setText("失败")
        self.stage.setText(message)

    def _on_canceled(self):
        self.bar.set_indeterminate(False)
        self.bar.set_value(0.0)
        self.metric.setText("已取消")

    def _on_worker_finished(self):
        self._worker = None
        self._apply_state()

    def _cancel_download(self):
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self.stage.setText("正在取消…")

    def _open_folder(self):
        if self._last_path and os.path.exists(self._last_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(self._last_path)))

    def closeEvent(self, event):
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(3000)
        self._gen += 1
        self._pool.clear()
        self._pool.waitForDone(2000)
        super().closeEvent(event)


def _size(value):
    value = float(value or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return ("%d %s" % (int(value), unit)) if unit == "B" else ("%.1f %s" % (value, unit))
        value /= 1024.0
    return "0 B"


def _eta(seconds):
    seconds = int(max(seconds, 0))
    if seconds >= 60:
        return "%d 分 %02d 秒" % (seconds // 60, seconds % 60)
    return "%d 秒" % seconds
