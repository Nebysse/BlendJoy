# BlenJoy — PS5 风格手机蓝牙手柄遥控 Blender 系统

**BlenJoy** 是一套由 **原生 C11 DLL 层 + Blender 4.2/5.x 插件层 + 现代 Kotlin/Jetpack Compose 安卓端** 组成的三层低延迟蓝牙交互系统。将你的安卓手机变成一个 **PS5 DualSense 遥控手柄**，通过电脑蓝牙直连 Blender，并可直接在 Blender 中为任意物体可视化添加 **「按钮/摇杆/扳机/陀螺仪 → 物体属性/数据路径」** 事件绑定。

---

## 系统三层架构

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  Android App (`android_app/`) — BlenJoy Pad                                │
│  Kotlin 2.1 + Jetpack Compose + Material 3 + Clean Architecture + MVI      │
│  Koin 4 DI + Coroutines/StateFlow + DataStore + 6-DoF Gyro + DualSense Haptic│
└───────────────────────────────────┬────────────────────────────────────────┘
                                    │ 46-50 Bytes 二进制帧 + CRC16-CCITT (60~120Hz)
                                    │ 经典蓝牙 RFCOMM (UUID: 8b4c9e20-6f3a-4b11-9d2e-7a5c1f0e3b21)
                                    │ (+ 可选 Wi-Fi / USB adb reverse TCP:19555 双模)
                                    ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  Native C11 DLL (`native/` -> `blender_addon/blenjoy/bin/blenjoy_bt.dll`)  │
│  纯 C11 + Win32 Winsock2 Bluetooth (`ws2bth.h`, `ws2_32.lib`, `bthprops.lib`)│
│  • 独立 C 后台 I/O 线程（零 Python GIL 阻塞，不掉 Blender 视口帧率）         │
│  • 自动发布 Windows 蓝牙 SDP RFCOMM 服务，零第三方 Python 依赖               │
│  • 原生 C 径向死区计算、边沿/双击事件环形队列、双向震动与 HUD 标签回传       │
└───────────────────────────────────┬────────────────────────────────────────┘
                                    │ ctypes 零拷贝结构轮询 (~0.05ms/tick)
                                    ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  Blender 扩展插件 (`blender_addon/blenjoy/`) — 兼容 Blender 4.2 ~ 5.3       │
│  • N 面板 `BlenJoy` + 物体属性页 `BlenJoy PS5 Controller Events`            │
│  • 每物体独立事件列表（保存于 `.blend` 文件内），支持多物体同时遥控           │
│  • 交互式「Learn Input」按键学习 + 常用 RNA 路径快捷选择 + 5 套一键预设      │
│  • 实时关键帧录制 (Auto-Record Keyframes) + 3D 视口 GPU HUD 监控浮层         │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 目录结构

- [`protocol/PROTOCOL_SPEC.md`](protocol/PROTOCOL_SPEC.md) — 跨端二进制通信协议规范（C / Python / Kotlin 逐字节对齐，含 6 轴陀螺仪角速度 + 0.01° 绝对体感姿态角）
- [`native/`](native/) — 原生 C11 动态库源码 (`blenjoy_bt.c`, `blenjoy_api.h`, `blenjoy_protocol.h`, `CMakeLists.txt`, `build_dll.ps1`, `tests/test_native.c`)
- [`blender_addon/blenjoy/`](blender_addon/blenjoy/) — Blender 4.2 ~ 5.3 官方 Extension 插件源码（全量简体中文 + 自定义逻辑节点树 `BlenJoy 逻辑编辑器` + 内置 `bin/blenjoy_bt.dll`）
- [`android_app/`](android_app/) — 安卓 PS5 手柄应用（Kotlin 2.1 + Jetpack Compose + MVI + Koin 4 + 全量中英双语 + 6 轴陀螺仪一键归零）
- [`benchmark/BlenJoy_Pinball_Benchmark.blend`](benchmark/BlenJoy_Pinball_Benchmark.blend) — 4 球永动赛博霓虹弹珠机 Benchmark 演示工程（NeDO OpenCL GPU 刚体 + 几何节点楔形传送带 + BlenJoy 逻辑节点树直连手机手柄）
- [`tests/`](tests/) — Blender 真实无头端到端集成测试（`test_blender_addon.py`、`test_logic_nodes.py`）
- [`scripts/package_all.ps1`](scripts/package_all.ps1) — 一键编译 DLL、打包 Blender 插件 ZIP 与复制 APK
- [`dist/`](dist/) — 预编译即用产物：`blenjoy_blender_addon.zip`、`BlenJoyPad-debug.apk`

---

## 快速上手

### 1. 安装 Blender 插件
1. 打开 Blender（4.2 / 4.5 / 5.0 / 5.2+），进入 **编辑 → 偏好设置 → 插件 / 扩展 → 从磁盘安装**，选择 `dist/blenjoy_blender_addon.zip` 并启用 **BlenJoy - PS5 Phone Bluetooth Controller**。
2. 在 3D 视口按 `N` 打开侧边栏，切换到 **BlenJoy** 标签页。
3. 点击 **Start Bluetooth Controller Server**（默认 **Bluetooth + TCP 双模**，会在 Windows 上自动注册蓝牙 RFCOMM SDP 服务，并显示本机蓝牙名称与 MAC）。

