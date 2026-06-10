param(
    [string]$BaseUrl = "http://127.0.0.1:8000"
)

$headers = @{ "x-role" = "FACULTY" }

Write-Host "Seeding demo data into $BaseUrl as FACULTY"

$library = Invoke-RestMethod -Method Post -Uri "$BaseUrl/library/" -Headers $headers -ContentType "application/json" -Body '{"name":"Central Library","address":"1 Policy Avenue"}'
$libraryId = $library.id

$author = Invoke-RestMethod -Method Post -Uri "$BaseUrl/author/" -Headers $headers -ContentType "application/json" -Body '{"name":"Ada Lovelace","email":"ada@example.org"}'
$authorId = $author.author.id

$bookBody = @{
    title = "Delegated Access Control"
    release = "2026-06-01"
    pages = 280
    writtenBy = @($authorId)
    locatedIn = $libraryId
} | ConvertTo-Json
$book = Invoke-RestMethod -Method Post -Uri "$BaseUrl/book/" -Headers $headers -ContentType "application/json" -Body $bookBody

Write-Host "Seeded Library ID: $libraryId"
Write-Host "Seeded Author ID: $authorId"
Write-Host "Seeded Book ID: $($book.book.id)"