param(
    [Parameter(Mandatory=$true)][string]$InputFile,
    [Parameter(Mandatory=$true)][string]$OutputFile,
    [int]$Width = 1280,
    [int]$Height = 800
)

$edge = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
if (-not (Test-Path $edge)) {
    Write-Error "未找到 Edge: $edge"
    exit 1
}

$src = (Resolve-Path $InputFile).Path
$uri = "file:///" + ($src -replace '\\','/')
$out = [System.IO.Path]::GetFullPath($OutputFile)

& $edge --headless --disable-gpu --no-sandbox `
    "--screenshot=$out" `
    "--window-size=$Width,$Height" `
    $uri 2>$null | Out-Null

Start-Sleep -Seconds 2

if (Test-Path $out) {
    Write-Output "截图成功 -> $out"
    exit 0
} else {
    Write-Output "截图失败 -> $out"
    exit 1
}
