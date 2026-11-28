# 装甲沙盒 · 电脑版（Windows）操作指南

把 `装甲沙盒模组版_2.6.2.apk` 里的游戏本体取出来，在电脑上双击就能玩，不用安卓模拟器、不用装 Steam。

![贯穿测试](docs/spear-impact.png)

## 四步开玩

1. 在原位置解压 site.zip
2. 双击 **`启动游戏.cmd`**；
3. 等 3～5 秒，弹出一个没有地址栏的 **Armor Sandbox** 窗口，点“开始游戏”；
4. 玩完关掉窗口就行。

后台那个小服务器会自己空闲一小时退出；想立刻关掉就双击 **`停止服务器.cmd`**。

## 前提

- Windows 10/11，装了 **Edge 或 Chrome**（需要 WebGL2 支持硬件加速）；
- 装了 **Python 3**，且在 PATH 里（命令行敲 `python --version` 有输出）。只用到标准库，不用 `pip install`。
  没有的话：<https://www.python.org/downloads/>，安装时勾选 *Add python.exe to PATH*。

## 目录里有什么

```
ArmorSandbox-PC\
  启动游戏.cmd          ← 双击这个
  停止服务器.cmd        ← 立刻关掉后台服务器（可选）
  server.py             ← 本机静态服务器（只监听 127.0.0.1）
  site\                 ← 从 APK 取出的游戏本体（已打补丁）
  designs\              ← 做好的蓝图（EVA-01）
  docs\                 ← 截图
  tools\extract.py      ← 重新从 APK 提取
  tools\patch_pc.py     ← 那行兼容性补丁（见下）
  tools\add_longinus.py     ← 加入自定义材质 Longinus（见下）
  tools\add_eva_materials.py ← 加入 EVA 系列材质 + AT Field
  tools\add_at_field.py      ← 单独的 AT Field 补丁
  tools\make_eva_blueprint.py / make_eva01.py / image_to_eva.py ← 生成 EVA-01 蓝图
  tools\cdp_drive.py    ← 无头浏览器自动化（自己验证游戏内效果用）
  .state\               ← 端口号、进程号、日志、原始文件备份，可随便删
```

## 自定义材质：Longinus（绝对刚性）

在 **建造 → 弹药/目标 → 材质列表最底部 `MOON` 组**（`EVA-01` 系列旁边），
外观和斯大林合金完全一样（同一个暗红色 `[182,22,30]`），只是属性被拉满：

![Longinus 贯穿](docs/spear-hole.png)

| 属性 | 斯大林合金 | **Longinus** | 作用 |
| --- | --- | --- | --- |
| 密度 | 20 g/cm³ | 20 g/cm³ | 手感/质量不变 |
| 杨氏模量 | 300 GPa | **1 000 GPa** | 刚度极高，几乎不弹性弯曲 |
| 屈服 / 断裂 / 抗压 | 20 / 24 / 50 GPa | **1 000 / 1 000 / 1 000 GPa** | 远超引擎的“变形阈值” |
| 延伸率 `ductility` | 0.5 | **0** | 没有塑性流动：不弯、不塌 |
| Weibull 模数 | 20 | **1 000 000** | 没有瑕疵分布，不会从某点起裂 |
| 熔点 / 沸点 | 9000 / 15000 K | **100 000 / 200 000 K** | 撞不化、烧不化 |
| `indestructible` | 无 | **true** | 引擎自带标记（Bedrock 用的就是它） |

引擎里有两处硬阈值：`yieldStrength ≥ 1e11` 的金属会被跳过“塑性变形/塌陷”分支，
`indestructible` 的材质在受击、爆炸、侵蚀时直接免伤。两项都命中，所以它是最接近“绝对刚体”的做法。

实际表现：

- **当目标用时**：整块被钉死，不会被推动、不会凹陷、不会被击穿，炮弹会在它表面碎掉/跳弹；
- **当弹药用时**：照常飞行、不会在撞击中变形或碎裂；
- 它仍然是普通材质，可以画笔涂、油漆桶填充、导入导出设计。

想改数值：编辑 `tools\add_longinus.py` 里的 `ENTRY_BODY`（或直接改 `site\assets\*.js` 里 id 为 `longinus` 的那一段），
然后删掉三份 JS 里的 `longinus` 条目重新跑一次脚本。想整个去掉：`python tools\extract.py` 重新解包，
再 `python tools\patch_pc.py`。打补丁前的原始文件备份在 `.state\orig\`。

> 只想要“永远不变形但会被打飞”？把条目里的 `indestructible:!0` 去掉即可 ——
> 单靠 1e12 的强度也能保证不弯不断，只是不再享有“免伤/钉死”待遇。

## 它是怎么跑起来的

这个 APK 是 **Capacitor/Cordova** 打包的网页应用，游戏的全部代码和素材都在 `assets/public/` 里，
手机上也是 WebView 在跑这份东西。所以电脑上不用模拟器：把这份网页解出来，用本机服务器喂给浏览器即可。

`server.py` 不能省，原因有三个：

1. 游戏用 ES 模块，`file://` 打开会被浏览器的跨域规则拦死；
2. 物理引擎要 `crossOriginIsolated` 才肯开 `SharedArrayBuffer` 多线程（服务器已加 COOP/COEP 头）；
3. 片头 mp4 要 Range 请求，`.js`/`.webmanifest` 要正确的 MIME 类型。

