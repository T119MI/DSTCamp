#requires -Version 5.1
$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Windows.Forms

$usbRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$targetDir = Join-Path $usbRoot "DSTCamp"
$targetExe = Join-Path $targetDir "DSTCamp.exe"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$workDir = Join-Path $usbRoot (".dstcamp-update-" + [guid]::NewGuid().ToString("N"))
$backupDir = Join-Path (Join-Path $usbRoot "Backups") ("DSTCamp-" + $stamp)
$nl = [Environment]::NewLine

function Show-Message([string]$message, [string]$title, [System.Windows.Forms.MessageBoxButtons]$buttons, [System.Windows.Forms.MessageBoxIcon]$icon) {
    return [System.Windows.Forms.MessageBox]::Show($message, $title, $buttons, $icon)
}

try {
    if (!(Test-Path $targetDir -PathType Container)) {
        throw ("找不到 U 盘内的 DSTCamp 文件夹：" + $targetDir + $nl + "请先把便携版解压到 U 盘根目录。")
    }

    if (Get-Process -Name "DSTCamp" -ErrorAction SilentlyContinue) {
        throw "请先完全退出 DSTCamp，再运行更新工具。当前程序仍在运行。"
    }

    $dialog = New-Object System.Windows.Forms.OpenFileDialog
    $dialog.Title = "选择 DSTCamp 官方新版 EXE 或 ZIP"
    $dialog.Filter = "DSTCamp 更新包 (*.exe;*.zip)|*.exe;*.zip|可执行文件 (*.exe)|*.exe|压缩包 (*.zip)|*.zip|所有文件 (*.*)|*.*"
    $dialog.Multiselect = $false
    if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 0 }
    $inputFile = $dialog.FileName

    New-Item -ItemType Directory -Path $workDir -Force | Out-Null
    $newExe = $null

    if ([IO.Path]::GetExtension($inputFile).ToLowerInvariant() -eq ".exe") {
        $newExe = Join-Path $workDir "DSTCamp.exe"
        Copy-Item -LiteralPath $inputFile -Destination $newExe
    } else {
        Expand-Archive -LiteralPath $inputFile -DestinationPath (Join-Path $workDir "unpacked") -Force
        $candidates = @(Get-ChildItem -LiteralPath (Join-Path $workDir "unpacked") -Filter "DSTCamp.exe" -File -Recurse)
        if ($candidates.Count -eq 0) {
            throw "压缩包里没有找到 DSTCamp.exe。没有修改 U 盘上的程序和数据。"
        }
        $preferred = $candidates | Where-Object { $_.Directory.Name -eq "DSTCamp" } | Select-Object -First 1
        if ($preferred) { $newExe = $preferred.FullName } else { $newExe = $candidates[0].FullName }
    }

    if (!(Test-Path $newExe -PathType Leaf) -or (Get-Item -LiteralPath $newExe).Length -lt 1MB) {
        throw "新版 DSTCamp.exe 不存在或文件大小异常。没有修改现有程序。"
    }

    New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
    Copy-Item -LiteralPath $targetDir -Destination $backupDir -Recurse -Force

    if (!(Test-Path $targetExe)) {
        Copy-Item -LiteralPath $newExe -Destination $targetExe
    } else {
        $message = "发现旧版程序：" + $nl + $targetExe + $nl + $nl +
                   "是：覆盖旧文件" + $nl +
                   "否：保留旧文件并重命名为 .old-" + $stamp + $nl +
                   "取消：停止更新"
        $choice = Show-Message $message "DSTCamp 便携版更新" ([System.Windows.Forms.MessageBoxButtons]::YesNoCancel) ([System.Windows.Forms.MessageBoxIcon]::Question)
        if ($choice -eq [System.Windows.Forms.DialogResult]::Cancel) {
            throw "你取消了更新。旧程序和 Data 数据均未更改。"
        }
        if ($choice -eq [System.Windows.Forms.DialogResult]::No) {
            $renamed = "$targetExe.old-$stamp"
            Move-Item -LiteralPath $targetExe -Destination $renamed
            Copy-Item -LiteralPath $newExe -Destination $targetExe
        } elseif ($choice -eq [System.Windows.Forms.DialogResult]::Yes) {
            Copy-Item -LiteralPath $newExe -Destination $targetExe -Force
        }
    }

    $done = "更新处理完成。" + $nl + $nl + "程序位置：" + $targetExe + $nl +
            "备份位置：" + $backupDir + $nl + $nl +
            "Data 文件夹没有被覆盖或删除。"
    Show-Message $done "DSTCamp 便携版更新" ([System.Windows.Forms.MessageBoxButtons]::OK) ([System.Windows.Forms.MessageBoxIcon]::Information) | Out-Null
} catch {
    Show-Message ($_.Exception.Message) "DSTCamp 更新未完成" ([System.Windows.Forms.MessageBoxButtons]::OK) ([System.Windows.Forms.MessageBoxIcon]::Error) | Out-Null
} finally {
    if (Test-Path $workDir) {
        Remove-Item -LiteralPath $workDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
