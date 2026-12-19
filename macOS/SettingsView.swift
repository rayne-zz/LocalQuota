import AppKit
import SwiftUI

/// This view is hosted by a separate titled window, never inside the widget.
struct SettingsView: View {
  @ObservedObject var model: Model
  unowned let delegate: Delegate
  @State private var page = 0
  @State private var autoStart = false
  @State private var savingAutoStart = false

  var body: some View {
    VStack(spacing: 14) {
      Picker("设置分类", selection: $page) {
        Text("显示内容").tag(0)
        Text("Gemini 账号").tag(1)
        Text("通用与接入").tag(2)
      }
      .labelsHidden().pickerStyle(.segmented).controlSize(.large)
      Group {
        switch page {
        case 1: accounts
        case 2: general
        default: display
        }
      }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
      Divider()
      HStack(spacing: 12) {
        Button { model.manualRefresh() } label: {
          Label("立即刷新", systemImage: "arrow.clockwise")
        }
        Toggle("窗口置顶", isOn: Binding(get: { model.top }, set: { value in
          if value != model.top { delegate.pin() }
        })).toggleStyle(.checkbox)
        Button("移到右上角") { delegate.place() }.buttonStyle(.link)
        Spacer()
        Button("完成") { delegate.closeSettings() }
          .keyboardShortcut(.defaultAction)
      }
    }
    .padding(20)
    .frame(maxWidth: .infinity, maxHeight: .infinity)
    .onAppear { autoStart = delegate.loginEnabled }
    .onExitCommand { delegate.closeSettings() }
  }

  private var display: some View {
    VStack(alignment: .leading, spacing: 10) {
      HStack(spacing: 8) {
        Text("来源").frame(maxWidth: .infinity, alignment: .leading)
        Text("桌面").frame(width: 64)
        Text("菜单栏").frame(width: 64)
        Text("单列模式").frame(width: 72)
      }.font(.subheadline.weight(.medium)).foregroundStyle(.secondary).padding(.horizontal, 12)
      ScrollView {
        VStack(spacing: 0) {
          ForEach(model.cards) { card in
            if card.id != model.cards.first?.id { Divider().padding(.leading, 46) }
            sourceRow(card)
          }
        }.background(.background, in: RoundedRectangle(cornerRadius: 10))
      }.scrollBounceBehavior(.basedOnSize)
      HStack {
        Button("显示全部") { model.showCards(Set(model.cards.map(\.id))) }
        Button("恢复默认") { model.showCards(Set(model.cards.map(\.id)).subtracting(["claude"])) }
          .help("显示 Codex、Antigravity 和已启用的 Gemini 账号，收起 Claude")
        Spacer()
        Button("隐藏菜单栏额度") { model.showMenuCards([]) }.disabled(model.menuIDs.isEmpty)
      }
      HStack(spacing: 12) {
        Text("小组件大小")
        Slider(value: Binding(get: { Double(model.zoom) }, set: { model.setZoom(CGFloat($0)) }),
               in: 0.75...1.5, step: 0.05).accessibilityLabel("小组件大小")
        Text("\(Int((model.scale * 100).rounded()))%").monospacedDigit().frame(width: 48)
        Button("还原大小") { model.setZoom(1) }.disabled(model.zoom == 1)
      }
      HStack(spacing: 12) {
        Text("菜单栏周期")
        Picker("菜单栏周期", selection: Binding(get: { model.menuPeriod }, set: model.setMenuPeriod)) {
          Text("短周期").tag(MenuPeriod.short)
          Text("每周").tag(MenuPeriod.week)
          Text("短周期 / 每周").tag(MenuPeriod.both)
        }.labelsHidden().pickerStyle(.segmented)
      }
      Text("勾选后立即生效。桌面至少保留一项，隐藏卡片不影响账号同步。")
        .font(.callout).foregroundStyle(.secondary)
    }
  }

  private func sourceRow(_ card: WidgetCard) -> some View {
    let sole = model.visibleCards.count == 1 && model.visibleCards.first?.id == card.id
    return HStack(spacing: 8) {
      if let icon = card.image(size: 26) {
        Image(nsImage: icon).resizable().scaledToFit().frame(width: 26, height: 26)
      }
      VStack(alignment: .leading, spacing: 3) {
        Text(card.title).fontWeight(.medium).lineLimit(1).help(card.title)
        Text(detail(card)).font(.caption).monospacedDigit().foregroundStyle(.secondary)
          .lineLimit(1).help(detail(card))
      }.frame(maxWidth: .infinity, alignment: .leading)
      Toggle(card.title + " 桌面", isOn: Binding(
        get: { model.visibleCards.contains(where: { $0.id == card.id }) },
        set: { model.setCard(card.id, shown: $0, inMenu: false) }))
        .disabled(sole).help(sole ? "请先选中另一项，或点击其他来源旁的「只看」" : "在桌面显示 " + card.title)
        .frame(width: 64)
      Toggle(card.title + " 菜单栏", isOn: Binding(
        get: { model.menuIDs.contains(card.id) },
        set: { model.setCard(card.id, shown: $0, inMenu: true) }))
        .help("在菜单栏显示 " + card.title).frame(width: 64)
      Button(sole ? "已选" : "只看") { model.showCards([card.id]) }
        .accessibilityLabel("只看 " + card.title).disabled(sole).frame(width: 72)
    }
    .toggleStyle(.switch).labelsHidden()
    .padding(.horizontal, 12).frame(height: 53)
  }

