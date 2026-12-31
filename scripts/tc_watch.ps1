# 只读 ADS 监控。只接受明确指定的 PLC 和标量名称。不修改路由、状态、参数或变量。
[CmdletBinding(DefaultParameterSetName='Live')]
param(
    [Parameter(Mandatory,ParameterSetName='Check')][switch]$Check,
    [Parameter(Mandatory,ParameterSetName='Live')][string]$NetId,
    [Parameter(Mandatory,ParameterSetName='Live')][ValidateRange(851,859)][int]$Port,
    [Parameter(Mandatory,ParameterSetName='Live')][string]$Symbols,
    [ValidateRange(1,3600)][int]$Count=1,
    [ValidateRange(250,60000)][int]$IntervalMs=1000,
    [string]$Csv,
    [string]$Dll='C:\TwinCAT\AdsApi\.NET\v4.0.30319\TwinCAT.Ads.dll'
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
# 只加载电脑已安装的倍福通讯库。自检不创建连接。
$lib=[Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $Dll).Path)
$type=$lib.GetType('TwinCAT.Ads.TcAdsClient',$true)
foreach($method in 'Connect','ReadState','ReadSymbolInfo','ReadSymbol','Dispose'){
    if($method -notin $type.GetMethods().Name){throw "缺少接口 $method"}
}
if($PSCmdlet.ParameterSetName -eq 'Check'){
    [pscustomobject]@{Library=$lib.FullName;Status='API_ONLY_NO_CONNECTION'}
    return
}
# 不猜目标，不接受通配符、整块内存、表达式或任意 ADS 端口。
if($NetId -notmatch '^(?:[0-9]{1,3}\.){5}[0-9]{1,3}$'){throw '需要六段 AMS Net ID'}
foreach($part in $NetId.Split('.')){if([int]$part -gt 255){throw 'Net ID 每段必须在 0..255 内'}}
$names=@($Symbols.Split(',') | ForEach-Object { $_.Trim() })
if($names.Count -gt 16){throw '单次最多 16 个标量'}
foreach($n in $names){
    if($n.Length -gt 240 -or $n -notmatch '^[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*|\[-?[0-9]+\])*$'){throw "变量名不支持 $n"}
}
if(@($names | Sort-Object -Unique).Count -ne $names.Count){throw '变量重复'}
if($Csv -and ([IO.Path]::GetExtension($Csv) -ne '.csv' -or (Test-Path -LiteralPath $Csv))){throw '请指定未使用的本地 .csv 文件名'}
$client=$null
try {
    $client=[Activator]::CreateInstance($type)
    $client.Timeout=1500 # 单次请求超时毫秒，异常立即退出，不循环重连
    $client.Connect([string]$NetId,[int]$Port)
    for($i=1;$i -le $Count;$i++){
        $state=$client.ReadState()
        if([string]$state.AdsState -ne 'Run'){throw "目标非 RUN，停止采集 $($state.AdsState)"}
        $row=[ordered]@{Sample=$i;StartUtc=[datetime]::UtcNow.ToString('o');NetId=$NetId;Port=$Port;State='Run'}
        foreach($n in $names){
            # 每次按名称重新解析，避免程序更新后复用旧地址。按顺序读取，不保证同一 PLC 扫描周期。
            $symbol=$client.ReadSymbolInfo([string]$n)
            if($null -eq $symbol){throw "未找到 $n"}
            if($symbol.Size -lt 1 -or $symbol.Size -gt 8 -or $symbol.Type -notmatch '^(BOOL|SINT|USINT|BYTE|INT|UINT|WORD|DINT|UDINT|DWORD|LINT|ULINT|LWORD|REAL|LREAL)$'){
                throw "只支持基本数值和 BOOL，$n 类型为 $($symbol.Type)"
            }
            $value=$client.ReadSymbol($symbol)
            if($null -eq $value -or -not $value.GetType().IsPrimitive){throw "无有效标量 $n"}
            $row["PLC.$n"]=$value
        }
        $row['EndUtc']=[datetime]::UtcNow.ToString('o') # 整轮成功才输出，不用旧值补断线
        $record=[pscustomobject]$row
        if($Csv){
            if($i -eq 1){$record | Export-Csv -LiteralPath $Csv -NoClobber -Encoding UTF8 -NoTypeInformation}
            else{$record | Export-Csv -LiteralPath $Csv -Append -Encoding UTF8 -NoTypeInformation}
        }
        $record | ConvertTo-Json -Compress
        if($i -lt $Count){Start-Sleep -Milliseconds $IntervalMs} # 两轮间隔，不是实时任务
    }
} finally {
    if($null -ne $client){$client.Dispose()} # 正常、超时、读错均释放连接
}

