param([ValidateSet('full','flash')][string]$Mode='full', [switch]$Offline, [switch]$NoOpen)
$ErrorActionPreference = 'Stop'
$taskEducationRoot = Split-Path -Parent $PSScriptRoot
if ($Offline) { $Mode='flash' } # 旧参数兼容；Flash仍使用云API。
$taskFlash = $Mode -eq 'flash'
$taskPort = if ($env:QINGQI_PORT) { [int]$env:QINGQI_PORT } elseif ($taskFlash) { 18774 } else { 18772 }
$taskUrl = "http://127.0.0.1:$taskPort"
try {
    $taskHealth = Invoke-RestMethod "$taskUrl/api/health" -TimeoutSec 2
    if ($taskHealth.product -eq 'qingqi-education') { if (-not $NoOpen) { Start-Process $taskUrl }; exit 0 }
} catch { }
if (-not (Test-Path -LiteralPath (Join-Path $taskEducationRoot 'web/dist/index.html'))) {
    throw '前端尚未构建，请在仓库根目录运行 pnpm education:build。'
}
$taskPython = $env:QINGQI_PYTHON
if (-not $taskPython) {
    $taskBundledPython = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    if (Test-Path -LiteralPath $taskBundledPython) { $taskPython = $taskBundledPython }
    else { $taskPython = (Get-Command python -ErrorAction Stop).Source }
}
# 凭据由Store解密；缺少Key时先允许打开配置页修复，非交互启动不能卡在Read-Host。
$taskRecordText = & $taskPython (Join-Path $PSScriptRoot 'launch_detached.py') --mode $Mode --port $taskPort
if ($LASTEXITCODE -ne 0) { throw '无法创建本机服务进程。' }
$taskRecord = $taskRecordText | ConvertFrom-Json
for ($taskAttempt = 0; $taskAttempt -lt 45; $taskAttempt++) {
    Start-Sleep -Milliseconds 1000
    try {
        $taskHealth = Invoke-RestMethod "$taskUrl/api/health" -TimeoutSec 2
        if ($taskHealth.product -eq 'qingqi-education') { if (-not $NoOpen) { Start-Process $taskUrl }; exit 0 }
    } catch { }
    if (-not (Get-Process -Id $taskRecord.pid -ErrorAction SilentlyContinue)) { break }
}
throw "服务启动失败。请查看 education/service/runs/launcher-$taskPort.stderr.local.log。"
