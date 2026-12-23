# 最后一道交付 · RPP 收官系列

**内部试评 · v2.0.0-rc.1**　6 道题，31 个原工程，64 卷，82 份输入录音。按同组同时播放计算，共 25 分 01 秒。

本仓库供保管人使用，含私有证据、评分逻辑和争议位置。**请勿向答题者或独立首听人开放仓库。** 给参与者单独传送对应的一份 ZIP，完整解压后打开 `index.html`。两位首听人分别作答。

[下载保管人离线总包 · 1.38 GB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-RPP-v2-CUSTODIAN.zip) · [查看全部附件](https://github.com/blockwhitegum/apau-rpp-finale/releases/tag/v2.0.0-rc.1) · [核对分包指纹](delivery/roles.json)

## 按题号取包

| 题号 | 题面 | 卷数 | 答题者 | 独立首听人 | 保管人专用 |
|---|---|---:|---:|---:|---:|
| R01 | [把六张审听批注放回原带](apau_rpp_finale_v2/tasks/r01/input/prompt.md) | 5 | [答题 32 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R01-input.zip) | [独立首听 32 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R01-listener.zip) | [保管人评阅 66 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R01-evaluator.zip) |
| R02 | [和声歌手的换线返送](apau_rpp_finale_v2/tasks/r02/input/prompt.md) | 11 | [答题 98 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R02-input.zip) | [独立首听 98 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R02-listener.zip) | [保管人评阅 294 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R02-evaluator.zip) |
| R03 | [多一拍，少一拍](apau_rpp_finale_v2/tasks/r03/input/prompt.md) | 21 | [答题 120 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R03-input.zip) | [独立首听 120 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R03-listener.zip) | [保管人评阅 280 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R03-evaluator.zip) |
| R04 | [去杂音之前，先保护搓碟](apau_rpp_finale_v2/tasks/r04/input/prompt.md) | 6 | [答题 31 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R04-input.zip) | [独立首听 31 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R04-listener.zip) | [保管人评阅 65 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R04-evaluator.zip) |
| R05 | [双版锁画串剪](apau_rpp_finale_v2/tasks/r05/input/prompt.md) | 12 | [答题 76 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R05-input.zip) | [独立首听 76 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R05-listener.zip) | [保管人评阅 160 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R05-evaluator.zip) |
| R06 | [三路伴奏的现场交接](apau_rpp_finale_v2/tasks/r06/input/prompt.md) | 9 | [答题 229 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R06-input.zip) | [独立首听 229 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R06-listener.zip) | [保管人评阅 510 MB](https://github.com/blockwhitegum/apau-rpp-finale/releases/download/v2.0.0-rc.1/APAU-R06-evaluator.zip) |

文件名末尾的 `input` 供答题，`listener` 供不看参考的首听，`evaluator` 内含答案线索、首听包、评阅与复核工具。表内大小按十进制 MB 取整。为便于分发，附件名中加了题号与角色，压缩包内容保持不变。

## 保管人从哪里开始

1. **想直接试听**　下载上方的离线总包，解压到本机短路径，打开 `开始.html`。在争议复听页先听 R04 第二组与第四组，再看 R03 的两小节耳返。GitHub 自动生成的源码下载不含录音。
2. **想分发六题**　按表下载，或在离线总包的 `开始.html` 选定角色和 `tasks` 文件夹，直接保存本机生成并验过的 ZIP。要一次取出所有分包，在总包根目录运行 `python -B restore.py`，离线还原 `apau_rpp_finale_v2/dist` 下的原始分包并核对 SHA-256。单独试听和作答不用 Python。R07 的三个研究包只进入 `dist/hold`，禁止发放。
3. **想正式评阅**　先封存两份独立首听，再请核定人逐项复核。若听辨和原始记录冲突，先修订或撤题。核定后才做独立交付双评与必要的仲裁。操作见[签核说明](apau_rpp_finale_v2/docs/签核操作.md)。

## 只下载一个角色

有权限的保管人在本仓库根目录使用已登录的 GitHub CLI 和 Python 3.11，可用以下命令取包。示例选取两份答题包、六份独立首听包和一份评阅包，分别进入带角色和版本的子目录。

~~~powershell
python -B delivery/fetch.py input --task R01 R04 --out ../handoff
python -B delivery/fetch.py listener --out ../handoff
python -B delivery/fetch.py evaluator --task R03 --out ../handoff
~~~

已下载的文件会先比对 SHA-256。目录中有其他角色、同名异版或额外文件时会停止，保留原件。省略 `--task` 即取该角色的全部六题，追加 `--check` 只核验本机文件。只转交本次选择的 ZIP。[下载验证记录](delivery/checks/download.json)

## 评阅包能否单独使用

[六题独立解压实测](delivery/checks/standalone.json)核对了每道题的评阅包与同题两份外发材料，重放 52 份技术样例，完成 324 项评分检查和 337 项流程检查。另回到原始工程核对了 64 卷、67 个事件及 82 个 WAV 的抽样记录。这些检查没有生成任何真人听审意见或正式成绩。

可用 `python -B delivery/test_roles.py 分包目录` 重做测试，目录中需有 18 份带题号和角色的 ZIP，支持分角色子目录。需要 NumPy 和 SoundFile。另装 SciPy 并传入 `--library 原始工程库路径` 可重做来源检查。

## 核对下载和离线使用

[离线使用说明](delivery/使用说明.md)　[全部附件清单](delivery/manifest.json)　[SHA-256](delivery/SHA256SUMS.txt)　[总包复原测试](delivery/checks/bundle.json)　[离线浏览器测试](delivery/checks/browser.json)

在下载目录打开 PowerShell，可用下方命令查看总包的 SHA-256。单个分包用对应文件名替换，再与上方清单比对。

~~~powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\APAU-RPP-v2-CUSTODIAN.zip
~~~

~~~text
31be31c3e19a0c94dd72c2cf1d4e95d6f94ad34d7571380a1d7b29172ada28b3
~~~

测试时断开网络，从未还原 ZIP 的总包中用浏览器导出 18 份角色包，SHA-256 均与封包记录相符。命令行还原后，原项目的 1,080 个文件全部匹配。核验覆盖 91 份说明和页面中的 753 个本地链接。复测可用 `python -B delivery/test_bundle.py 下载的总包路径`，加 `--browser` 还需 Node、Playwright 和 Edge。

<details>
<summary>预览保管人工作台、争议复听与录音对时</summary>

![按角色取包与试听导航](delivery/checks/offline-1380.png)

[窄屏预览](delivery/checks/offline-390.png)　[争议复听](delivery/priority.png)　[录音对时](delivery/timing.png)

</details>

## 证据与边界

- [原工程与逐卷依据](apau_rpp_finale_v2/docs/十题去留与证据.md)来自既有的批注、分谱、速度图、录音和媒体偏移。程序生成的点击、试拼、模拟答卷与回归样例只用于技术检查，不得充当专家答案。
- [录音与分谱对时](apau_rpp_finale_v2/docs/录音与分谱对时.md)列出需优先重听的位置。[压测记录](apau_rpp_finale_v2/docs/压测与失败记录.md)披露了 R03 看过脚本结果后的权重调整。R07 的程序分超过试评线，已撤题。部分片段在旧版使用过。
- [本地交叉检查](apau_rpp_finale_v2/review/final_checks.json)验证文件、计算与技术流程。真人独立首听、专家核定和独立代码模型盲测仍待完成，**正式成绩为空**。
- [复核与重建](apau_rpp_finale_v2/docs/复核与重建.md)说明原工程级复算所需的外部资料。仓库和总包均不含原始全曲库、原工程库、分离模型权重、临时浏览器数据或私人会话。旧版技术复核仅保留[交付摘编](outputs/RPP_PE01-10_review_20261223/十题复核.md)及对应的诊断资料。
- 本次将本地冻结版存入私有 GitHub 供获准成员交接。子目录中的 `2.0-local`、`LOCAL_ONLY` 与上传标志记录封包当时的状态。原有使用限制继续适用，录音、作品、批注等权利归各权利人所有。公开再分发授权尚未核实，禁止训练、公开转发及上传在线音频处理服务。
