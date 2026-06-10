param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

Write-Host "Checking generated policy endpoints at $BaseUrl"

Write-Host "`nGET /agent-policies/"
Invoke-RestMethod -Method Get -Uri "$BaseUrl/agent-policies/" | ConvertTo-Json -Depth 10

Write-Host "`nPOST /agent-policies/evaluate/ : allowed borrow request"
$allowedBody = @{
    user_role = "FACULTY"
    agent_id = "agent_library"
    resource = "borrow_action"
    permission = "CREATE"
    delegation_approved = $true
    autonomous_mode = $false
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$BaseUrl/agent-policies/evaluate/" -ContentType "application/json" -Body $allowedBody | ConvertTo-Json -Depth 10

Write-Host "`nPOST /agent-policies/evaluate/ : denied borrow request without delegation approval"
$deniedBody = @{
    user_role = "FACULTY"
    agent_id = "agent_library"
    resource = "borrow_action"
    permission = "CREATE"
    delegation_approved = $false
    autonomous_mode = $false
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$BaseUrl/agent-policies/evaluate/" -ContentType "application/json" -Body $deniedBody | ConvertTo-Json -Depth 10