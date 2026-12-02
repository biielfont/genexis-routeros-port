$ErrorActionPreference = "Continue"
$root = "C:\Users\BFR\Documents\GenexisLicenseWorkingNewNew\routeros-port"
$ev = Join-Path $root "evidence"
New-Item -ItemType Directory -Force -Path $ev | Out-Null

netsh trace stop 2>&1 | Out-Null

# --- 1. prueba corta: comprobar que la conversion a pcap funciona ---
$etlTest = Join-Path $ev "trace-test.etl"
$pcapTest = Join-Path $ev "trace-test.pcap"
Remove-Item $etlTest, $pcapTest -ErrorAction SilentlyContinue
netsh trace start capture=yes tracefile=$etlTest maxsize=64 report=no overwrite=yes | Out-Null
Start-Sleep -Seconds 12
netsh trace stop 2>&1 | Out-Null
netsh trace convert input=$etlTest output=$pcapTest dump=yes 2>&1 | Out-Null
if (Test-Path $etlTest) { "TEST_ETL=" + (Get-Item $etlTest).Length } else { "TEST_ETL=missing" }
if (Test-Path $pcapTest) { "TEST_PCAP=" + (Get-Item $pcapTest).Length } else { "TEST_PCAP=missing" }

# --- 2. captura larga: 180 s en todas las interfaces ---
$etl = Join-Path $ev "eth-passive.etl"
$pcap = Join-Path $ev "eth-passive.pcap"
Remove-Item $etl, $pcap -ErrorAction SilentlyContinue
$t0 = Get-Date
netsh trace start capture=yes tracefile=$etl maxsize=256 report=no overwrite=yes | Out-Null
Start-Sleep -Seconds 180
netsh trace stop 2>&1 | Out-Null
$t1 = Get-Date
netsh trace convert input=$etl output=$pcap dump=yes 2>&1 | Out-Null
"START=" + $t0.ToString("yyyy-MM-ddTHH:mm:ss")
"END=" + $t1.ToString("yyyy-MM-ddTHH:mm:ss")
if (Test-Path $etl) { "LONG_ETL=" + (Get-Item $etl).Length } else { "LONG_ETL=missing" }
if (Test-Path $pcap) { "LONG_PCAP=" + (Get-Item $pcap).Length } else { "LONG_PCAP=missing" }
"DONE"