## 唯一的一处代码改动

这个 APK 是 Play 商店版（`site/build-flavor.txt` = `store`）。它的网页代码里写死了：
只有运行在“安卓外壳 + https://localhost”里才显示游戏，否则只显示一张“请在应用中游玩，PC 版即将登陆 Steam”的卡片。

为了在电脑上玩，我把它那个环境判断改成“永远合格”（压缩后是 `function Dz(){...}`，只改这一处，文件小 94 字节）。
细节见 `tools/patch_pc.py`。没有改物理、素材、存档格式，也没有碰内购：
完整版仍然走 Google Play 的原逻辑，PC 上买不了，免费版本来就够玩（所有实验都能玩）。

APK 里另外那约 20 MB 的“模组版外壳”（`assets/bsk`、`float`、`login` 等）是第三方加的登录页/悬浮窗/推广层，
跑在安卓原生侧，和游戏无关，这里直接跳过。

想恢复原样：`python tools\extract.py` 重新解包即可。

## 存档

- **位置**：你平时那个 Edge/Chrome 的站点数据里（`127.0.0.1:43110` 的 localStorage + IndexedDB）。
  也就是说，它和你日常浏览共用浏览器配置，没有单独做存档目录。
- **清档**：游戏内“设置”里重置，或在浏览器里清除 `127.0.0.1:43110` 的站点数据。
- **换电脑**：拷整个 `ArmorSandbox-PC` 文件夹过去即可；存档不跟着走。

## 调画质 / 性能

右侧面板有画质档位（低/中/高/超高/极致/最高）和粒子数量，默认“高”。
如果卡，先把画质降到“中”。

高级参数（改 `play.ps1` 里 `--app=` 那一行）：`?threads=2` 限制物理线程，`?threads=0` 关多线程，`?wasm=0` 关 WASM 分支。

## 和手机版的差别

| | 手机版（APK） | 这里 |
| --- | --- | --- |
| 游戏内容 | 网页版本体 | 同一份文件（除上面那行补丁） |
| 登录页/悬浮窗/推广 | 有（第三方外壳） | 无 |
| 操作 | 触屏 | 鼠标：拖拽放置弹药/目标，拖动蓝色手柄调倾角 |
| 导出/分享 | 安卓分享面板 | 浏览器下载到“下载”文件夹 |
| 应用内购买 | Google Play | 不可用 |
| 返回键、状态栏等原生行为 | 有 | 不适用 |

## 常见问题

**双击后闪一下就没了 / 没有窗口。**
看 `ArmorSandbox-PC\.state\server-err.log`。也可以手动排错：在本文件夹打开命令行，
先 `python server.py` 起服务，再用浏览器打开 <http://127.0.0.1:43110/>。

**提示找不到 Python 3。**
装 Python 并加入 PATH（见上文）。

**窗口黑屏或白屏。**
确认用的是 Edge/Chrome，并在浏览器设置里打开“硬件加速”。远程桌面/虚拟机里可能没有显卡加速。

**端口 43110 被占用。**
服务器会自动往上找空端口，实际端口写在 `.state\port.txt`。

**不想让它写进我的日常浏览器。**
在 `play.ps1` 里给两条 `Start-Process` 加上 `--user-data-dir="<某个空文件夹>"`，就能隔离出独立存档。

**卸载。**
删掉 `ArmorSandbox-PC` 文件夹，注册表里没有写任何东西。

## 重新从 APK 提取（升级用）

把新 APK 放到工作区根目录（本文件夹上一级），然后：

```
python tools\extract.py
python tools\patch_pc.py
```

