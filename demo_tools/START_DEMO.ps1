# --- Запуск демонстрації KAF_PROJECT -----------------------------------------
# Перевіряє Ollama і локальний сервер, за потреби запускає їх,
# піднімає публічний тунель Cloudflare і друкує URL для демонстрації.
#
# Використання:
#   START_DEMO.ps1                 -> сайт назовні (http://127.0.0.1:8000)
#   START_DEMO.ps1 -TunnelPort 11434 -> назовні лише Ollama (для Render)
#   START_DEMO.ps1 -NoTunnel       -> тільки локальний запуск без тунелю
# Зупинка тунелю: STOP_DEMO.ps1

param(
	[switch]$NoTunnel,
	[int]$TunnelPort = 8000
)

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Cloudflared = Join-Path $PSScriptRoot "cloudflared.exe"

function Write-Step([string]$Text) {
	Write-Host ""
	Write-Host ("=== " + $Text) -ForegroundColor Cyan
}

function Test-Port([int]$Port) {
	return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Wait-Http([string]$Url, [int]$Seconds) {
	for ($i = 0; $i -lt $Seconds; $i++) {
		$code = curl.exe -s -o NUL -w "%{http_code}" --max-time 3 $Url
		if ($code -eq "200") { return $true }
		Start-Sleep -Seconds 1
	}
	return $false
}

Write-Host "--- KAF_PROJECT: демонстраційний запуск ---" -ForegroundColor Green

# --- Ollama ---
Write-Step "Ollama (порт 11434)"
if (Test-Port 11434) {
	Write-Host "вже працює"
} else {
	Write-Host "запускаю ollama serve..."
	Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
	if (-not (Wait-Http "http://127.0.0.1:11434/api/tags" 40)) {
		Write-Host "ПОМИЛКА: Ollama не запустилася. Встановіть Ollama та спробуйте ще раз." -ForegroundColor Red
		exit 1
	}
}
$tags = curl.exe -s --max-time 10 http://127.0.0.1:11434/api/tags | ConvertFrom-Json
$modelNames = @($tags.models | ForEach-Object { $_.name })
if ($modelNames -contains "qwen3.5:4b") {
	Write-Host "модель qwen3.5:4b на місці"
} else {
	Write-Host ("УВАГА: моделі qwen3.5:4b немає. Наявні: " + ($modelNames -join ", ")) -ForegroundColor Yellow
}

# --- Локальний сервер ---
Write-Step "Локальний сайт (порт 8000)"
if (Test-Port 8000) {
	Write-Host "вже працює"
} else {
	Write-Host "запускаю uvicorn..."
	Start-Process -FilePath $VenvPython `
		-ArgumentList "-X", "utf8", "-m", "uvicorn", "app.main:app", "--port", "8000" `
		-WorkingDirectory $ProjectRoot -WindowStyle Hidden
	if (-not (Wait-Http "http://127.0.0.1:8000/health" 60)) {
		Write-Host "ПОМИЛКА: сервер не відповів за 60 с." -ForegroundColor Red
		exit 1
	}
}
$health = curl.exe -s --max-time 10 http://127.0.0.1:8000/health | ConvertFrom-Json
$ollamaOk = $health.checks.ollama.reachable
Write-Host ("health: " + $health.status + "; Ollama видима: " + $ollamaOk)
if (-not $ollamaOk) {
	Write-Host "УВАГА: асистент працюватиме в резервному режимі (перевірте Ollama)." -ForegroundColor Yellow
}

# --- Публічний тунель ---
$publicUrl = $null
if (-not $NoTunnel) {
	Write-Step "Публічний тунель Cloudflare (порт $TunnelPort)"
	if (-not (Test-Path $Cloudflared)) {
		Write-Host "cloudflared.exe не знайдено в demo_tools." -ForegroundColor Red
		exit 1
	}
	$log = Join-Path $PSScriptRoot "tunnel_$TunnelPort.log"
	$errLog = Join-Path $PSScriptRoot "tunnel_$TunnelPort.err.log"

	$proc = Start-Process -FilePath $Cloudflared `
		-ArgumentList "tunnel", "--url", "http://127.0.0.1:$TunnelPort" `
		-RedirectStandardOutput $log -RedirectStandardError $errLog `
		-WindowStyle Hidden -PassThru

	$pattern = "https://[a-z0-9\-]+\.trycloudflare\.com"
	for ($i = 0; $i -lt 90; $i++) {
		foreach ($file in @($log, $errLog)) {
			if (Test-Path $file) {
				$content = Get-Content $file -Raw -ErrorAction SilentlyContinue
				if ($content -match $pattern) {
					$publicUrl = $Matches[0]
					break
				}
			}
		}
		if ($publicUrl) { break }
		if ($proc.HasExited) { break }
		Start-Sleep -Seconds 1
	}
	if ($publicUrl) {
		Write-Host ("Публічний URL: " + $publicUrl) -ForegroundColor Green
	} else {
		Write-Host "Не вдалося отримати URL тунелю. Перевірте tunnel_*.err.log" -ForegroundColor Red
	}
}

# --- Підсумок ---
Write-Host ""
Write-Host "--- Готово до демонстрації ---" -ForegroundColor Green
Write-Host ("Локально:      http://127.0.0.1:8000")
if ($publicUrl) {
	if ($TunnelPort -eq 8000) {
		Write-Host ("Публічно:      " + $publicUrl)
	} else {
		Write-Host ("Ollama назовні: " + $publicUrl)
		Write-Host "Для Render задайте змінну OLLAMA_URL = цей URL у панелі Render."
	}
}
Write-Host "Зупинити тунель: STOP_DEMO.ps1"
Write-Host ""
