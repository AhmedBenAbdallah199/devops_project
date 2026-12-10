# Run the three predefined headless Locust profiles from the project root.
$ErrorActionPreference = "Stop"

$projectRoot = $PSScriptRoot
$locustFile = Join-Path $projectRoot "locust\locustfile.py"
$resultsDirectory = Join-Path $projectRoot "reports\results"
$locustExecutable = Join-Path $projectRoot ".venv\Scripts\locust.exe"

# Fall back to a Locust executable available on PATH if the project venv is absent.
if (-not (Test-Path -LiteralPath $locustExecutable -PathType Leaf)) {
    $locustCommand = Get-Command "locust" -ErrorAction SilentlyContinue
    if ($null -eq $locustCommand) {
        throw "Locust was not found in .venv or on PATH. Install it in the project environment first."
    }
    $locustExecutable = $locustCommand.Source
}

if (-not (Test-Path -LiteralPath $locustFile -PathType Leaf)) {
    throw "Locust scenario file not found: $locustFile"
}

# Create the output folder if it is missing, and timestamp this set of reports.
New-Item -ItemType Directory -Path $resultsDirectory -Force | Out-Null
$runTimestamp = Get-Date -Format "yyyyMMdd_HHmmss"

# Each profile runs to completion before the next one starts.
$experiments = @(
    [PSCustomObject]@{ Name = "light"; Users = 10; SpawnRate = 2; Duration = "2m" }
    [PSCustomObject]@{ Name = "medium"; Users = 50; SpawnRate = 5; Duration = "2m" }
    [PSCustomObject]@{ Name = "heavy"; Users = 100; SpawnRate = 10; Duration = "2m" }
)

$failedExperiments = @()

foreach ($experiment in $experiments) {
    # Give every profile and every script run its own CSV and HTML filenames.
    $filePrefix = "{0}_{1}users_{2}" -f $experiment.Name, $experiment.Users, $runTimestamp
    $csvPrefix = Join-Path $resultsDirectory $filePrefix
    $htmlReport = Join-Path $resultsDirectory "$filePrefix.html"
    $statsCsv = "${csvPrefix}_stats.csv"

    Write-Host ""
    Write-Host "Starting $($experiment.Name) test: $($experiment.Users) users, spawn rate $($experiment.SpawnRate)/second, duration $($experiment.Duration)."

    # Run the existing Locust scenario against the local FastAPI application.
    & $locustExecutable `
        --locustfile $locustFile `
        --headless `
        --host "http://127.0.0.1:8000" `
        --users $experiment.Users `
        --spawn-rate $experiment.SpawnRate `
        --run-time $experiment.Duration `
        --csv $csvPrefix `
        --html $htmlReport

    # Check Locust's exit code and make sure the requested reports were written.
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        Write-Host "FAILED: $($experiment.Name) test exited with code $exitCode." -ForegroundColor Red
        $failedExperiments += $experiment.Name
    }
    elseif (-not (Test-Path -LiteralPath $statsCsv -PathType Leaf)) {
        Write-Host "FAILED: $($experiment.Name) test did not produce its statistics CSV." -ForegroundColor Red
        $failedExperiments += $experiment.Name
    }
    elseif (-not (Test-Path -LiteralPath $htmlReport -PathType Leaf)) {
        Write-Host "FAILED: $($experiment.Name) test did not produce its HTML report." -ForegroundColor Red
        $failedExperiments += $experiment.Name
    }
    else {
        Write-Host "SUCCEEDED: $($experiment.Name) test; reports saved with prefix $filePrefix." -ForegroundColor Green
    }
}

# Return a failing process exit code if any profile or report generation failed.
if ($failedExperiments.Count -gt 0) {
    Write-Host ""
    Write-Host "One or more experiments failed: $($failedExperiments -join ', ')." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "All experiments completed successfully. Reports are in $resultsDirectory." -ForegroundColor Green