`site\` 会重建，浏览器存档不受影响。当前 APK：

- 文件：`装甲沙盒模组版_2.6.2.apk`（24,532,031 字节）
- SHA-256：`1E557D538EDBB249D5524F2D0BE42FDB7E40B06C377767EEDABEF8B1DEF02948`

## 已知限制

- 这是**网页版**，不是官方 Steam 版（官方 PC 版还没出）。
- 启动方式是“浏览器应用窗口”，不是独立的 exe；任务栏图标是 Edge/Chrome 的。
- 存档跟着浏览器配置走（见上文）。

## 追加：Longinus 的“穿透刚体”改造（P1 / P2 进展）

目标：做成 EVA 朗基努斯之枪那种“投出去就贯穿一切、自身笔直不变”的投掷物。

已经落地的引擎改动（都在 `site\assets\sim.worker-*.js` 里，改完记得重启窗口）：

1. `Longinus` 材质加 `kinematic` 标记；
2. 该材质的粒子质量设为近乎无限（`invMass = 1e-9`）——接触冲量推不动它、也减不了速；
3. **每帧刚体投影 `Kx()`**：物理步结束后、渲染前，把它的所有粒子按“初始位置 + 速度×时间”重新摆好，
   求解器写回的位移一律丢弃。这一步解决的是“被钢板小尖角推开、像流体一样绕流”的问题——
   根因是 PBD 按质量倒数分配修正量，`1e-9` 对 `0`（边缘固定的钢板）时 100% 的修正都扣在枪身上。

测试证据（`docs\spear-impact.png`、`docs\spear-hole.png`）：把预设的 85 mm 弹体临时设成同一机制后，
它在虎式首上打出一个干净的洞并继续前进，同时目标照常被摧毁——说明“推得动别人、别人推不动它”这一条成立。

还没做的（继续 P2 时补）：

- 不进入 **spall** 碎片列表（用 Longinus 做靶板时仍会飞碎片，目前保留）；
- 不吃 **damage** 的其余分支、极端温度下的熔化/汽化。

已经补上的：

- 该材质的**键永不破**（在 6 处断键入口都加了 `Kb()` 判断：`breakAllBonds` / `Hi` / `crack` / `ha` / `retireFar` / `ventOut`）——
  这一条解决“尖端粒子被渲染成一颗颗”的问题；
- 摩擦设为 **0**（`friction:0`）——解决“穿墙时有的地方摩擦、有的地方不摩擦”的观感问题。

想完全回到原版：`python tools\extract.py` 重新解包，再 `python tools\patch_pc.py`。

## 追加：EVA 系列（材质 / 蓝图 / AT Field）

### 1. 材质：材质列表最底部单独一组 `MOON`

14 项，和原版材料完全分开，不再混进“金属 / 科幻扩展包”里：

![MOON 材质组](docs/palette-moon.png)

| 显示名 | id | 颜色 | 备注 |
| --- | --- | --- | --- |
| EVA-01 Purple Highlight | `eva_purple_light` | `#745F8F` | 紫色高光 |
| EVA-01 Purple Armor | `eva_purple` | `#453759` | 紫色主装甲 |
| EVA-01 Purple Shadow | `eva_purple_dark` | `#352C43` | 紫色暗部 |
| EVA-01 Green Light | `eva_green_light` | `#5EC55F` | 荧光绿高光 |
| EVA-01 Green Trim | `eva_green` | `#3D8A3E` | 绿色描边 |
| EVA-01 Green Shadow | `eva_green_dark` | `#232A25` | 墨绿暗部 |
| EVA-01 Joint Rubber | `eva_black` | `#0A0C0C` | 关节橡胶：摩擦 0.9、阻尼 0.2 |
| EVA-01 Amber | `eva_amber` | `#AD7C3D` | 橙金件 |
| EVA-01 Face Plate | `eva_white` | `#CDCAD0` | 白色面甲（按要求没画进蓝图） |
| EVA-01 Grey Plate / Core / Eye | `eva_grey` / `eva_core` / `eva_eye` | — | 早期备用件 |
| AT Field | `eva_at_field` | 橙 `[255,150,60]` 半透明 | 接电力场，见下 |
| Longinus | `longinus` | 暗红 `[182,22,30]` | 见上一节 |

属性统一调到“硬而脆”，关键是 **`ductility: 0`**（延伸率为零）：杨氏模量 240–250 GPa、
屈服 2.8–3.0 GPa、抗拉 3.2–3.5 GPa、抗压 7–8 GPa。之前手感“像橡皮一样能被拉长”，
就是因为延伸率给到了 0.1，现在拉不动也压不扁。

想再调：改 `tools\add_eva_materials.py` 里的数值，或直接改 `site\assets\*.js` 里对应 id 的那段。

### 2. 蓝图：`designs\eva-01.armorsandbox.json`

- 画布 218 × 640 格，格子 0.0703 m → **15.33 m 宽 × 45.00 m 高**，共 65 194 个格子；
- 45 m 高是按你的朗基努斯之枪（40.56 m）定的，枪比机体略长，符合剧里的比例；
- 底部锚定（`anchoring: base`），掉到地上不会倒；
- 导入：**建造 → 目标 → 文件 → 打开文件**，选这个文件即可（后缀必须是 `.armorsandbox.json`，
  改成 `.json` 就打不开——这是导入器的硬性要求）。

### 3. AT Field：胸口核心那一小块

- 胸口是 **9×9 格 `AT Field`**（约 0.63 m 见方），下方 **7×4 格电池**，两侧红线把力场块接到电池两极；
- 通电后以它为中心展开一个橙色泡，炮弹、爆炸、光束、碎片都停在表面，同时**只挡不推**；
- 半径随电量变化，`fieldBoost` 已经从 14 调到 **7**（覆盖 45 m 机体刚好，之前半屏那么大）；
- **当前是常开的**（`fieldAlwaysOn: true`）。要改成“必须通电才展开”，把该材质里的 `fieldAlwaysOn:!0`
  改成 `!1` 即可，前提是胸口的电池 + 红线确实连成了回路。

