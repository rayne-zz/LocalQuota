"""Desktop and tray preferences for the Windows widget."""
from functools import partial

from PyQt5.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt5.QtGui import QColor, QPainter, QLinearGradient, QPen, QPainterPath
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTabWidget, QVBoxLayout, QWidget,
)

from localquota import __version__, startup_win
from localquota.widget_view import GroupIconWidget
from localquota.models import card_titles, visible_cards


class Switch(QCheckBox):
    def __init__(self, text=""):
        super().__init__(text)
        self.setFixedSize(38 + (max(self.fontMetrics().horizontalAdvance(text), len(text) * 14) + 12 if text else 0), 26)
        self.setCursor(Qt.PointingHandCursor)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(QColor("#87caff" if self.hasFocus() else "#488ae9" if on else "#626c7a")))
        p.setBrush(QColor("#458ef6" if on else "#28303a"))
        p.drawRoundedRect(QRectF(1, 3, 36, 20), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("white" if on else "#96a1ae"))
        p.drawEllipse(QRectF(19 if on else 3, 5, 16, 16))
        p.setPen(QColor("#f0f3f8"))
        p.drawText(self.rect().adjusted(46, 0, 0, 0), Qt.AlignVCenter, self.text())


class SourceIcon(QWidget):
    def __init__(self, kind):
        super().__init__()
        self.kind = kind
        self.setFixedSize(32, 32)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#46505c"))
        p.setBrush(QColor("#111624"))
        p.drawRoundedRect(QRectF(.5, .5, 31, 31), 7, 7)
        p.translate(2, 2)
        p.scale(28 / 18, 28 / 18)
        if self.kind == "codex":
            blue = QLinearGradient(2, 1, 16, 17)
            blue.setColorAt(0, QColor("#638afa"))
            blue.setColorAt(1, QColor("#2048e4"))
            p.setPen(Qt.NoPen)
            p.setBrush(blue)
            p.drawRoundedRect(QRectF(1, 1, 16, 16), 5, 5)
            p.setPen(QPen(Qt.white, 1.4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(5, 6), QPointF(8, 9))
            p.drawLine(QPointF(8, 9), QPointF(5, 12))
            p.drawLine(QPointF(9, 12), QPointF(13, 12))
        elif self.kind == "gemini":
            star = QPainterPath(QPointF(9, 0))
            for x, y in ((17, 9), (9, 18), (1, 9), (9, 0)):
                star.quadTo(9, 9, x, y)
            p.fillPath(star, QColor("#7887fc"))
        else:
            GroupIconWidget.draw_icon(p, self.kind)


def source_info(key, name, pair, now):
    kind = "gemini" if key.startswith("web:") else key
    info = QWidget()
    row = QHBoxLayout(info)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(11)
    row.addWidget(SourceIcon(kind))
    stack = QVBoxLayout()
    stack.setSpacing(1)
    stack.setAlignment(Qt.AlignVCenter)
    row.addLayout(stack)
    title = QLabel()
    title.setTextFormat(Qt.PlainText)
    title.setStyleSheet("font-weight:600; font-size:15px")
    title.setText(title.fontMetrics().elidedText(name, Qt.ElideRight, 285))
    title.setToolTip(name)
    title.setFixedHeight(21)
    stack.addWidget(title)
    badges = QHBoxLayout()
    badges.setSpacing(6)
    stack.addLayout(badges)
    if pair:
        for caption, limit in (("当前", pair.short), ("每周", pair.week)):
            value = limit.summary(now) if limit else "—"
            badge = QLabel(caption + " " + value)
            badge.setFixedHeight(20)
            badge.setTextFormat(Qt.PlainText)
            fg, bg = ("#c7c4fd", "#41405c") if kind == "gemini" else ("#a9d5ff", "#31465e")
            if limit and limit.valid(now) and limit.pct <= 20:
                fg, bg = "#ffaba4", "#56383e"
            badge.setStyleSheet(f"color:{fg};background:{bg};border-radius:9px;padding:1px 7px;font-size:12px")
            badges.addWidget(badge)
    else:
        badges.addWidget(QLabel("暂无数据", objectName="hint"))
    badges.addStretch()
    return info


def button(title, action):
    control = QPushButton(title)
    control.setCursor(Qt.PointingHandCursor)
    control.setAutoDefault(False)
    control.clicked.connect(lambda: action())
    return control


def line(layout, *controls):
    row = QHBoxLayout()
    row.setSpacing(12)
    for control in controls:
        if control is None:
            row.addStretch()
        else:
            row.addWidget(control)
    layout.addLayout(row)


def table(headers):
    view = QTableWidget(0, len(headers))
    view.setHorizontalHeaderLabels(headers)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(62)
    view.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(headers)):
        view.setColumnWidth(i, 86)
    view.setShowGrid(False)
    view.setSelectionMode(QTableWidget.NoSelection)
    view.horizontalHeader().setFixedHeight(34)
    view.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
    view.horizontalHeaderItem(0).setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    view.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    view.setFocusPolicy(Qt.NoFocus)
    return view


