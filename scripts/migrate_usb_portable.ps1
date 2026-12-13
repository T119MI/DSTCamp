#requires -Version 5.1
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms

$usbRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$dataRoot = Join-Path $usbRoot "Data"
$targets = @(
    @{
        Name = "DSTCamp 设置与运行数据"
        DefaultSource = (Join-Path $env:APPDATA "DSTCamp")
        Target = (Join-Path $dataRoot "DSTCamp")
    },
    @{
        Name = "饥荒本地与服务器存档（Klei）"
        DefaultSource = (Join-Path ([Environment]::GetFolderPath("MyDocuments")) "Klei\DoNotStarveTogether")
        Target = (Join-Path $dataRoot "Klei\DoNotStarveTogether")
    }
)
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupRoot = Join-Path $usbRoot "Backups"
$logPath = Join-Path $usbRoot ("迁移记录-" + $stamp + ".txt")
$report = New-Object System.Collections.Generic.List[string]

function Show-Info([string]$message, [string]$title = "DSTCamp U盘迁移") {
    [System.Windows.Forms.MessageBox]::Show($message, $title, [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Information) | Out-Null
}
function Select-Folder([string]$description, [string]$initial) {
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = $description
    $dialog.ShowNewFolderButton = $false
    if (Test-Path -LiteralPath $initial -PathType Container) { $dialog.SelectedPath = $initial }
    if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $dialog.SelectedPath }
    return $null
}

try {
    New-Item -ItemType Directory -Force -Path $dataRoot | Out-Null
    foreach ($item in $targets) {
        $source = $item.DefaultSource
        if (!(Test-Path -LiteralPath $source -PathType Container)) {
            $source = Select-Folder ("没有自动找到「" + $item.Name + "」。请选择原电脑上的对应文件夹；取消则跳过。") (Split-Path -Parent $item.DefaultSource)
        }
        if (!$source) {
            $report.Add("跳过：" + $item.Name)
            continue
        }
        if (!(Test-Path -LiteralPath $source -PathType Container)) {
            throw ("所选源文件夹不存在：" + $source)
        }
        $sourceFull = [IO.Path]::GetFullPath($source).TrimEnd('\')
        $targetFull = [IO.Path]::GetFullPath($item.Target).TrimEnd('\')
        if ($sourceFull.Equals($targetFull, [StringComparison]::OrdinalIgnoreCase) -or
            $targetFull.StartsWith($sourceFull + "\", [StringComparison]::OrdinalIgnoreCase) -or
            $sourceFull.StartsWith($targetFull + "\", [StringComparison]::OrdinalIgnoreCase)) {
            throw ("源目录与目标目录重叠，已停止以防止误复制：" + $sourceFull)
        }

        $mode = "merge"
        if (Test-Path -LiteralPath $targetFull -PathType Container) {
            $choice = [System.Windows.Forms.MessageBox]::Show(
                ("U盘目标目录已存在：" + [Environment]::NewLine + $targetFull + [Environment]::NewLine + [Environment]::NewLine +
                 "是：先备份U盘目标目录，再用电脑源目录完整替换" + [Environment]::NewLine +
                 "否：保留U盘已有文件，只补充缺失文件（不覆盖）" + [Environment]::NewLine +
                 "取消：跳过这一项"),
                "目标目录已存在 - " + $item.Name,
                [System.Windows.Forms.MessageBoxButtons]::YesNoCancel,
                [System.Windows.Forms.MessageBoxIcon]::Question
            )
            if ($choice -eq [System.Windows.Forms.DialogResult]::Cancel) {
                $report.Add("跳过：" + $item.Name)
                continue
            }
            if ($choice -eq [System.Windows.Forms.DialogResult]::Yes) {
                New-Item -ItemType Directory -Force -Path $backupRoot | Out-Null
                $backup = Join-Path $backupRoot ((Split-Path -Leaf $targetFull) + "-" + $stamp)
                Move-Item -LiteralPath $targetFull -Destination $backup
                $mode = "replace"
                $report.Add("目标旧数据已备份：" + $backup)
            }
        }

        New-Item -ItemType Directory -Force -Path $targetFull | Out-Null
        if ($mode -eq "merge") {
            # /XC /XN /XO: 只补缺失文件，绝不覆盖U盘已有文件。
            & robocopy $sourceFull $targetFull /E /COPY:DAT /DCOPY:DAT /R:2 /W:1 /XJ /XC /XN /XO /NFL /NDL /NP
        } else {
            & robocopy $sourceFull $targetFull /E /COPY:DAT /DCOPY:DAT /R:2 /W:1 /XJ /NFL /NDL /NP
        }
        $code = $LASTEXITCODE
        if ($code -ge 8) { throw ("复制失败，Robocopy退出码 " + $code + "；源数据仍保留在原电脑：" + $sourceFull) }
        $report.Add(("完成：" + $item.Name + "；来源：" + $sourceFull + "；目标：" + $targetFull + "；模式：" + $mode))
    }

    $report | Set-Content -LiteralPath $logPath -Encoding UTF8
    Show-Info (($report -join [Environment]::NewLine) + [Environment]::NewLine + [Environment]::NewLine +
        "迁移记录：" + $logPath + [Environment]::NewLine +
        "原电脑的数据没有删除。确认U盘版能正常读取存档前，不要手动删除原数据。")
} catch {
    $report.Add("错误：" + $_.Exception.Message)
    $report | Set-Content -LiteralPath $logPath -Encoding UTF8
    [System.Windows.Forms.MessageBox]::Show($_.Exception.Message + [Environment]::NewLine + "原电脑源数据不会被删除。", "迁移未完成", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error) | Out-Null
}
