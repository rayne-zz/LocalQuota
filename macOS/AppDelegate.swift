import AppKit
import Combine
import SwiftUI

final class WidgetWindow: NSWindow {
  override var canBecomeKey: Bool { true }
}

final class WidgetHost: NSHostingView<Widget> {
  override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
}

final class Delegate: NSObject, NSApplicationDelegate {
  let model = Model()
  var win: NSWindow!
  var host: NSHostingView<Widget>!
  var monitor: Any?
  private var settingsWindow: NSWindow?

  var statusItems: [String: NSStatusItem] = [:]
  #if DEBUG
    var snapshots = 0
  #endif
  func applicationDidFinishLaunching(_ note: Notification) {
    host = WidgetHost(rootView: Widget(model: model, onSettings: { [weak self] in
      self?.showSettings()
    }))
    host.sizingOptions = []
    let size = model.widgetSize
    host.frame = NSRect(origin: .zero, size: size)
    win = WidgetWindow(
      contentRect: host.frame, styleMask: .borderless, backing: .buffered, defer: false)
    win.contentView = host
    win.isMovableByWindowBackground = true
    win.isOpaque = false
    win.backgroundColor = .clear
    win.hasShadow = true
    win.level = .normal
    // Move with the owning desktop during Spaces transitions, like a normal window.
    win.collectionBehavior = [.managed, .ignoresCycle, .fullScreenNone]
    if !win.setFrameUsingName("LocalQuotaCompact", force: false)
      || !NSScreen.screens.contains(where: { $0.visibleFrame.contains(win.frame) })
    {
      place()
    }
    win.setFrameAutosaveName("LocalQuotaCompact")
    if !UserDefaults.standard.bool(forKey: "CornerMigration160") {
      if let area = win.screen?.visibleFrame, area.maxX - win.frame.maxX == 24,
         area.maxY - win.frame.maxY == 66 { place() }
      UserDefaults.standard.set(true, forKey: "CornerMigration160")
    }
    screen()
    win.orderFrontRegardless()
    monitor = NSEvent.addLocalMonitorForEvents(matching: [.leftMouseDown, .rightMouseDown]) {
      [weak self] event in
      guard let self, event.window === self.win else { return event }
      if event.type == .leftMouseDown && !event.modifierFlags.contains(.control) {
        self.bringForward()
        return event
      }
      DispatchQueue.main.async { [weak self] in self?.showSettings() }
      return nil
    }
    NSWorkspace.shared.notificationCenter.addObserver(
      self, selector: #selector(refresh), name: NSWorkspace.didWakeNotification, object: nil)
    NotificationCenter.default.addObserver(
      self, selector: #selector(screen), name: NSApplication.didChangeScreenParametersNotification,
      object: nil)
    updateStatus()
    model.updated = { [weak self] in
      self?.resize()
      self?.updateStatus()
      #if DEBUG
        self?.verify()
      #endif
    }
    model.start()
  }
  func resize() {
    guard let area = (win.screen ?? NSScreen.main)?.visibleFrame else { return }
    let available = max(1, area.width - 16)
    if model.availableWidth != available { model.availableWidth = available }
    let size = model.widgetSize
    let old = win.frame
    guard old.size != size else { return }
    let x = max(area.minX, min(old.maxX, area.maxX) - size.width)
    let y = max(area.minY, min(old.maxY, area.maxY) - size.height)
    win.setFrame(NSRect(origin: NSPoint(x: x, y: y), size: size), display: true)
  }
  @objc func screen() {
    resize()
    if !NSScreen.screens.contains(where: { $0.visibleFrame.contains(win.frame) }) { place() }
  }
  @objc func place() {
    guard let area = (win.screen ?? NSScreen.main)?.visibleFrame else { return }
    let available = max(1, area.width - 16)
    if model.availableWidth != available { model.availableWidth = available }
    let size = model.widgetSize
    let point = NSPoint(x: area.maxX - size.width - 8, y: area.maxY - size.height - 8)
    win.setFrame(NSRect(origin: point, size: size), display: true)
    win.saveFrame(usingName: "LocalQuotaCompact")
  }
  // A standalone window avoids menus clipped to a 174 × 146 borderless widget.
  @objc func showSettings() {
    NSApp.activate(ignoringOtherApps: true)
    if let window = settingsWindow, window.isVisible {
      window.makeKeyAndOrderFront(nil)
      return
    }
    let screen = win.screen ?? NSScreen.main
    let area = screen?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1024, height: 768)
    let window = NSWindow(
      contentRect: NSRect(x: 0, y: 0, width: 566, height: min(556, area.height - 48)),
      styleMask: [.titled, .closable, .resizable], backing: .buffered, defer: false)
    window.title = "LocalQuota 设置"
    window.isReleasedWhenClosed = false
    window.contentMinSize = NSSize(width: 512, height: 452)
    window.level = model.top ? .floating : .normal
    window.collectionBehavior = [.moveToActiveSpace, .fullScreenAuxiliary]
    let content = NSHostingView(rootView: SettingsView(model: model, delegate: self))
    content.sizingOptions = []
    window.contentView = content
    let point = Self.settingsOrigin(widget: win.frame, size: window.frame.size, in: area)
    window.setFrameOrigin(point)
    settingsWindow = window
    window.makeKeyAndOrderFront(nil)
    window.orderFrontRegardless()
  }

