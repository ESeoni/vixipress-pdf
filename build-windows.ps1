$ErrorActionPreference = "Stop"

py -m pip install -r requirements.txt -r requirements-build.txt
py -m unittest discover -s tests -v
py -m PyInstaller --noconfirm --clean pdf-squeezer.spec

$releaseDirectory = "release"
New-Item -ItemType Directory -Force -Path $releaseDirectory | Out-Null
Copy-Item "dist\PDF Squeezer" "$releaseDirectory\PDF Squeezer" -Recurse -Force
Copy-Item "LICENSE" "$releaseDirectory\PDF Squeezer\LICENSE" -Force
Copy-Item "THIRD_PARTY_NOTICES.md" "$releaseDirectory\PDF Squeezer\THIRD_PARTY_NOTICES.md" -Force
Copy-Item "README.md" "$releaseDirectory\PDF Squeezer\README.md" -Force

Compress-Archive `
    -Path "$releaseDirectory\PDF Squeezer" `
    -DestinationPath "$releaseDirectory\PDF-Squeezer-Windows.zip" `
    -Force

if (Test-Path ".git") {
    git archive --format=zip --prefix="pdf-squeezer/" --output="$releaseDirectory\PDF-Squeezer-Source.zip" HEAD
} else {
    Write-Warning "No .git directory found; skipping the source-code zip."
}

$checksumFiles = @("PDF-Squeezer-Windows.zip")
if (Test-Path "$releaseDirectory\PDF-Squeezer-Source.zip") {
    $checksumFiles += "PDF-Squeezer-Source.zip"
}
$checksumLines = foreach ($file in $checksumFiles) {
    $hash = (Get-FileHash "$releaseDirectory\$file" -Algorithm SHA256).Hash.ToLower()
    "$hash  $file"
}
$checksumLines | Set-Content "$releaseDirectory\SHA256SUMS.txt"

Write-Host "Built release\PDF-Squeezer-Windows.zip"
if (Test-Path "$releaseDirectory\PDF-Squeezer-Source.zip") {
    Write-Host "Built release\PDF-Squeezer-Source.zip"
}
