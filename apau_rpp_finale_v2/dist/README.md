# 分包清单

仅限获准的内部评测与复核。独立首听、正式核定和公开授权待完成。禁止训练或公开转发。

## 按题号和角色取包

| 题 | 答题者 | 独立首听人 | 保管人专用完整包 |
|---|---|---|---|
| R01 审听索引 | [答题](input/r01.zip) | [首听](listener/r01.zip) | [评阅](evaluator/r01.zip) |
| R02 和声返送 | [答题](input/r02.zip) | [首听](listener/r02.zip) | [评阅](evaluator/r02.zip) |
| R03 变拍耳返 | [答题](input/r03.zip) | [首听](listener/r03.zip) | [评阅](evaluator/r03.zip) |
| R04 搓碟保护 | [答题](input/r04.zip) | [首听](listener/r04.zip) | [评阅](evaluator/r04.zip) |
| R05 双版串剪 | [答题](input/r05.zip) | [首听](listener/r05.zip) | [评阅](evaluator/r05.zip) |
| R06 三路交接 | [答题](input/r06.zip) | [首听](listener/r06.zip) | [评阅](evaluator/r06.zip) |

## 交接时要注意什么

1. 按人和用途单独发放。三个目录使用相同的题号文件名，复制时请保持目录区分。完整包每题独立可用，内附首听 ZIP 和完整答题目录，不要再把整个项目打成一份发给参与者。
2. 答题与首听均先解压，再打开 index.html。首听包不包含评分表、定位答案或示范成品。评阅包根目录的 README.md 有核定、双评、仲裁和离线自测方法。
3. 同一题只使用同一批次材料。用 [SHA256SUMS.txt](SHA256SUMS.txt)、[manifest.json](manifest.json) 或每包旁的 .sha256 检查。完整包内 release_status.json 还记录对应答题包与首听包的哈希。
4. [撤题留档](hold/README.md) 内是撤题留档，禁止混入候选分发。授权信息见各题使用说明。录音、分谱和批注归相应权利人所有。

## 检查文件有没有变化

在 dist 目录下可用 PowerShell 校验全部 ZIP。输出失败时请暂停分发。

~~~powershell
$rows = Get-Content -LiteralPath .\manifest.json -Raw -Encoding utf8 | ConvertFrom-Json
foreach ($row in $rows) {
    $digest = Get-FileHash -LiteralPath $row.path -Algorithm SHA256
    if ($digest.Hash -ne $row.sha256) { throw $row.path }
}
Write-Output "已核对 $($rows.Count) 个压缩包"
~~~
