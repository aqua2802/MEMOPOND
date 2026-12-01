# Drop My Info 원클릭 실행 (Windows PowerShell)
#   .\start-demo.ps1            내 자료(app\data)로 실행 + 브라우저 열기
#   .\start-demo.ps1 -Demo      시연용 깨끗한 연못(app\demo-data)을 새로 만들고 샘플 자료를 넣은 뒤 리모컨과 함께 열기
#   .\start-demo.ps1 -Fake      AI 없이(규칙 정리) 실행 — 로그인이 풀렸거나 인터넷이 불안할 때
# 끄기: 이 창에서 Ctrl+C
#   -NoBrowser                 브라우저를 열지 않음(점검용)
#   -DataDir 경로              시연용 폴더를 다른 곳으로(점검용)
#   -NewSample                 저장해 둔 샘플 연못을 버리고 AI로 새로 만들기(처음 한 번은 자동)
param([switch]$Demo, [switch]$Fake, [switch]$NoBrowser, [switch]$NewSample, [int]$Port = 8780, [string]$DataDir = '')

$ErrorActionPreference = 'Stop'
$app = Join-Path $PSScriptRoot 'app'
Set-Location $app

if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "이미 $Port 포트에서 무언가 실행 중이에요. 그 창을 닫거나 -Port 8790 처럼 다른 번호를 주세요." -ForegroundColor Yellow
    exit 1
}
$env:DMI_PORT = "$Port"
if ($Fake) { $env:DMI_AI = 'fake' }
if ($Demo) {
    $env:DMI_DATA = if ($DataDir) { $DataDir } else { Join-Path $app 'demo-data' }
    if (Test-Path $env:DMI_DATA) {   # 시연용 폴더만 새로(내 자료 app\data는 그대로)
        # 먼저 이름을 바꿔 본다: 다른 창의 시연 서버가 쓰고 있으면 여기서 막혀서 아무것도 지우지 않는다
        $old = "$($env:DMI_DATA)-old-$(Get-Date -Format yyyyMMddHHmmss)"
        try { Rename-Item $env:DMI_DATA $old -ErrorAction Stop }
        catch { Write-Host '시연용 연못을 다른 창에서 쓰고 있어요. 그 창을 닫고 다시 실행해 주세요.' -ForegroundColor Yellow; exit 1 }
        Remove-Item -Recurse -Force $old
    }
    $snap = if ($DataDir) { "$DataDir-snapshot" } else { Join-Path $app 'demo-snapshot' }   # 점검용 폴더면 저장본도 따로
    if ($NewSample -and (Test-Path $snap)) { Remove-Item -Recurse -Force $snap }
    $useSnap = Test-Path (Join-Path $snap 'dmi.sqlite3')
    if ($useSnap) { python scripts\demo_snapshot.py restore $snap $env:DMI_DATA }   # 저장해 둔 샘플 연못(날짜는 오늘에 맞춤)
}

$srv = Start-Process python -ArgumentList '-m', 'dmi.main' -NoNewWindow -PassThru
$url = "http://127.0.0.1:$Port"
$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 300
    try { Invoke-RestMethod "$url/api/health" -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { }
}
if (-not $ok) { Write-Host '서버가 켜지지 않았어요. 위 오류를 확인해 주세요.' -ForegroundColor Red; exit 1 }

if ($Demo -and $useSnap) {
    if (-not $NoBrowser) { Start-Process "$url/?demo" }
} elseif ($Demo) {
    Write-Host '처음이라 샘플 자료를 AI로 만드는 중… 연못을 먼저 열어요(알이 부화하는 게 보여요). 다 되면 저장해서 다음부터는 바로 켜져요'
    $seed = Start-Process python -ArgumentList 'scripts\seed_demo.py', $url, '--save-snapshot', $snap -NoNewWindow -PassThru
    for ($i = 0; $i -lt 20; $i++) {   # 샘플 글이 서버에 다 들어갈 때까지만(보통 1초 안) 기다린 뒤 연다
        Start-Sleep -Milliseconds 300
        try { if ((Invoke-RestMethod "$url/api/jobs" -TimeoutSec 2).Count -ge 15) { break } } catch { }
    }
    if (-not $NoBrowser) { Start-Process "$url/?demo" }
} elseif (-not $NoBrowser) {
    Start-Process $url
}
Write-Host "Drop My Info → $url   (끄려면 Ctrl+C)" -ForegroundColor Green
Wait-Process -Id $srv.Id
