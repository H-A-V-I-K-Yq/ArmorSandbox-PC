# 装甲沙盒 · 最简启动器
#   1. 在本机 127.0.0.1 上起一个静态服务器（若已在跑就直接复用）
#   2. 用 Edge/Chrome 的“应用窗口”打开游戏（用你平时的浏览器配置，最容易成功）
#   3. 脚本立刻结束，服务器留在后台（空闲一小时自动退出）
#
# 想手动停服务器：双击“停止服务器.cmd”。

$ErrorActionPreference = 'Stop'

$root      = Split-Path -Parent $MyInvocation.MyCommand.Path
$stateDir  = Join-Path $root '.state'
$portFile  = Join-Path $stateDir 'port.txt'
$pidFile   = Join-Path $stateDir 'server.pid'
$startPort = 43110
New-Item -ItemType Directory -Force -Path $stateDir | Out-Null

function Fail([string]$message) {
    Write-Host ''
    Write-Host '  启动失败：' -ForegroundColor Red
    Write-Host "  $message" -ForegroundColor Red
    Write-Host ''
    Write-Host '  也可以手动打开 http://127.0.0.1:43110/ 试试（先用一条命令起服务器）：' -ForegroundColor DarkGray
    Write-Host '      python server.py' -ForegroundColor DarkGray
    Read-Host '  按 Enter 关闭'
    exit 1
}

# ---------- 找 Python 3 ----------
$pythonExe = $null
$pythonArgs = @()
foreach ($cand in @(@{ Exe = 'python'; Args = @() }, @{ Exe = 'py'; Args = @('-3') }, @{ Exe = 'python3'; Args = @() })) {
    $cmd = Get-Command $cand.Exe -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    try {
        $ver = & $cmd.Source @($cand.Args) -c "import sys;print(sys.version_info[0])" 2>$null
        if ("$ver" -match '3') {
            $pythonExe = $cmd.Source
            $pythonArgs = $cand.Args
            break
        }
    } catch { }
}
if (-not $pythonExe) {
    Fail "没找到 Python 3。`n  请先安装 https://www.python.org/downloads/ ，安装时勾选 Add python.exe to PATH。"
}

# ---------- 复用或启动服务器 ----------
function Test-Server([int]$p) {
    try {
        $req = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$p/index.html")
        $req.Method = 'HEAD'
        $req.Timeout = 2000
        $resp = $req.GetResponse()
        $code = [int]$resp.StatusCode
        $resp.Close()
        return ($code -eq 200)
    } catch { return $false }
}

$port = $null
if ((Test-Path $portFile) -and -not $env:ARMOR_FORCE_RESTART) {
    $saved = (Get-Content $portFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($saved -match '^\d+$' -and (Test-Server ([int]$saved))) { $port = [int]$saved }
}

if (-not $port) {
    $outLog = Join-Path $stateDir 'server-out.log'
    $errLog = Join-Path $stateDir 'server-err.log'
    Remove-Item $outLog, $errLog -ErrorAction SilentlyContinue

    $serverScript = Join-Path $root 'server.py'
    $argList = @($pythonArgs) + @(
        ('"' + $serverScript + '"'),
        '--root', ('"' + $root + '"'),
        '--start-port', "$startPort",
        '--idle-timeout', '3600'
    )

    $proc = Start-Process -FilePath $pythonExe -ArgumentList $argList -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog
    $proc.Id | Set-Content -Path $pidFile -Encoding ascii

    $deadline = (Get-Date).AddSeconds(25)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 250
        if (Test-Path $outLog) {
            $line = Get-Content $outLog -ErrorAction SilentlyContinue |
                Where-Object { $_ -like 'LISTENING *' } | Select-Object -First 1
            if ($line -and $line -match 'http://127\.0\.0\.1:(\d+)/') { $port = [int]$Matches[1]; break }
        }
        if ($proc.HasExited) { break }
    }
    if (-not $port) {
        $detail = ''
        if (Test-Path $errLog) { $detail = (Get-Content $errLog -Raw -ErrorAction SilentlyContinue) }
        Fail "本机服务器没起来。`n  $detail"
    }
    $port | Set-Content -Path $portFile -Encoding ascii
}

$url = "http://127.0.0.1:$port/"

# ---------- 打开游戏窗口 ----------
$browser = $null
foreach ($p in @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
        "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe")) {
    if (Test-Path $p) { $browser = $p; break }
}

if ($browser) {
    Start-Process -FilePath $browser -ArgumentList @(
        "--app=$url",
        '--window-size=1440,900',
        '--no-first-run',
        '--autoplay-policy=no-user-gesture-required'
    ) | Out-Null
    Write-Host "  游戏窗口已打开：$url" -ForegroundColor Green
} else {
    Start-Process $url | Out-Null
    Write-Host "  没找到 Edge/Chrome，已用默认浏览器打开：$url" -ForegroundColor Yellow
}
Write-Host '  服务器在后台运行，关掉游戏窗口即可；空闲一小时会自动退出。' -ForegroundColor DarkGray
Start-Sleep -Milliseconds 600