def cell(view, row, col, control):
    previous = view.cellWidget(row, col)
    if previous is not None:
        previous.hide()
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(0, 4, 0, 3)
    strip = QWidget()
    strip.setObjectName("strip")
    edge = "border-left:1px solid #46505c;border-top-left-radius:9px;border-bottom-left-radius:9px;" if col == 0 else ""
    if col == 3:
        edge = "border-right:1px solid #46505c;border-top-right-radius:9px;border-bottom-right-radius:9px;"
    strip.setStyleSheet("QWidget#strip {background:rgba(108,123,144,35);border-top:1px solid #46505c;border-bottom:1px solid #46505c;" + edge + "}")
    layout.addWidget(strip)
    inner = QHBoxLayout(strip)
    inner.setContentsMargins(12 if not col else 2, 1, 2, 1)
    inner.addWidget(control, 0, Qt.AlignLeft if not col else Qt.AlignCenter)
    view.setCellWidget(row, col, box)


def check(title, checked, action):
    control = Switch()
    control.setAccessibleName(title)
    control.setChecked(checked)
    control.clicked.connect(lambda: action())
    return control


class SettingsWindow(QDialog):
    def __init__(self, controller, periods):
        super().__init__(controller.win, Qt.Window | Qt.WindowCloseButtonHint)
        self.c = c = controller
        self.setWindowTitle("LocalQuota 设置")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        area = controller.win.screen().availableGeometry()
        self.setFixedSize(min(698, area.width() - 12), min(536, area.height() - 12))
        self.setStyleSheet("""
            QWidget {font:14px "Microsoft YaHei UI";color:#eef2fa;background:transparent;}
            QLabel#hint {color:#acb5c4;font-size:12px}
            QTabWidget::pane {border:0;margin-top:18px}
            QTabWidget::tab-bar {alignment:center}
            QTabBar {background:#151c27;border:1px solid #394455;border-radius:9px;padding:3px}
            QTabBar::tab {color:#afb8c6;padding:5px 17px;border:1px solid transparent;border-radius:6px}
            QTabBar::tab:selected {background:#334152;color:#cbf3ff;border:1px solid #46566c;border-bottom:2px solid #64afff}
            QTableWidget {background:rgba(10,16,25,65);border:1px solid #424c5a;border-radius:9px}
            QHeaderView::section {background:#303944;color:#c6cfda;font-size:13px;padding:0 12px;border:0;border-bottom:1px solid #46505c}
            QPushButton,QComboBox {border:1px solid #505a68;border-radius:7px;padding:4px 11px;min-height:21px;background:#343d49}
            QPushButton:hover,QComboBox:hover {background:#435065;border-color:#6c819b}
            QPushButton:pressed {background:#243447}
            QPushButton:disabled {color:#9fa9b8;background:#252d36}
            QPushButton#done {background:#4188f8;border-color:#5898ff;color:white;font-weight:600}
            QPushButton#close {background:transparent;border:0;color:#abb6c5;font-size:18px;padding:0}
            QPushButton#close:hover {background:#9f4249;color:white}
            QComboBox,QPushButton#outline {background:#171e28}
            QComboBox QAbstractItemView {background:#212a36;selection-background-color:#3464a1}
            QScrollBar:vertical {width:10px;background:transparent}
            QScrollBar::handle:vertical {background:#545f70;border-radius:4px;min-height:30px}
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(21, 17, 21, 16)
        root.setSpacing(0)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        close = button("×", self.close)
        close.setParent(self)
        close.setAccessibleName("关闭设置")
        close.setObjectName("close")
        close.setGeometry(self.width()-34, 5, 28, 26)
        root.addWidget(self.tabs)
        display, accounts, general = [self.page(t) for t in ("显示内容", "Gemini 账号", "通用与接入")]
        self.cards = table(["来源和剩余额度", "桌面", "托盘", "单列"])
        display.addWidget(self.cards, 1)
        hide = button("隐藏全部托盘图标", lambda: c._set_tray(set()))
        hide.setObjectName("outline")
        line(display, button("显示全部", lambda: c._set_cards(set(card_titles(c.accounts)))),
             button("恢复默认", lambda: c._set_cards(set(card_titles(c.accounts)) - {"claude"})),
             None, hide)
        self.period = QComboBox()
        self.period.setMinimumWidth(193)
        for key, title in periods.items():
            self.period.addItem(title, key)
        self.period.activated.connect(lambda: c._set_tray(set(c._settings["tray_cards"]), self.period.currentData()))
        line(display, QLabel("托盘周期"), self.period, None, QLabel("桌面和托盘都隐藏时暂停刷新", objectName="hint"))
        self.frequency = QComboBox()
        for n in (3, 5, 10, 15, 30, 0):
            self.frequency.addItem(f"每 {n} 分钟" if n else "仅手动", n)
        self.frequency.activated.connect(lambda: c._set_interval(self.frequency.currentData()))
        line(accounts, button("添加或更新账号", c._bind_web_account),
             button("显示扩展文件夹", c._show_extension_folder), button("同步诊断", c._show_diagnose), None)
        line(accounts, QLabel("网页同步频率"), self.frequency, None, button("查看网页用量", c._open_gemini_web))
        self.web = table(["账号和同步状态", "同步", "刷新", "管理"])
        accounts.addWidget(self.web)
        self.empty = QLabel("添加 Gemini 网页账号并加载浏览器扩展后，即可管理同步。")
        accounts.addWidget(self.empty)
        self.remove_all = button("移除全部账号…", c._disconnect_all)
        self.snapshot = button("导入快照…", c._import_snapshot)
        self.clear = button("清除快照", c._clear_snapshot)
        line(accounts, self.snapshot, self.clear, None, self.remove_all)
        self.login = Switch("登录 Windows 时启动")
        self.login.clicked.connect(self.toggle_login)
        general.addWidget(self.login)
        general.addWidget(QLabel("Claude Code"))
        general.addWidget(QLabel("确认接入后才会写入状态栏设置。收到回复后可查看订阅额度。"))
        line(general, button("设置 Claude Code…", c._claude_setup), button("打开 Antigravity", c._open_antigravity), None)
        general.addStretch()
        line(general, QLabel("LocalQuota " + __version__), None, button("退出小组件", c._quit))
        self.pin = Switch("窗口置顶")
        self.pin.clicked.connect(c._toggle_pin)
        done = button("完成", self.close)
        done.setObjectName("done")
        root.addSpacing(32)
        line(root, button("↻  立即刷新", c.manual_refresh), self.pin, button("移到右上角", c.place_top_right), None, done)
        self.update_timer = QTimer(self)
        self.update_timer.setSingleShot(True)
        self.update_timer.timeout.connect(self.sync)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0, QColor(31, 39, 51, 248))
        gradient.setColorAt(.5, QColor(28, 35, 46, 248))
        gradient.setColorAt(1, QColor(20, 25, 35, 249))
        p.setBrush(gradient)
        p.setPen(QPen(QColor("#536072")))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(.5,.5,-.5,-.5), 12, 12)
        p.setPen(QColor("#394352"))
        p.drawLine(0, self.height()-63, self.width(), self.height()-63)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.y() < 70:
            self.windowHandle().startSystemMove()
        else:
            super().mousePressEvent(event)

    def page(self, title):
        page = QWidget()
        self.tabs.addTab(page, title)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 4, 0, 7)
        layout.setSpacing(15)
        return layout

    def toggle_source(self, key, tray):
        c = self.c
        if tray:
            c._set_tray(set(c._settings["tray_cards"]) ^ {key})
        else:
            active = visible_cards(card_titles(c.accounts), c._settings["visible_cards"])
            c._set_cards(active ^ {key})
        self.sync()

    def toggle_login(self):
        self.c._toggle_login()
        self.login.setChecked(startup_win.is_login_enabled())

    def sync(self):
        c = self.c
        self.pin.setChecked(c.top)
        self.login.setChecked(startup_win.is_login_enabled())
        self.period.setCurrentIndex(self.period.findData(c._settings["tray_period"]))
        self.frequency.setCurrentIndex(self.frequency.findData(c.interval))
        titles = card_titles(c.accounts)
        visible = visible_cards(titles, c._settings["visible_cards"])
        tray = set(c._settings["tray_cards"])
        pairs = {"codex": c.cx, "antigravity": c.ag, "claude": c.claude, "gemini": c.standalone}
        pairs.update({"web:" + r.account: r.pair for r in c.accounts})
        self.cards.setRowCount(len(titles))
        for i, (key, name) in enumerate(titles.items()):
            pair = pairs[key]
            cell(self.cards, i, 0, source_info(key, name, pair, c.now))
            desktop = check(name + " 桌面", key in visible, partial(self.toggle_source, key, False))
            desktop.setEnabled(visible != {key})
            cell(self.cards, i, 1, desktop)
            cell(self.cards, i, 2, check(name + " 托盘", key in tray, partial(self.toggle_source, key, True)))
            sole = visible == {key}
            only = button("已选" if sole else "只看", partial(c._set_cards, {key}))
            only.setEnabled(not sole)
            cell(self.cards, i, 3, only)
        self.web.setRowCount(len(c.accounts))
        for i, row in enumerate(c.accounts):
            status = c._account_status(row) or row.issue or ("已同步" if row.pair else "等待同步")
            label = QLabel(f"{row.label}   (u/{row.slot})\n" + (status if row.enabled else "已停用"))
            label.setTextFormat(Qt.PlainText)
            cell(self.web, i, 0, label)
            cell(self.web, i, 1, check(row.label + " 同步", row.enabled, partial(c._toggle_account, row.account)))
            refresh = button("刷新", partial(c.manual_refresh, row.account))
            refresh.setEnabled(row.enabled)
            cell(self.web, i, 2, refresh)
            cell(self.web, i, 3, button("移除…", partial(c._remove_account, row.account)))
        self.empty.setVisible(not c.accounts)
        self.remove_all.setVisible(c.bound)
        self.snapshot.setVisible(not c.bound)
        self.clear.setVisible(not c.bound)
        self.clear.setEnabled(c.standalone is not None)
