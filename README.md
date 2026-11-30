<div align="center">

<img src="assets/readme/hero.svg" alt="12306 Fair Ticket Windows 桌面端与共享引擎总览" width="100%">

<br><br>

**面向春运、节假日与日常开售场景的开源 12306 桌面与命令行购票助手**<br>
基于 [`Tuan-Space/12306FairTicket`](https://github.com/Tuan-Space/12306FairTicket) (`v2.1.0`) 衍生维护，同步适配最新后端安全状态机、北京时间基准、扫码自适应刷新与国铁 2026 车次改革规则。

[快速运行源码](#快速上手) · [适配更新对比](#本-fork-相对上游的适配更新) · [四步实景界面](#四步实景界面) · [安全状态机原理](#执行时序与订单安全机制) · [上游 v2.1.0 发布页](https://github.com/Tuan-Space/12306FairTicket/releases/tag/v2.1.0)

</div>

---

## 核心设计理念

12306 Fair Ticket 把所有确定性准备动作前移到**开售前**，把最严格的防误触边界留在**下单时**，同时让 GUI 与 CLI 共享同一套 [`TicketRunner`](ticket_app/runner.py) 引擎，避免双份逻辑分叉。

- **开售前自动校准与热身**：通过低 RTT 服务器采样估算单调时钟偏移，在开售前完成登录复查、二次终校时及查询 Cookie 预热，减少开售瞬间的无谓往返。
- **跨站点有序购物车**：不同出发/到达站对、指定车次或不限车次、十二种席别均可加入同一个备选清单并手动排序；同站对每轮复用查询结果，共享限速，任一候选中签即整车停止。
- **可切换深浅主题与纯本地凭证**：基于 PySide6 (`Qt 6`) 构建 `750×880` 逻辑像素四步向导；仅支持可移植的 **JSON v5** 配置导出，不向配置文件写入 Cookie、二维码、Token 或证件号。
- **单队列不可逆订单防护**：明确区分 `safe` 与 `confirm_sent` 边界；一旦发出确认排队请求或返回状态不明，立即进入 `BookingOutcome.REVIEW` 停机提示人工核对，严禁自动重试或并行抢单。

---

## 四步实景界面

前三步仅作参数准备与本地整理，**只有第 ③ 步确认页点击“开始任务”才会进入调度流程**。以下四张截图来自上游 `v2.1.0` 实际 GUI 控件输出（[`docs/四步订票流程操作说明.md`](docs/四步订票流程操作说明.md)）：

<div align="center">
<table>
  <tr>
    <th width="50%">1 · 设置行程与跨站购物车</th>
    <th width="50%">2 · 扫码登录与逐人票种选择</th>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/images/cart-trip.png" alt="步骤 1：设置乘车日期、开售时间与跨站点购物车备选" width="420">
    </td>
    <td align="center">
      <img src="docs/images/cart-login.png" alt="步骤 2：12306 扫码登录状态、三列乘车人勾选与成人/学生票种设置" width="420">
    </td>
  </tr>
  <tr>
    <th>3 · 确认清单与座位 / 铺位 / 静音偏好</th>
    <th>4 · 倒计时遥测、辅助校准与紧凑日志</th>
  </tr>
  <tr>
    <td align="center">
      <img src="docs/images/cart-confirm.png" alt="步骤 3：任务清单总览、座位关系图与卧铺/静音偏好设置" width="420">
    </td>
    <td align="center">
      <img src="docs/images/cart-waiting.png" alt="步骤 4：等待开售倒计时、查询轮数、RTT 与时钟偏移指标卡片及底部详细日志" width="420">
    </td>
  </tr>
</table>
</div>

> [!NOTE]
> 上述界面支持深/浅双套主题（[`assets/app.qss`](assets/app.qss) 与 [`assets/app_light.qss`](assets/app_light.qss)），第 ①–③ 步右下角悬浮圆形购物车按钮可随时拖拽排序或用 `Alt+↑/↓` 调整优先级。

---

## 执行时序与订单安全机制

<div align="center">
<img src="assets/readme/workflow-safety.svg" alt="12306 Fair Ticket 开售前维护时序与 BookingOutcome 不可逆订单安全状态机" width="100%">
</div>

1. **周期维护与会话恢复**：进入定时等待后，`ServerClock` 自动对齐北京时间，通常在 `T-3min` 复查登录、`T-1min` 执行终校时并在热身前预置查询 Cookie；若等待期间会话失效，任务暂停并要求重新扫码，扫码恢复后自动重新匹配乘车人并延续原目标。
2. **乘车日与跨夜站点防错日**：查询返回的 `start_train_date` 可能为列车前一日的始发日期；程序始终按用户选定的乘车日期提交，并在排队计数前核对官方订单日期，避免跨夜经停车错日。
3. **偏好不越界原则**：座位关系（`A/B/C/D/F`）、上中下铺数量及二等座静音车厢均作为服务端能力允许下的下单偏好；不支持时按规则回退由系统在当前选定席别内分配，绝不会自动更改车次或跨席别代订。

更多调度细节与字段校验规则见 [`docs/抢票原理说明.md`](docs/抢票原理说明.md)。

---

## 本 Fork 相对上游的适配更新

本仓库 `feat/adapt-backend-updates` 分支在完整保留原项目 Windows Qt 6 四步架构与深浅样式的基础上，重点同步了以下后端稳定性、安全性与行业规则适配：

| 适配模块 | 核心源码 | 具体改进说明 |
| :--- | :--- | :--- |
| **统一北京时间基准** | [`ticket_app/timezone.py`](ticket_app/timezone.py)<br>[`ticket_app/clock.py`](ticket_app/clock.py)<br>[`ticket_app/gui/validation.py`](ticket_app/gui/validation.py) | 引入固定的 `UTC+08:00` (`BEIJING`) 时区对象；无论宿主系统处于何种本地时区，开售倒计时、定时校验及乘车日期判定均严格对齐铁路北京时间。 |
| **查询页面 Cookie 预热** | [`ticket_app/client.py`](ticket_app/client.py) | 新增 `_prepare_query_page()` 在查询前预热 `leftTicket/init` 与相关会话 Cookie，降低冷启动首次余票请求的异常率。 |
| **二维码自动刷新与重校验** | [`ticket_app/client.py`](ticket_app/client.py)<br>[`ticket_app/gui/worker.py`](ticket_app/gui/worker.py) | 支持扫码等待与恢复登录过程中的过期二维码自动再生（`request_new_qr` / `_emit_code_expired`）与完整会话校验。 |
| **联系人查询与下单 DTO 分离** | [`ticket_app/client.py`](ticket_app/client.py) | 明确拆分为界面联系人读取 `list_passengers()` 与确认页下单构造 `get_booking_passengers(token)`，隔离展示数据与提单字段并保持重名歧义保护。 |
| **不可逆订单状态机强化** | [`ticket_app/runner.py`](ticket_app/runner.py) | 通过 `BookingOutcome` 与 `_ORDER_TRANSITIONS` 明确限制 `safe → confirm_sent → queued / unknown / success` 合法跃迁；进入 `confirm_sent` 或 `unknown` 后锁定重订并要求人工去 12306 核对。 |
| **2026 车次编排改革适配** | [`ticket_app/train_policy.py`](ticket_app/train_policy.py) | 扩展动车组前缀常量 `HIGH_SPEED_PREFIXES = ("G", "D", "C", "X", "T", "K")`，兼容第一批 `N/V/Z/Y` 与纯数字普速车次识别（`S` 字头待第二批实施细则明确后再行确认）。 |

---

## 快速上手

> [!IMPORTANT]
> 当前 `feat/adapt-backend-updates` 分支面向 Windows 10/11 x64（Python 3.12）提供完整源码与回归测试；**尚未在本 Fork 中直接发布预编译的 Windows 安装包**。若你希望直接使用历史原生 Release 二进制包，可前往上游 [`Tuan-Space/12306FairTicket v2.1.0`](https://github.com/Tuan-Space/12306FairTicket/releases/tag/v2.1.0)；如需包含本分支全部后端适配的新版本，推荐按下方步骤从源码运行或自行打包。

### 1. 环境准备（Windows PowerShell）

需要安装 **Python 3.12** 与 **Git**。在工作目录执行：

```powershell
git clone -b feat/adapt-backend-updates https://github.com/PYFGDUF/12306FairTicket.git
cd 12306FairTicket
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt
.\.venv\Scripts\python.exe -m pip check
```

> 若仅需运行 GUI 可安装 `requirements/gui.txt`（仅 PySide6 桌面运行）；若仅使用无头命令行 CLI 可安装 `requirements/base.txt`。详细说明见 [`docs/开发指南.md`](docs/开发指南.md)。

### 2. 启动图形界面（GUI 模式）

```powershell
.\.venv\Scripts\python.exe gui.py
```

- 界面操作与配置文件（**JSON v5**）完全独立，不读取根目录 `config.py`。
- 支持导入/导出不包含凭据的工程配置文件（v1–v4 旧格式已弃用）。

### 3. 启动命令行模式（CLI 模式）

CLI 模式与 GUI 共用同一核心调度引擎，适合在服务器或终端环境下通过静态配置文件运行：

1. 编辑根目录 [`config.py`](config.py)，设置必填的 `CART_ITEMS` 有序列表、乘车日期 `TRAIN_DATE`、乘车人 `PASSENGER_NAMES` 及开售/停止时间 `START_AT` / `STOP_AT`。
2. 离线校验配置语法与字段合法性（不触发任何网络请求）：
   ```powershell
   .\.venv\Scripts\python.exe main.py --validate-config
   ```
3. 启动定时等待或轮询任务：
   ```powershell
   .\.venv\Scripts\python.exe main.py
   ```

---

## 本地测试与 Windows 打包

### 运行离线回归测试

所有自动化测试基于模拟客户端运行，**不会访问线上 12306 接口、登录真实账号或提交任何订单**。在 `feat/adapt-backend-updates` 分支中已实测通过 **1,113 项测试与 13 项子测试**：

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp .pytest-tmp-local
Remove-Item Env:QT_QPA_PLATFORM
```

<details>
<summary>查看本仓库主要源码目录与模块职责</summary>

| 路径 | 职责说明 |
| :--- | :--- |
| [`gui.py`](gui.py) / [`main.py`](main.py) / [`config.py`](config.py) | 桌面界面入口、命令行入口与 CLI 参数模板 |
| [`ticket_app/`](ticket_app/) | 共享客户端 (`client.py`)、时间校准 (`clock.py` / `timezone.py`)、核心调度器 (`runner.py`)、2026 车次策略 (`train_policy.py`) 与 PySide6 界面 (`gui/`) |
| [`assets/`](assets/) | `app.qss` / `app_light.qss` 双套主题、`app_icon.svg`、`stations_snapshot.json` 离线站点快照及 README 矢量视觉资源 |
| [`scripts/`](scripts/) | Windows PyInstaller 打包脚本 (`build_windows.ps1` / `12306FairTicket.spec`) 与打包校验脚本 (`verify_bundle.py`) |
| [`tests/`](tests/) | 涵盖时区、预热、扫码刷新、联系人安全、订单状态机、2026 新字头及 Qt 交互的回归测试集 |
| [`docs/`](docs/) | 四步操作指南、原理详解、开发指南、更新记录及第三方许可声明 |

</details>

### 自行构建 Windows 便携版 EXE

在 Windows 10/11 x64 环境安装完 `requirements/dev.txt` 后，可执行构建脚本生成独立目录 `dist/12306FairTicket/`（包含 `12306FairTicket.exe` 与 `_internal/`，复制移植时需保留完整 `_internal/` 目录）：

```powershell
.\scripts\build_windows.ps1 -Python '.\.venv\Scripts\python.exe'
```

构建完成后可使用 [`scripts/verify_bundle.py`](scripts/verify_bundle.py) 比对打包目录与源码资产一致性。*注：跨平台适配阶段尚未在真实 Windows 宿主机上实际运行该打包脚本。*

---

## 文档索引、上游致谢与使用边界

- **详细文档**：[四步订票流程操作说明](docs/四步订票流程操作说明.md) · [校时与抢票原理](docs/抢票原理说明.md) · [源码恢复、开发与打包指南](docs/开发指南.md) · [版本更新记录](docs/CHANGELOG.md) · [第三方组件许可声明](docs/THIRD_PARTY_NOTICES.md)
- **原项目致谢**：本项目基于 [`Tuan-Space/12306FairTicket`](https://github.com/Tuan-Space/12306FairTicket) 构建与二次适配，核心四步桌面 UI 设计、跨站点购物车体验与基础安全架构均源自原作者工作。
- **合规与边界说明**：本工具仅面向个人正当购票准备与自动化辅助测试学习使用，不提供绕过验证码、突破官方限流或任何自动化刷票分发能力；任何情况下以 12306 官方网站/App 中的真实订单状态与出票结果为准。