  static func settingsOrigin(widget: NSRect, size: NSSize, in area: NSRect) -> NSPoint {
    let margin: CGFloat = 16
    // Leave space for four cards when expanding a single card at the right edge.
    let left = widget.maxX - max(widget.width, 675) - size.width - margin
    let right = widget.maxX + margin
    var x = area.midX - size.width / 2
    var y = widget.maxY - size.height
    if left >= area.minX + margin {
      x = left
    } else if widget.minY - size.height - margin >= area.minY {
      y = widget.minY - size.height - margin
    } else if right + size.width <= area.maxX - margin {
      x = right
    } else if widget.maxY + size.height + margin <= area.maxY {
      y = widget.maxY + margin
    }
    return NSPoint(x: max(area.minX, min(x, area.maxX - size.width)),
                   y: max(area.minY, min(y, area.maxY - size.height)))
  }

  func closeSettings() { settingsWindow?.performClose(nil) }

  var intervalFile: URL {
    GeminiPanel.file.deletingLastPathComponent().appendingPathComponent("interval")
  }
  func setInterval(_ minutes: Int) {
    do {
      try FileManager.default.createDirectory(
        at: intervalFile.deletingLastPathComponent(), withIntermediateDirectories: true,
        attributes: [.posixPermissions: 0o700])
      try String(minutes).write(to: intervalFile, atomically: true, encoding: .utf8)
      model.interval = minutes
    } catch { showError("暂时无法保存同步频率") }
  }
  func showError(_ title: String) {
    let a = NSAlert()
    a.messageText = title
    NSApp.activate(ignoringOtherApps: true)
    a.runModal()
  }
  var loginEnabled: Bool {
    FileManager.default.fileExists(
      atPath: NSString(string: "~/Library/LaunchAgents/local.mac.LocalQuota.plist")
        .expandingTildeInPath)
  }
  func setLogin(_ enable: Bool, completion: @escaping (Bool) -> Void) {
    guard let url = Bundle.main.url(forResource: "login", withExtension: "sh") else { completion(loginEnabled); return }
    let task = Process()
    task.executableURL = URL(fileURLWithPath: "/bin/bash")
    task.arguments = [url.path, enable ? "enable" : "disable"]
    task.terminationHandler = { [weak self] p in
      DispatchQueue.main.async {
        completion(self?.loginEnabled ?? false)
        if p.terminationStatus != 0 { self?.showError("无法修改登录启动，请检查应用安装位置。") }
      }
    }
    do { try task.run() } catch {
      completion(loginEnabled)
      showError("无法启动登录项设置脚本")
    }
  }

  @objc private func openFromStatus(_ sender: NSStatusBarButton) {
    sender.highlight(false)
    showSettings()
    // AppKit finishes tracking the menu bar click after the action returns.
    DispatchQueue.main.async { [weak sender] in
      sender?.highlight(false)
      sender?.needsDisplay = true
    }
  }

