# 批量上传文件到 GitHub 仓库
$repo = "v479555619/xinglian-website-manager"
$token = $env:GITHUB_TOKEN  # 需要设置环境变量或使用 PAT

if (-not $token) {
    Write-Host "错误: 请设置 GITHUB_TOKEN 环境变量"
    Write-Host "或修改脚本中的 `$token 变量为你的 Personal Access Token"
    exit 1
}

$headers = @{
    "Authorization" = "token $token"
    "Accept" = "application/vnd.github.v3+json"
}

$files = Get-ChildItem -File | Where-Object { $_.Name -notin @('.gitignore', 'data.db', 'service_guard.log', '__pycache__') }

foreach ($file in $files) {
    $content = [Convert]::ToBase64String([System.IO.File]::ReadAllBytes($file.FullName))
    $url = "https://api.github.com/repos/$repo/contents/$($file.Name)"
    
    try {
        $body = @{
            message = "Add $($file.Name)"
            content = $content
        } | ConvertTo-Json
        
        Invoke-RestMethod -Uri $url -Method PUT -Headers $headers -Body $body
        Write-Host "✓ 已上传: $($file.Name)"
    } catch {
        Write-Host "✗ 失败: $($file.Name) - $($_.Exception.Message)"
    }
}

Write-Host "`n所有文件上传完成!"
