# Load the cleaned data with mongoimport on Windows.
# Usage:
#   $env:MONGO_URI = "mongodb://127.0.0.1:27017"
#   powershell -File scripts/import.ps1
# or pass -Uri / -Db explicitly. The script also reads MONGO_URI and MONGO_DB
# from .env if the environment variable is not already set.

param(
    [string]$Uri = $env:MONGO_URI,
    [string]$Db = $env:MONGO_DB
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root ".env"

if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$') {
            $key = $Matches[1]
            $value = $Matches[2].Trim().Trim('"').Trim("'")
            if ($key -eq "MONGO_URI" -and -not $Uri) { $Uri = $value }
            if ($key -eq "MONGO_DB" -and -not $Db) { $Db = $value }
            if ($key -eq "MONGO_URI" -and -not $env:MONGO_URI) { $env:MONGO_URI = $value }
        }
    }
}

if (-not $Db) { $Db = "bdma_a2" }
if (-not $Uri) {
    throw "MONGO_URI is not set. Put it in .env or pass -Uri."
}

$orders = Join-Path $root "data\clean\orders.json"
$products = Join-Path $root "data\clean\products.json"

Write-Host "Importing products into $Db ..."
mongoimport --uri $Uri --db $Db --collection products --file $products --jsonArray --drop
if ($LASTEXITCODE -ne 0) { throw "mongoimport failed for products" }

Write-Host "Importing orders into $Db ..."
mongoimport --uri $Uri --db $Db --collection orders --file $orders --jsonArray --drop
if ($LASTEXITCODE -ne 0) { throw "mongoimport failed for orders" }

Write-Host "Done. Verify with:"
Write-Host "  mongosh `"$Uri`" --quiet --eval 'db.getSiblingDB(`"$Db`").orders.countDocuments()'"
