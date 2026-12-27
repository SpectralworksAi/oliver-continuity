# Oliver Overlay v2.10 screen capture + Windows built-in OCR.
# Fallback only, when UI Automation gives too little text.
# Screenshots never accumulate: capture, convert to text with OCR
# at capture, delete the image immediately in finally, always.
# No screenshot folder unless Settings save every tenth JPG is ticked.
# Patterns-only handling happens in Oliver.
param([string]$SaveImageDir = "")
$ErrorActionPreference = "Stop"
$tmp = $null
$code = 0
try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
    $bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
    $tmp = [IO.Path]::Combine([IO.Path]::GetTempPath(),
        "oliver-screen-" + [guid]::NewGuid().ToString() + ".png")
    $bmp.Save($tmp, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
} catch {
    Write-Error "BLOCKED: screen capture failed: $_" -ErrorAction Continue
    $code = 4
}
if ($code -eq 0) {
try {
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
    [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
    [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
    function Await($op, $type) {
        $m = [System.WindowsRuntimeSystemExtensions].GetMethods() |
            Where-Object { $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
                $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1" } |
            Select-Object -First 1
        $task = $m.MakeGenericMethod($type).Invoke($null, @($op))
        $task.Wait(-1) | Out-Null
        return $task.Result
    }
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if ($null -eq $engine) {
        Write-Error "BLOCKED: Windows OCR engine missing. Install a Windows OCR language pack in Settings, Time and language. Auto capture stopped, nothing saved." -ErrorAction Continue
        throw "ocr-engine-missing"
    }
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($tmp)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    Write-Output $result.Text
} catch {
    if ($_.Exception.Message -ne "ocr-engine-missing") {
        Write-Error "BLOCKED: Windows OCR failed: $_" -ErrorAction Continue
    }
    $code = 3
}
}
# Default: image deleted immediately, every path. Only every
# tenth capture passes SaveImageDir; then a JPG quality 68 copy
# is kept, medium-low, enough for OCR. Temp PNG always deleted.
if ($tmp -and (Test-Path $tmp)) {
    if ($SaveImageDir) {
        New-Item -ItemType Directory -Force -Path $SaveImageDir | Out-Null
        $name = "screen-" + (Get-Date -Format "yyyyMMdd-HHmmss-fff") + ".jpg"
        $img = [System.Drawing.Image]::FromFile($tmp)
        $codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() |
            Where-Object { $_.MimeType -eq "image/jpeg" } | Select-Object -First 1
        $eps = New-Object System.Drawing.Imaging.EncoderParameters 1
        $eps.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter(
            [System.Drawing.Imaging.Encoder]::Quality, [long]68)
        $img.Save((Join-Path $SaveImageDir $name), $codec, $eps)
        $img.Dispose()
    }
    Remove-Item $tmp -Force
}
exit $code
