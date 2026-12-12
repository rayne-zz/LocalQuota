"""Desktop and tray preferences for the Windows widget."""
from functools import partial

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTabWidget, QVBoxLayout, QWidget,
)

from localquota import __version__, startup_win
from localquota.dialogs import DARK_DIALOG_STYLE
from localquota.models import card_titles, visible_cards


def button(title, action):
    control = QPushButton(title)
    control.setAutoDefault(False)
    control.clicked.connect(lambda: action())
    return control


def line(layout, *controls):
    row = QHBoxLayout()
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
    view.verticalHeader().setDefaultSectionSize(55)
    view.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    for i in range(1, len(headers)):
        view.setColumnWidth(i, 86)
    view.setShowGrid(False)
    view.setSelectionMode(QTableWidget.NoSelection)
    view.setAlternatingRowColors(True)
    return view


def cell(view, row, col, control):
    previous = view.cellWidget(row, col)
    if previous is not None:
        previous.hide()
    box = QWidget()
    layout = QHBoxLayout(box)
    layout.setContentsMargins(7, 4, 7, 4)
    layout.addWidget(control, 0, Qt.AlignLeft if not col else Qt.AlignCenter)
    view.setCellWidget(row, col, box)


def check(title, checked, action):
    control = QCheckBox()
    control.setAccessibleName(title)
    control.setChecked(checked)
    control.clicked.connect(lambda: action())
    return control


class SettingsWindow(QDialog):
    def __init__(self, controller, periods):
        super().__init__(controller.win, Qt.Window | Qt.WindowCloseButtonHint)
        self.c = c = controller
        self.setWindowTitle("LocalQuota 设置")
        self.resize(630, 490)
        self.setMinimumSize(575, 430)
        self.setStyleSheet(DARK_DIALOG_STYLE + """
            QWidget { font-family: "Microsoft YaHei UI"; font-size: 13px; }
            QTabWidget::pane { border: 1px solid #343e4b; }
            QTabBar::tab, QHeaderView::section { background:#202a36; color:#c4cfdb; padding:9px 16px; border:0; }
            QTabBar::tab:selected { background:#294453; color:#8df1da; }
            QTableWidget { background:#161b22; alternate-background-color:#1c242e; border:0; }
            QCheckBox { color:#e6edf3; spacing:6px; }
            QCheckBox::indicator { width:16px; height:16px; }
            QPushButton#done { color:#092620; background:#70dfc7; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(13)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)
        display, accounts, general = [self.page(t) for t in ("显示内容", "Gemini 账号", "通用与接入")]
        self.cards = table(["来源和剩余额度", "桌面", "托盘", "单列"])
        display.addWidget(self.cards)
        line(display, button("显示全部", lambda: c._set_cards(set(card_titles(c.accounts)))),
             button("恢复默认", lambda: c._set_cards(set(card_titles(c.accounts)) - {"claude"})),
             None, button("隐藏全部托盘图标", lambda: c._set_tray(set())))
        self.period = QComboBox()
        for key, title in periods.items():
            self.period.addItem(title, key)
        self.period.activated.connect(lambda: c._set_tray(set(c._settings["tray_cards"]), self.period.currentData()))
        line(display, QLabel("托盘周期"), self.period, None, QLabel("隐藏卡片后仍会同步"))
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
        self.login = QCheckBox("登录 Windows 时启动")
        self.login.clicked.connect(self.toggle_login)
        general.addWidget(self.login)
        general.addWidget(QLabel("Claude Code"))
        general.addWidget(QLabel("确认接入后才会写入状态栏设置。收到回复后可查看订阅额度。"))
        line(general, button("设置 Claude Code…", c._claude_setup), button("打开 Antigravity", c._open_antigravity), None)
        general.addStretch()
        line(general, QLabel("LocalQuota " + __version__), None, button("退出小组件", c._quit))
        self.pin = QCheckBox("窗口置顶")
        self.pin.clicked.connect(c._toggle_pin)
        done = button("完成", self.close)
        done.setObjectName("done")
        line(root, button("立即刷新", c.manual_refresh), self.pin, button("移到右上角", c.place_top_right), None, done)
        self.update_timer = QTimer(self)
        self.update_timer.setSingleShot(True)
        self.update_timer.timeout.connect(self.sync)

    def page(self, title):
        page = QWidget()
        self.tabs.addTab(page, title)
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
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
            detail = "暂无数据"
            if pair:
                short = pair.short.summary(c.now) if pair.short else "—"
                week = pair.week.summary(c.now) if pair.week else "—"
                detail = f"当前 {short}     每周 {week}"
            label = QLabel(name + "\n" + detail)
            label.setTextFormat(Qt.PlainText)
            cell(self.cards, i, 0, label)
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