  func updateStatus() {
    let selected = model.cards.filter { model.menuIDs.contains($0.id) }
    for id in Set(statusItems.keys).subtracting(selected.map(\.id)) {
      if let item = statusItems.removeValue(forKey: id) { NSStatusBar.system.removeStatusItem(item) }
    }
    for card in selected {
      if statusItems[card.id] == nil {
        let item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        statusItems[card.id] = item
        item.button?.image = card.image(size: 18)
        item.button?.imagePosition = .imageLeading
        item.button?.target = self
        item.button?.action = #selector(openFromStatus(_:))
      }
      guard let button = statusItems[card.id]?.button else { continue }
      let pair = card.reading(in: model)
      let short = pair?.short?.summary(model.now) ?? "—"
      let week = pair?.week?.summary(model.now) ?? "—"
      var tip = "\(card.title) · \(card.shortTitle)剩余 \(short) · 每周剩余 \(week)"
      var warning: String?
      switch card {
      case .web(let row):
        if let issue = model.webIssue(row) { warning = issue }
        else if pair?.delayed(at: model.now, interval: model.interval) == true { warning = "同步延迟" }
        else if let pair, pair.source != "web" { warning = "快照" }
      case .gemini where pair != nil: warning = "快照"
      case .antigravity where !model.online: warning = "离线"
      case .claude where pair == nil: tip += " · 等待 Claude Code 额度"
      default: break
      }
      let title = " " + model.menuPeriod.text(pair, now: model.now) + (warning == nil ? "" : " ⚠︎")
      if button.title != title {
        // Clear the pressed background at its old width before AppKit resizes the item.
        button.highlight(false)
        button.displayIfNeeded()
        NSAnimationContext.runAnimationGroup { context in
          context.duration = 0
          context.allowsImplicitAnimation = false
          button.title = title
          button.invalidateIntrinsicContentSize()
          button.window?.contentView?.layoutSubtreeIfNeeded()
        }
        DispatchQueue.main.async { [weak button] in
          guard let button, button.title == title else { return }
          button.highlight(false)
          button.needsDisplay = true
          button.window?.displayIfNeeded()
        }
      }
      if let warning { tip += " · " + warning }
      if let pair {
        let recorded = Date(timeIntervalSince1970: pair.at)
        tip += " · " + recorded.formatted(date: .abbreviated, time: .shortened)
      }
      button.toolTip = tip
      button.setAccessibilityLabel(tip)
    }
  }

