$ErrorActionPreference = "Stop"
$baseUrl = "http://localhost:8080"

Write-Host "1. Creating a unique demo user..."
$username = "demo_$([guid]::NewGuid().ToString('N').Substring(0, 8))"
$userBody = @{
    username = $username
    email = "$username@example.com"
} | ConvertTo-Json
$user = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/users" -ContentType "application/json" -Body $userBody
$user | Format-List

Write-Host "2. Getting the skin catalog..."
$skins = Invoke-RestMethod -Uri "$baseUrl/api/skins"
$skins | Format-Table

Write-Host "3. Getting the available cases..."
Invoke-RestMethod -Uri "$baseUrl/api/cases" | Format-List

Write-Host "4. Opening the 1000 RUB demo case..."
$caseBody = @{ user_id = $user.id } | ConvertTo-Json
$opening = Invoke-RestMethod -Method Post -Uri "$baseUrl/api/cases/1/open" -ContentType "application/json" -Body $caseBody
$opening | Format-List

Write-Host "5. Reading the user's inventory..."
$inventory = Invoke-RestMethod -Uri "$baseUrl/api/inventory/$($user.id)"
$inventory | Format-Table

Write-Host "6. Reading the case opening history..."
$history = Invoke-RestMethod -Uri "$baseUrl/api/cases/1/history/$($user.id)"
$history | Format-Table

Write-Host "7. Checking all services..."
Invoke-RestMethod -Uri "$baseUrl/api/system" | Format-List

Write-Host "Save this user ID for the persistence test: $($user.id)"
