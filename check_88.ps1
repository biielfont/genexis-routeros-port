$ErrorActionPreference = "SilentlyContinue"
$alias = "192.168.88.161"
$iface = "Ethernet"
$added = $false
if (-not (Get-NetIPAddress -IPAddress $alias -ErrorAction SilentlyContinue)) {
    New-NetIPAddress -InterfaceAlias $iface -IPAddress $alias -PrefixLength 24 | Out-Null
    if ($?) { $added = $true }
}
Start-Sleep -Seconds 1
$ping = Test-Connection -ComputerName 192.168.88.1 -Count 2 -Quiet
$http = "sin-http"
$body = ""
try {
    $r = Invoke-WebRequest -Uri "http://192.168.88.1/" -UseBasicParsing -TimeoutSec 5
    $http = [string]$r.StatusCode
    $body = $r.Content.Substring(0, [Math]::Min(200, $r.Content.Length))
} catch {
    $http = $_.Exception.Message
}
$ports = @()
foreach ($p in 80, 8080, 2323) {
    $c = New-Object System.Net.Sockets.TcpClient
    $ok = $c.ConnectAsync("192.168.88.1", $p).Wait(1000)
    if ($ok) { $ports += "$p=abierto" } else { $ports += "$p=cerrado" }
    $c.Close()
}
"alias_agregado=$added ping=$ping http=$http puertos=$($ports -join ' ')"
if ($body) { "body=$body" }
if ($added -and -not $ping) {
    Remove-NetIPAddress -IPAddress $alias -Confirm:$false | Out-Null
    "alias_retirado=si"
} else {
    "alias_retirado=no"
}
