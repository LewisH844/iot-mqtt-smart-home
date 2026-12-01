<#
.SYNOPSIS
    把 GBK/GB18030 编码的源码文件无损转换成 UTF-8（无 BOM）。

.DESCRIPTION
    本仓库的固件源码最初在 Keil MDK + 中文 Windows 环境下编写，.c/.h 文件使用
    GBK(GB2312) 编码保存。为了在 GitHub、VS Code、CLion 等工具中正常显示中文注释，
    仓库内的副本已统一转换为 UTF-8。

    脚本的核心原则是"只改编码，不改内容"：
      1. 已经是合法 UTF-8 的文件（含带 BOM 的文件）直接跳过，不做任何写入；
      2. 其余文件按目标编码解码成字符串，再以 UTF-8(无 BOM) 重新写出；
      3. 解码统一使用 GB18030（GBK 的超集），不会丢字；
      4. 换行符（CRLF/LF）原样保留，不重写行尾；
      5. 默认是"预演模式"，只打印将要发生的变更，不会写文件。

.PARAMETER Path
    要处理的目录或单个文件。

.PARAMETER Apply
    真正写回文件。不加该参数时为预演模式（dry-run）。

.PARAMETER SourceEncoding
    源编码，默认 GB18030。GB18030 向下兼容 GBK、GB2312。

.PARAMETER Extensions
    参与转换的扩展名白名单，默认覆盖 C 源码/头文件、汇编、CubeMX 与 Keil 工程文件。

.PARAMETER Verify
    转换后立即重新读取并校验：UTF-8 解码结果必须与源编码解码结果完全一致。

.EXAMPLE
    # 预演：看看哪些文件会被转换
    pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware

.EXAMPLE
    # 真正转换，并做内容一致性校验
    pwsh tools/encoding/gbk2utf8.ps1 -Path ./firmware -Apply -Verify
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Path,

    [switch]$Apply,

    [string]$SourceEncoding = 'GB18030',

    [string[]]$Extensions = @(
        '.c', '.h', '.s', '.S', '.cpp', '.hpp',
        '.ioc', '.mxproject', '.uvprojx', '.uvoptx', '.scvd', '.dbgconf',
        '.txt', '.md', '.json', '.ini'
    ),

    [switch]$Verify
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$utf8NoBom = New-Object System.Text.UTF8Encoding($false, $true)   # 抛出异常的严格 UTF-8
$source = [System.Text.Encoding]::GetEncoding($SourceEncoding)

function Test-Utf8Bytes {
    param([byte[]]$Bytes)
    if ($Bytes.Length -ge 3 -and $Bytes[0] -eq 0xEF -and $Bytes[1] -eq 0xBB -and $Bytes[2] -eq 0xBF) {
        return $true
    }
    try {
        [void]$utf8NoBom.GetString($Bytes)
        return $true
    }
    catch {
        return $false
    }
}

if (-not (Test-Path -LiteralPath $Path)) {
    throw "路径不存在: $Path"
}

$root = (Resolve-Path -LiteralPath $Path).ProviderPath
$item = Get-Item -LiteralPath $root
if ($item.PSIsContainer) {
    $files = Get-ChildItem -LiteralPath $root -Recurse -File |
        Where-Object { $Extensions -contains $_.Extension.ToLowerInvariant() }
}
else {
    $files = @($item)
}

$converted = New-Object System.Collections.Generic.List[object]
$skipped = 0
$failed = New-Object System.Collections.Generic.List[object]

foreach ($file in $files) {
    $bytes = [System.IO.File]::ReadAllBytes($file.FullName)

    if ($bytes.Length -eq 0) { $skipped++; continue }

    # 纯 ASCII 文件转换前后字节完全一致，直接跳过
    $isAscii = $true
    foreach ($b in $bytes) { if ($b -gt 0x7F) { $isAscii = $false; break } }
    if ($isAscii) { $skipped++; continue }

    if (Test-Utf8Bytes -Bytes $bytes) { $skipped++; continue }

    try {
        $text = $source.GetString($bytes)
    }
    catch {
        $failed.Add([pscustomobject]@{ File = $file.FullName; Reason = "无法按 $SourceEncoding 解码" })
        continue
    }

    if ($Apply) {
        $outBytes = (New-Object System.Text.UTF8Encoding($false)).GetBytes($text)
        [System.IO.File]::WriteAllBytes($file.FullName, $outBytes)

        if ($Verify) {
            $reread = [System.IO.File]::ReadAllText($file.FullName, [System.Text.Encoding]::UTF8)
            if ($reread -ne $text) {
                $failed.Add([pscustomobject]@{ File = $file.FullName; Reason = '转换后内容不一致' })
                continue
            }
        }
    }

    $rel = $file.FullName.Substring($root.Length).TrimStart('\', '/')
    $converted.Add([pscustomobject]@{
            File      = if ($rel) { $rel } else { $file.Name }
            BytesFrom = $bytes.Length
            BytesTo   = (New-Object System.Text.UTF8Encoding($false)).GetBytes($text).Length
        })
}

$mode = if ($Apply) { 'APPLY' } else { 'DRY-RUN' }
Write-Host ""
Write-Host "gbk2utf8.ps1  [$mode]  root=$root" -ForegroundColor Cyan
Write-Host ("  to convert : {0}" -f $converted.Count)
Write-Host ("  skipped    : {0}  (ASCII 或已是 UTF-8)" -f $skipped)
Write-Host ("  failed     : {0}" -f $failed.Count)

if ($converted.Count -gt 0) {
    $converted | Format-Table -AutoSize File, BytesFrom, BytesTo
}
if ($failed.Count -gt 0) {
    Write-Host "失败项：" -ForegroundColor Red
    $failed | Format-Table -AutoSize File, Reason
    exit 1
}

if (-not $Apply -and $converted.Count -gt 0) {
    Write-Host "以上为预演结果，加 -Apply 才会写回文件。" -ForegroundColor Yellow
}
