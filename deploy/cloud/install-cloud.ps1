# Installations-Assistent fuer den Hyperstead-Cloud-Server unter Windows (Docker Desktop).
# Fragt die Betreiber-Werte ab, schreibt .env im Hauptordner, startet Docker und prueft den Start.
#   powershell -ExecutionPolicy Bypass -File deploy\cloud\install-cloud.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")
$EnvF = ".env"
$Compose = "deploy\cloud\docker-compose.yml"
$Url = "http://127.0.0.1:8800"

function Ask($p, $d) {
  if ($d) { $a = Read-Host "$p [$d]"; if ([string]::IsNullOrWhiteSpace($a)) { return $d } return $a.Trim() }
  $a = Read-Host $p; if ($null -eq $a) { return "" } return $a.Trim()
}
function YesNo($p) { $a = Read-Host "$p [j/N]"; return ($a -match '^(j|ja|y|yes)$') }
function Clean($v) { if ($v -match "[\r\n]") { throw "Ungueltige Eingabe (Zeilenumbruch)." } return $v }

Write-Host "== Hyperstead-Cloud: Installation =="
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "Docker fehlt. Docker Desktop installieren: https://www.docker.com/products/docker-desktop/ (danach starten und neu anmelden)."
  exit 1
}
docker compose version *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "'docker compose' fehlt oder Docker Desktop laeuft nicht. Bitte Docker Desktop starten."; exit 1 }

if (Test-Path $EnvF) {
  Write-Host "Die Datei $EnvF gibt es schon. Sie bleibt unveraendert."
  if (-not (Select-String -Path $EnvF -Pattern '^PCL_SECRET_KEY=.{32,}' -Quiet)) {
    Write-Host "In $EnvF fehlt PCL_SECRET_KEY (mindestens 32 Zeichen). Bitte eintragen oder die Datei loeschen und das Skript neu starten."
    exit 1
  }
} else {
  Write-Host "Ich frage ein paar Werte ab. Alles ausser dem Schluessel ist optional (Eingabetaste = Standard/leer)."
  $bytes = New-Object byte[] 36
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  $Key = ([Convert]::ToBase64String($bytes) -replace '[=+/]', 'x')
  $Tz = Clean (Ask "Zeitzone" "Europe/Berlin")
  $Base = Clean (Ask "Oeffentliche Adresse mit https:// (fuer den Link in der Bestaetigungs-Mail, leer = noch keine)" "")
  $Proxy = 0; if (YesNo "Steht ein Reverse-Proxy (Caddy) oder ein Tunnel (Cloudflare) davor?") { $Proxy = 1 }
  $Bind = ""; if (YesNo "Auch von anderen Geraeten im Heimnetz erreichbar machen (zum Testen mit Handy/Laptop)?") { $Bind = "0.0.0.0" }
  $Code = Clean (Ask "Einladungscode (leer = jeder darf die leere Instanz einrichten)" "")
  $MH = ""; $MP = "587"; $MU = ""; $MPW = ""; $MF = ""
  if (YesNo "Mailkonto fuer die Bestaetigungs-E-Mail eintragen?") {
    $MH = Clean (Ask "Mailserver (SMTP)" "")
    $MP = Clean (Ask "Port" "587")
    $MU = Clean (Ask "Benutzername" "")
    $sec = Read-Host "Passwort (wird nicht angezeigt)" -AsSecureString
    $MPW = Clean ([Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)))
    $MF = Clean (Ask "Absenderadresse" $MU)
  } else {
    Write-Host "Ohne Mailkonto gibt es keine Bestaetigung, dafuer nur 3 Registrierungsversuche je IP und Tag."
  }
  $lines = @(
    "# Betreiber-Werte dieses Servers. Nie ins Repo. Erzeugt von install-cloud.ps1 am $(Get-Date -Format yyyy-MM-dd).",
    "PCL_SECRET_KEY=$Key", "PCL_TZ=$Tz", "TRUST_PROXY=$Proxy", "PCL_BASE_URL=$Base", "PCL_SIGNUP_CODE=$Code",
    "PCL_MAIL_HOST=$MH", "PCL_MAIL_PORT=$MP", "PCL_MAIL_USER=$MU", "PCL_MAIL_PASSWORD=$MPW", "PCL_MAIL_FROM=$MF",
    "PCL_TRIAL_DAYS=30", "PCL_PLAN=", "PCL_PUBLIC_TARGET=", "PCL_PUBLIC_BASE=", "DOCKER_GID=0", "PORTAL_BIND=$Bind", "PCL_INSTANCE_PORT_BASE=$(if ($Bind) { 9100 })", "PORTAL_HOST=", "INSTANCE_DOMAIN=", "ACME_EMAIL="
  )
  [System.IO.File]::WriteAllLines((Join-Path (Get-Location) $EnvF), $lines, (New-Object System.Text.UTF8Encoding($false)))
  Write-Host ""
  Write-Host "WICHTIG: $EnvF enthaelt den Hauptschluessel fuer die API-Keys des Kunden. Bewahre eine Kopie sicher auf"
  Write-Host "(Passwortmanager). Geht er verloren, muss der Kunde seine API-Keys neu eintragen. Alle anderen Daten bleiben."
  Write-Host ""
}

Write-Host "== Bauen und starten (beim ersten Mal einige Minuten) =="
docker compose --env-file .env -f $Compose up -d --build
if ($LASTEXITCODE -ne 0) { Write-Host "Docker meldet einen Fehler."; exit 1 }

Write-Host "== Pruefe den Start =="
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
  try { $r = Invoke-WebRequest -UseBasicParsing -Uri "$Url/static/logo/hyperstead-32.png" -TimeoutSec 3; if ($r.StatusCode -eq 200) { $ok = $true; break } } catch { }
  Start-Sleep -Seconds 2
}
if ($ok) {
  Write-Host "Hyperstead-Portal laeuft: $Url"
  Write-Host "Naechster Schritt: im Browser oeffnen und den Einrichtungsassistenten durchgehen. Den Einrichtungscode zeigt:"
  Write-Host "  docker compose --env-file .env -f $Compose logs hyperstead-portal   (Zeile 'SETUP CODE')"
  Write-Host "Von aussen erreichbar wird es erst mit Caddy oder Tunnel (siehe PDF-Anleitung, Kapitel 3)."
} else {
  Write-Host "Hyperstead antwortet noch nicht. Log ansehen:"
  Write-Host "  docker compose --env-file .env -f $Compose logs --tail 40"
  exit 1
}
