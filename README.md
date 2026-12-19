<div align="center">

# LocalQuota

**在桌面查看 AI 剩余额度和重置倒计时**<br>
Track **Codex**, **Antigravity**, **Gemini** and **Claude Code** quotas on Windows and macOS.

[![Latest Release](https://img.shields.io/github/v/release/rayne-zz/LocalQuota?style=flat-square&label=Release&color=1263CB)](https://github.com/rayne-zz/LocalQuota/releases/latest)
[![Checks](https://img.shields.io/github/actions/workflow/status/rayne-zz/LocalQuota/test.yml?style=flat-square&label=macOS%20CI)](https://github.com/rayne-zz/LocalQuota/actions/workflows/test.yml)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20%7C%20macOS%2014%2B-343942?style=flat-square)
[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=flat-square)](LICENSE)

<sub>基于 Kai 的 <a href="https://github.com/eros69991-beep/agent-widget">agent-widget</a> 二次开发 · Windows 与 macOS 版由 <a href="https://github.com/rayne-zz">@rayne-zz</a> 开发与维护</sub>

[![下载 Windows 10 / 11 x64 便携包](docs/download-windows.svg)](https://github.com/rayne-zz/LocalQuota/releases/latest/download/LocalQuota-Windows-x64.zip)
&nbsp;
[![下载 macOS 14+ 源码安装包](docs/download-macos.svg)](https://github.com/rayne-zz/LocalQuota/releases/latest/download/LocalQuota-macOS.zip)

[Windows 使用指南](Windows/README.md) · [macOS 使用指南](macOS/README.md) · [更新记录](https://github.com/rayne-zz/LocalQuota/releases) · [反馈问题](https://github.com/rayne-zz/LocalQuota/issues)

<img src="docs/preview.png" width="820" alt="LocalQuota macOS 桌面小组件预览：并排显示 Codex、Antigravity、独立 Gemini 账号与 Claude Code">

<sub>macOS 桌面小组件预览（示例数据）· 圆环显示<b>剩余百分比</b>，剩余 ≤ 20% 时自动变红</sub>

</div>

## 快速开始

| 平台 | 下载与启动 | 完整文档 |
| :--- | :--- | :--- |
| **Windows 10 / 11 (x64)** | 下载并完整解压 [便携包](https://github.com/rayne-zz/LocalQuota/releases/latest/download/LocalQuota-Windows-x64.zip)，双击 **`启动 LocalQuota.vbs`**（已内置 Python 与界面依赖） | [Windows 使用指南 →](Windows/README.md) |
| **macOS 14+** | 安装 Apple 命令行工具（`xcode-select --install`），解压 [源码安装包](https://github.com/rayne-zz/LocalQuota/releases/latest/download/LocalQuota-macOS.zip)，双击 **`安装.command`** | [macOS 使用指南 →](macOS/README.md) |

<details>
<summary>查看 Windows 版桌面小组件预览</summary>
<br>
<p align="center">
  <img src="docs/windows-preview.png" width="820" alt="LocalQuota Windows 桌面小组件预览">
</p>
</details>

## 只显示你关心的额度

<table>
<tr>
<td width="210" align="center" valign="middle">
<img src="docs/single.png" width="174" alt="macOS 仅显示 Codex 的 5 小时和每周额度"><br>
<sub>单列模式 · Codex</sub>
</td>
<td valign="middle">
<b>只用一个助手？</b> 点击左上角设置按钮，在「显示内容」中点对应行的 <b>只看</b>。<br><br>
<b>想并排对比？</b> 打开多个「桌面」开关。超过四列时可横向滚动。<br><br>
<b>留出桌面空间</b>　菜单栏和系统托盘可单独选来源。Mac 可并排显示短周期和每周额度，桌面小组件支持 75%–150% 等比例缩放。
</td>
</tr>
</table>

单击小组件可将它移到前面，拖动背景可调整位置。需要一直显示时，打开 **窗口置顶**。点击 **↻** 刷新，卡片底部会显示更新时间或同步提示。

<p align="center">
  <img src="docs/windows-settings.png" width="660" alt="Windows 显示设置，可分别选择桌面和托盘来源"><br>
  <sub>Windows 设置窗口 · 示例数据</sub>
</p>

## 接入你的账号

| 来源 | 开始使用 | 额度如何更新 |
| :--- | :--- | :--- |
| **Codex** | 用 ChatGPT 账号登录本机 Codex 并使用一次 | 从本地会话读取。Mac 手动刷新或记录过期时还会通过 Codex CLI 联网查询。 |
| **Antigravity** | 登录并保持 Antigravity 运行 | 通过本机服务读取 Gemini 额度。 |
| **Gemini 网页版** | 在「Gemini 账号」添加账号，加载浏览器扩展 | 保留一个普通浏览器窗口即可后台同步。支持多个账号并排显示、单独刷新。 |
| **Claude Code** | 默认收起。在设置中接入后重启 Claude Code | 支持订阅额度的账号会在回复后通过[官方状态栏](https://code.claude.com/docs/en/statusline#rate-limit-usage)更新。 |

> [!TIP]
> **独立 Gemini 账号**需要在浏览器中选择整个 `extension` 文件夹。Windows 和 macOS 都会在退出 LocalQuota 后暂停定时同步，重新启动后按原频率恢复。定时同步和全局刷新只查询桌面、Mac 菜单栏或 Windows 系统托盘勾选的账号。隐藏的账号仍可在「Gemini 账号」中单独刷新。查看 [Windows 配置步骤](Windows/README.md#配置独立-gemini-网页多账号) 或 [Mac 配置步骤](macOS/README.md#配置-gemini-多账号)。

<details>
<summary>如何接入或断开 Claude Code？</summary>

已有的自定义状态栏会保留。接入方式、断开步骤与测试范围见 [Windows 指南](Windows/README.md#可选的-claude-code-额度) 和 [Mac 指南](macOS/README.md#可选的-claude-code-额度)。

</details>

## 数据与隐私

账号配置、偏好和额度缓存保存在本机。Gemini 扩展访问 [Google 官方用量页](https://gemini.google.com/usage)，在本地计算邮箱摘要以匹配账号，不申请 Cookie 或浏览历史权限。提交反馈前，请遮挡截图里的邮箱与昵称。

---

<sub>LocalQuota 沿用 [MIT 许可证](LICENSE)。Windows 便携包中的第三方组件适用各自许可证。</sub>