### 2. 安装并连接安卓 App (`BlenJoy Pad`)
1. 将 `dist/BlenJoyPad-debug.apk` 安装到安卓手机（Android 8.0+ / 推荐 Android 12+）。
2. **首次蓝牙配对**：在手机系统蓝牙设置中与你的 Windows 电脑配对一次（只需配对一次）。
3. 打开 **BlenJoy Pad**（自动全屏横屏 PS5 DualSense 布局）：
   - 点击顶部中央 **Connect PC** → 授予蓝牙权限 → 在已配对列表中点击你的电脑名称（带 `[PC]` 标记）即可毫秒级连接！
   - 也支持切换 **TCP / Wi-Fi / USB** 标签页（局域网 IP 或 `adb reverse tcp:19555 tcp:19555` 直连 `127.0.0.1`）。

### 3. 在 Blender 中使用自定义逻辑节点树 (`BlenJoy Logic Editor`) 控制任意物体

将任意窗口切换为 **BlenJoy Logic Editor**（与几何节点、着色器编辑器同级），或在 3D 视口 `N` 面板 → **BlenJoy → BlenJoy Logic Node Trees** 中操作：

- **方式 A（最快）：1 键生成可视化逻辑节点树模板**
  - `RC Logic`：左摇杆本地移动、右摇杆转向、`×` 弹跳 + 手机震动反馈
  - `Multi-Object`：**单棵逻辑树同时控制多个物体**——左摇杆移动网格、R2 经 `Map Range + Smooth` 控制灯光功率、超 85% 触发 `Compare → Send Phone Haptic` 震动预警、`△` 切换可见性
  - `Gyro Camera`：手机 6-DoF 陀螺仪控制相机视角、R2 线性缩放焦距 `data.lens`、`×` 播放暂停、`Options` 录制关键帧
  - `Material FX`：R2 直接驱动 Principled BSDF 发光强度、`× / ○` 驱动 `Counter` 计数器写入自定义属性并在节点内 `Debug Monitor` 实时显示

- **方式 B（`Shift + A` 自由搭积木式逻辑树）**
  - **PS5 Input & Sources（蓝色节点）**：`PS5 Button`（输出 `On Press / On Release / Double Tap / Held / Value`）、`PS5 Analog Stick`、`PS5 Trigger`、`PS5 Touchpad`、`PS5 6-DoF Gyro`、`Frame Tick`、`Object Reference`、`Constant Value`
  - **Logic, Math & State（灰蓝节点）**：`Math`（含 `Speed × dt`）、`Map Range`、`Smooth / Damp`（平滑阻尼）、`Toggle / Flip-Flop`、`Counter / Accumulator`、`Compare / Threshold`（支持阈值穿越边沿事件）、`Logic Gate`（轻松做 `L1 + ×` 组合键）、`Switch / Select`、`Cooldown / Gate`、`Combine / Separate XYZ`
  - **Object & Scene Control（橙棕节点）**：
    - `Get Object Property`（读取场景任意物体位姿/属性，实现**闭环反馈逻辑**）
    - `Object Transform`（控制任意指定物体的位移/旋转/缩放；`Exec` 端口不连线则每帧连续运行，连线则按事件触发）
    - `Set Object Property`（控制任意 `RNA Data Path`、自定义属性、形态键、`Principled BSDF` 材质参数、可见性）
    - `Timeline Control`（播放/暂停/单帧步进/关键帧录制）
  - **Phone Feedback & Debug（紫色节点）**：`Send Phone Haptic / LED`（向安卓手机实时发送震动与灯条变色）、`Debug Monitor`（节点内实时数值监视器）
  - **双向 HUD 自动同步**：逻辑树中每个 PS5 输入节点的名称会自动推送到手机屏幕按键下方显示。
  - 同时仍保留可选的 **Quick Per-Object Events**（单物体快捷绑定面板）与 **Auto-Record Keyframes** 实时关键帧录制。

---

## 本地重新构建与测试

```powershell
# 1. 编译原生 C11 DLL 并运行 C 测试套件
powershell -ExecutionPolicy Bypass -File .\native\build_dll.ps1
.\native\build\blenjoy_native_test.exe

# 2. 运行 Blender 真实环境端到端测试
& "D:\Program Files\CG\blender\stable\blender-4.5.15-windows-x64\blender.exe" `
  --background --factory-startup --python-exit-code 1 --python .\tests\test_blender_addon.py

# 3. 编译安卓 Debug APK 并运行单元测试
cd .\android_app
.\gradlew.bat :app:testDebugUnitTest :app:assembleDebug

# 4. 打包全部交付产物到 dist/
cd ..
powershell -ExecutionPolicy Bypass -File .\scripts\package_all.ps1
```