  private func detail(_ card: WidgetCard) -> String {
    let pair = card.reading(in: model)
    var note: String?
    switch card {
    case .antigravity where !model.online: note = "离线"
    case .claude where pair == nil: return "可在「通用与接入」中设置 Claude Code"
    case .gemini: note = pair == nil ? "请先添加账号" : "快照"
    case .web(let row):
      if let issue = model.webIssue(row) { note = issue }
      else if pair?.delayed(at: model.now, interval: model.interval) == true { note = "同步延迟" }
      else if let pair, pair.source != "web" { note = "快照" }
    default: break
    }
    guard let pair else { return note ?? "等待额度记录" }
    let short = pair.short?.summary(model.now) ?? "—"
    let week = pair.week?.summary(model.now) ?? "—"
    return "\(card.shortTitle) \(short)  ·  每周 \(week)" + (note.map { "  ·  " + $0 } ?? "")
  }

  private var accounts: some View {
    VStack(alignment: .leading, spacing: 12) {
      HStack {
        Button("添加或更新账号…") { delegate.bindWeb() }
        Spacer()
        Button("在访达中显示扩展") { delegate.showExtension() }
        Button("同步诊断…") { delegate.diagnose() }
      }
      HStack {
        Text("同步频率")
        Picker("网页同步频率", selection: Binding(get: { model.interval }, set: delegate.setInterval)) {
          ForEach([3, 5, 10, 15, 30, 0], id: \.self) { n in
            Text(n == 0 ? "仅手动" : "\(n) 分").tag(n)
          }
        }.labelsHidden().pickerStyle(.segmented)
      }
      Text("定时同步会短暂打开 Gemini 用量标签页。退出 LocalQuota 后暂停，重新启动后恢复。")
        .font(.callout).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
      ScrollView {
        VStack(alignment: .leading, spacing: 0) {
          if model.accounts.isEmpty {
            Text(model.bound ? "绑定信息异常，请检查同步诊断。" : "添加 Gemini 网页账号并加载浏览器扩展后，即可在这里管理同步。")
              .frame(maxWidth: .infinity, alignment: .leading).padding(14)
          }
          ForEach(model.accounts) { row in
            if row.id != model.accounts.first?.id { Divider() }
            accountRow(row)
          }
        }.background(.background, in: RoundedRectangle(cornerRadius: 10))
      }.scrollBounceBehavior(.basedOnSize)
      if model.bound {
        Text("关闭同步会停止查询并隐藏该账号。只想隐藏卡片，请在「显示内容」中调整。")
          .foregroundStyle(.secondary).font(.callout)
        HStack {
          Button("查看网页用量") { delegate.openGemini() }
          Spacer()
          Button("移除全部账号…", role: .destructive) { delegate.disconnect() }
        }
      } else {
        HStack {
          Button("查看网页用量") { delegate.openGemini() }
          Button("导入快照…") { delegate.importPanel() }
          Button("用量面板读取…") { delegate.panelAccess() }
          Button("清除快照") { delegate.clearPanel() }.disabled(model.standalone == nil)
        }
      }
    }
  }

  private func accountRow(_ row: WebAccount) -> some View {
    let pending = model.webPending.contains(row.account)
    return HStack(spacing: 12) {
      VStack(alignment: .leading, spacing: 4) {
        Text(row.label + "  (u/\(row.slot))").fontWeight(.medium).lineLimit(1)
        Text(row.enabled ? detail(.web(row)) : "已停用")
          .font(.caption).foregroundStyle(.secondary).lineLimit(1)
      }.frame(maxWidth: .infinity, alignment: .leading)
      Toggle("同步", isOn: Binding(get: { row.enabled }, set: { value in
        if row.enabled != value { delegate.toggleAccount(row) }
      })).toggleStyle(.switch).fixedSize().accessibilityLabel("同步 " + row.label)
      Button(pending ? "同步中…" : "刷新") { model.manualRefresh(account: row.account) }
        .disabled(!row.enabled || pending).accessibilityLabel("仅刷新 " + row.label)
      Button("移除…", role: .destructive) { delegate.removeAccount(row) }
        .accessibilityLabel("移除 " + row.label)
    }.padding(12)
  }

  private var general: some View {
    ScrollView {
      VStack(alignment: .leading, spacing: 12) {
        Toggle("登录时启动", isOn: Binding(get: { autoStart }, set: { value in
          savingAutoStart = true
          delegate.setLogin(value) { actual in
            autoStart = actual
            savingAutoStart = false
          }
        })).toggleStyle(.switch).disabled(savingAutoStart)
        Divider()
        Text("Claude Code").font(.headline)
        Text("仅在你确认接入后，才会添加状态栏命令。需要 Claude Code 提供订阅额度。没有会员可以保持收起。")
          .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        Button("设置 Claude Code…") { delegate.claudeSetup() }
        Divider()
        HStack {
          Button("打开 Antigravity") { delegate.openAG() }
          Button("打开 Gemini App") { delegate.openNative() }
        }
        Divider()
        HStack {
          Text("LocalQuota " + (Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""))
            .foregroundStyle(.secondary)
          Spacer()
          Button("退出小组件") { delegate.stop() }
        }
      }.padding(16).background(.background, in: RoundedRectangle(cornerRadius: 10))
    }.scrollBounceBehavior(.basedOnSize)
  }
}
