param([string]$BaseUrl = 'http://127.0.0.1:8000')
$Headers = @{ 'X-Role' = 'FACULTY' }
Invoke-RestMethod -Method Post -Uri "$BaseUrl/library/" -Headers $Headers -ContentType 'application/json' -Body '{"name":"Central Library","address":"1 Main Street"}' | Out-Null
Invoke-RestMethod -Method Post -Uri "$BaseUrl/library/" -Headers $Headers -ContentType 'application/json' -Body '{"name":"Science Library","address":"42 Knowledge Ave"}' | Out-Null
Invoke-RestMethod -Method Post -Uri "$BaseUrl/author/" -Headers $Headers -ContentType 'application/json' -Body '{"name":"Ada Lovelace","email":"ada@example.org"}' | Out-Null
Write-Host 'Sample libraries and one author inserted.'
