# --- Зупинка демонстраційного тунелю KAF_PROJECT ------------------------------
# Зупиняє cloudflared, запущений з demo_tools.
# Додатково -StopServer зупиняє й локальний сервер (порт 8000).

param(
	[switch]$StopServer
)

$Cloudflared = Join-Path $PSScriptRoot "cloudflared.exe"

$killed = 0
Get-Process -Name "cloudflared" -ErrorAction SilentlyContinue | ForEach-Object {
	if ($_.Path -eq $Cloudflared) {
		Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
		$killed++
	}
}
if ($killed -gt 0) {
	Write-Host ("Зупинено тунелів: " + $killed) -ForegroundColor Green
} else {
	Write-Host "Активних тунелів не знайдено."
}

if ($StopServer) {
	$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
	if ($conns) {
		$conns | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
		Write-Host "Локальний сервер зупинено." -ForegroundColor Green
	} else {
		Write-Host "Сервер (8000) не запущено."
	}
}