  @objc func refresh() { model.refresh() }
  private func bringForward() {
    NSApp.activate()
    win.makeKeyAndOrderFront(nil)
    win.orderFrontRegardless()
  }
  @objc func pin() {
    model.top.toggle()
    win.level = model.top ? .floating : .normal
    settingsWindow?.level = win.level
    settingsWindow?.orderFront(nil)
  }
  func launch(_ id: String, fallback: String? = nil) {
    if let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: id) {
      NSWorkspace.shared.open(url)
      return
    }
    if let fallback, Bundle(path: fallback)?.bundleIdentifier == id {
      NSWorkspace.shared.open(URL(fileURLWithPath: fallback))
      return
    }
    showError("未找到该应用，请确认已经安装")
  }
  @objc func openAG() {
    launch("com.google.antigravity", fallback: "/Applications/Antigravity.app")
  }
  @objc func openGemini() {
    let slot = model.active.first?.slot ?? 0
    NSWorkspace.shared.open(
      URL(string: "https://gemini.google.com/usage?authuser=" + String(slot))!)
  }
  @objc func openNative() {
    launch("com.google.GeminiMacOS", fallback: "/Applications/Gemini.app")
  }
  @objc func diagnose() {
    let a = NSAlert()
    let name = GeminiPanel.bindings?.browser ?? "Chrome"
    let rows = GeminiPanel.accounts().filter { $0.enabled }
    a.messageText = rows.isEmpty ? "未启用网页同步" : name + (GeminiPanel.connected ? " 扩展已连接" : " 扩展未连接")
    var lines = rows.map { row in
      row.label + " (u/" + String(row.slot) + ") · "
        + (row.issue ?? (row.pair?.source == "web" ? "已收到网页数据" : "等待同步"))
    }
    lines.append("在同一浏览器用户配置中登录所选账号，至少保留一个普通窗口。若登录顺序改变，请核对用量页的账号序号。")
    lines.append("首次连接请进入扩展管理页，开启开发者模式，加载下方文件夹。升级后请重新加载扩展，点击扩展图标同步。")
    if let path = Bundle.main.resourceURL?.appendingPathComponent("extension").path {
      lines.append((path as NSString).abbreviatingWithTildeInPath)
    }
    a.informativeText = lines.joined(separator: "\n")
    a.addButton(withTitle: "关闭")
    a.addButton(withTitle: "显示扩展文件夹")
    NSApp.activate(ignoringOtherApps: true)
    if a.runModal() == .alertSecondButtonReturn { showExtension() }
  }
  @objc func showExtension() {
    if let url = Bundle.main.resourceURL?.appendingPathComponent("extension") {
      NSWorkspace.shared.activateFileViewerSelecting([url])
    }
  }
  var bridgeError = ""
  func bridge(_ arg: String, _ data: Data = Data()) -> Bool {
    guard let url = Bundle.main.url(forResource: "native-host", withExtension: nil) else {
      return false
    }
    let proc = Process()
    let input = Pipe()
    proc.executableURL = url
    proc.arguments = [arg]
    proc.standardInput = input
    let errors = Pipe()
    bridgeError = "请检查应用安装位置和写入权限"
    proc.standardError = errors
    do {
      try proc.run()
      input.fileHandleForWriting.write(data)
      input.fileHandleForWriting.closeFile()
      let errorText = String(
        decoding: errors.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self
      ).trimmingCharacters(in: .whitespacesAndNewlines)
      proc.waitUntilExit()
      if !errorText.isEmpty && errorText.count < 80 { bridgeError = errorText }
      return proc.terminationStatus == 0
    } catch { return false }
  }
  func reloadAccounts() {
    model.reloadWeb()
    model.refresh()
  }
  func toggleAccount(_ row: WebAccount) {
    changeAccount(row, "--toggle")
  }
  func removeAccount(_ row: WebAccount) {
    let alert = NSAlert()
    alert.messageText = "移除 Gemini 账号 “\(row.label)”？"
    alert.informativeText = "这会删除该账号的本机绑定和额度记录，浏览器中的 Google 登录不受影响。"
    alert.addButton(withTitle: "取消")
    alert.addButton(withTitle: "移除")
    if alert.runModal() == .alertSecondButtonReturn { changeAccount(row, "--remove") }
  }
  private func changeAccount(_ row: WebAccount, _ action: String) {
    guard let data = try? JSONSerialization.data(withJSONObject: ["account": row.account])
    else { return }
    if bridge(action, data) { reloadAccounts() } else { showError(bridgeError) }
  }
  @objc func disconnect() {
    let alert = NSAlert()
    alert.messageText = "移除所有 Gemini 账号及本机额度缓存？"
    alert.addButton(withTitle: "取消")
    alert.addButton(withTitle: "移除全部")
    NSApp.activate(ignoringOtherApps: true)
    guard alert.runModal() == .alertSecondButtonReturn else { return }
    if bridge("--disconnect") {
      model.standalone = nil
      reloadAccounts()
    }
  }
  @objc func bindWeb() {
    let a = NSAlert()
    a.messageText = "添加或更新 Gemini 账号"
    a.informativeText =
      "请输入 Google 邮箱和浏览器账号序号。默认账号填 0，网址含 /u/1/ 时填 1。同一邮箱再次添加会更新设置。本机保存昵称、邮箱摘要和序号。所选浏览器用于全部账号，需加载一次扩展，按设定频率短暂打开后台用量页。"
    let label = NSTextField(frame: NSRect(x: 0, y: 68, width: 310, height: 24))
    label.placeholderString = "显示昵称（最多 16 个字符）"
    let email = NSTextField(frame: NSRect(x: 0, y: 34, width: 310, height: 24))
    email.placeholderString = "Google 账号邮箱"
    let slot = NSTextField(frame: NSRect(x: 0, y: 0, width: 310, height: 24))
    slot.placeholderString = "浏览器账号序号（0–99）"
    let browser = NSPopUpButton(frame: NSRect(x: 0, y: 102, width: 310, height: 26))
    browser.addItems(withTitles: [
      "Chrome", "Edge", "Brave", "Arc", "Chromium", "Chrome Beta", "Chrome Canary",
    ])
    browser.selectItem(withTitle: GeminiPanel.bindings?.browser ?? "Chrome")
    let view = NSView(frame: NSRect(x: 0, y: 0, width: 310, height: 132))
    view.addSubview(browser)
    view.addSubview(label)
    view.addSubview(email)
    view.addSubview(slot)
    label.nextKeyView = email
    email.nextKeyView = slot
    a.accessoryView = view
    a.window.initialFirstResponder = label
    a.addButton(withTitle: "绑定并显示扩展")
    a.addButton(withTitle: "取消")
    NSApp.activate(ignoringOtherApps: true)
    while a.runModal() == .alertFirstButtonReturn {
      guard let n = Int(slot.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)),
        (0...99).contains(n)
      else {
        a.messageText = "账号序号应为 0 到 99"
        continue
      }
      if let d = try? JSONSerialization.data(withJSONObject: [
        "email": email.stringValue, "slot": n, "label": label.stringValue,
        "browser": browser.titleOfSelectedItem ?? "Chrome",
      ]),
        bridge("--bind", d)
      {
        try? FileManager.default.removeItem(at: GeminiPanel.file)
        model.standalone = nil
        reloadAccounts()
        showExtension()
        return
      }
      a.messageText = bridgeError
    }
  }
  @objc func claudeSetup() {
    let alert = NSAlert()
    alert.messageText = "接入 Claude Code 额度"
    alert.informativeText = "接入会在 Claude Code 的 settings.json 中添加 statusLine，不覆盖已有的自定义状态栏。收到回复且账号提供额度后，仅在本机保存剩余额度、重置时间和记录时间。断开会移除此设置并清除 Claude 缓存。"
    alert.addButton(withTitle: "接入")
    alert.addButton(withTitle: "取消")
    alert.addButton(withTitle: "断开接入")
    NSApp.activate()
    let response = alert.runModal()
    guard response == .alertFirstButtonReturn || response == .alertThirdButtonReturn,
      let script = Bundle.main.url(forResource: "claude_status", withExtension: "py") else { return }
    let task = Process()
    let output = Pipe()
    task.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    task.arguments = ["-I", "-B", script.path, response == .alertFirstButtonReturn ? "--enable" : "--disable"]
    task.standardOutput = output
    task.standardError = FileHandle.nullDevice
    do {
      try task.run()
      let result = String(decoding: output.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
      task.waitUntilExit()
      if task.terminationStatus == 0 && response == .alertFirstButtonReturn {
        model.showCards(Set(model.visibleCards.map(\.id)).union(["claude"]))
      }
      model.reloadWeb()
      showError(result.isEmpty ? "未能更新 Claude Code 设置" : result.trimmingCharacters(in: .newlines))
    } catch { showError("无法启动 Claude Code 设置脚本") }
  }

  @objc func panelAccess() {
    let a = NSAlert()
    a.messageText = AXIsProcessTrusted() ? "辅助功能已授权" : "允许读取 Gemini 用量面板？"
    a.informativeText =
      "可选。macOS 的辅助功能权限允许访问其他应用的界面。此版本仅读取 Gemini 中已打开、刚更新的中文「用量限额」窗口。打开该面板后点小组件右上角的刷新按钮即可。也可以不授权，改用手动导入。"
    a.addButton(withTitle: AXIsProcessTrusted() ? "立即刷新" : "打开系统设置")
    a.addButton(withTitle: "取消")
    NSApp.activate(ignoringOtherApps: true)
    if a.runModal() == .alertFirstButtonReturn {
      if AXIsProcessTrusted() {
        refresh()
      } else {
        NSWorkspace.shared.open(
          URL(
            string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!
        )
      }
    }
  }
  @objc func clearPanel() {
    try? FileManager.default.removeItem(at: GeminiPanel.file)
    model.standalone = nil
  }
  @objc func importPanel() {
    let a = NSAlert()
    a.messageText = "导入独立 Gemini 用量"
    a.informativeText = "请先核对账号。粘贴中文用量页的两个周期，或按示例修改已用百分比和重置时间。"
    let field = NSTextField(wrappingLabelWithString: "")
    field.isEditable = true
    field.isSelectable = true
    field.isBordered = true
    field.drawsBackground = true
    field.backgroundColor = .textBackgroundColor
    field.frame = NSRect(x: 0, y: 0, width: 340, height: 86)
    field.stringValue = "当前用量 已使用 __% 重置时间：__:__\n每周限额 已使用 __% 重置时间：__月__日__:__"
    a.accessoryView = field
    a.window.initialFirstResponder = field
    a.addButton(withTitle: "保存快照")
    a.addButton(withTitle: "取消")
    NSApp.activate(ignoringOtherApps: true)
    while a.runModal() == .alertFirstButtonReturn {
      if let p = GeminiPanel.parse(field.stringValue), (try? GeminiPanel.save(p)) != nil {
        model.standalone = p
        model.now = Date().timeIntervalSince1970
        return
      }
      a.messageText = "未保存，请检查已用百分比和重置时间"
    }
  }
  @objc func stop() { NSApp.terminate(nil) }
  func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool
  {
    bringForward()
    refresh()
    return true
  }
  #if DEBUG
    func verify() {
      guard CommandLine.arguments.count == 3, CommandLine.arguments[1] == "--verify", snapshots < 2
      else { return }
      let dir = URL(fileURLWithPath: CommandLine.arguments[2], isDirectory: true)
      guard dir.path.hasPrefix("/private/tmp/LocalQuota.") else { return }
      snapshots += 1
      let index = snapshots
      DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
        let v = self.host!
        guard self.win.isVisible, self.win.isOnActiveSpace,
          let rep = v.bitmapImageRepForCachingDisplay(in: v.bounds)
        else { return }
        v.cacheDisplay(in: v.bounds, to: rep)
        try? rep.representation(using: .png, properties: [:])?.write(
          to: dir.appendingPathComponent("live\(index).png"), options: .withoutOverwriting)
      }
    }
  #endif
}
