$ErrorActionPreference = 'Stop'
$cases = @(
    @{name='初始局面'; position='startpos'},
    @{name='开放开局'; position='startpos moves e2e4 e7e5 g1f3 b8c6'},
    @{name='西西里防御'; position='startpos moves e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3'},
    @{name='法兰西推进变例'; position='startpos moves e2e4 e7e6 d2d4 d7d5 e4e5 c7c5 c2c3'},
    @{name='后翼弃兵'; position='startpos moves d2d4 d7d5 c2c4 e7e6 b1c3 g8f6 c1g5'},
    @{name='印度防御布局'; position='startpos moves d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8'},
    @{name='意大利中局'; position='startpos moves e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6 d2d3 d7d6 e1g1 e8g8 f1e1 a7a6'},
    @{name='应对后翼早出威胁'; position='startpos moves e2e4 e7e5 f1c4 b8c6 d1h5'},
    @{name='车兵残局'; position='fen 8/5pk1/6p1/7p/7P/5KP1/5P2/R6r w - - 0 40'},
    @{name='纯兵残局'; position='fen 8/5pk1/6p1/7p/7P/5KP1/5P2/8 w - - 0 40'}
)
function Invoke-Search($position, $level) {
    $si=[System.Diagnostics.ProcessStartInfo]::new('C:\stockfish\stockfish.exe')
    $si.UseShellExecute=$false
    $si.RedirectStandardInput=$true
    $si.RedirectStandardOutput=$true
    $si.CreateNoWindow=$true
    $p=[System.Diagnostics.Process]::Start($si)
    $raw=[System.Collections.Generic.List[string]]::new()
    try {
        foreach ($command in @('uci', 'setoption name Threads value 1','setoption name Hash value 16','setoption name UCI_LimitStrength value false',"setoption name Skill Level value $level",'setoption name MultiPV value 5','isready')) { $p.StandardInput.WriteLine($command) }
        while (($line=$p.StandardOutput.ReadLine()) -ne 'readyok') { if ($null -eq $line) { throw 'Engine exited before ready' } }
        $p.StandardInput.WriteLine("position $position")
        $p.StandardInput.WriteLine('go depth 12')
        $latest=@{}
        while (($line=$p.StandardOutput.ReadLine()) -ne $null) {
            $raw.Add($line)
            if ($line -match '^info depth (\d+).*?multipv (\d+) score (cp|mate) (-?\d+)(.*?) pv (.+)$') {
                $rank=[int]$Matches[2]
                $latest[$rank]=[pscustomobject]@{rank=$rank;depth=[int]$Matches[1];score_type=$Matches[3];score=[int]$Matches[4];bounds=([regex]::Match($Matches[5], 'lowerbound|upperbound').Value);pv=$Matches[6].Trim();move=($Matches[6].Trim() -split ' ')[0]}
            }
            if ($line -match '^bestmove (\S+)') { $best=$Matches[1]; break }
        }
        if (-not $best -or $latest.Count -eq 0) { throw 'No search result' }
        return [pscustomobject]@{level=$level;candidates=@($latest.GetEnumerator() | Sort-Object Key | ForEach-Object {$_.Value});bestmove=$best;raw=@($raw)}
    } finally { $p.StandardInput.WriteLine('quit'); $p.WaitForExit(); $p.Dispose() }
}
$results=@()
foreach ($case in $cases) {
    $a=Invoke-Search $case.position 10
    $b=Invoke-Search $case.position 20
    $movesA=($a.candidates | ForEach-Object {$_.move}) -join ','
    $movesB=($b.candidates | ForEach-Object {$_.move}) -join ','
    $scoresA=($a.candidates | ForEach-Object {"$($_.score_type):$($_.score)"}) -join ','
    $scoresB=($b.candidates | ForEach-Object {"$($_.score_type):$($_.score)"}) -join ','
    $ca=ConvertTo-Json -InputObject $a.candidates -Depth 5 -Compress
    $cb=ConvertTo-Json -InputObject $b.candidates -Depth 5 -Compress
    $r=[pscustomobject]@{name=$case.name;position=$case.position;moves_equal=($movesA -ceq $movesB);scores_equal=($scoresA -ceq $scoresB);full_candidates_equal=($ca -ceq $cb);level10=$a;level20=$b}
    $results+=$r
    Write-Output "$($case.name): moves=$($r.moves_equal) scores=$($r.scores_equal) full=$($r.full_candidates_equal) best10=$($a.bestmove) best20=$($b.bestmove)"
}
[pscustomobject]@{engine='Stockfish 17.1';method='Direct UCI info multipv, equivalent candidate data consumed by python-chess analyse; fresh process each search';depth=12;threads=1;hash_mb=16;multipv=5;results=$results} | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath 'reports/skill_level_10_vs_20_10_positions.json' -Encoding utf8


