$ErrorActionPreference = 'Stop'

try {
    $p = Start-Process -FilePath pytest -ArgumentList $args -PassThru -Wait -NoNewWindow
    $code = $p.ExitCode
    if ($null -eq $code -or '' -eq $code) {
        $code = $LASTEXITCODE
    }
    if ($null -eq $code -or '' -eq $code) {
        $code = 2
    }
    exit $code
}
catch {
    exit 3
}
