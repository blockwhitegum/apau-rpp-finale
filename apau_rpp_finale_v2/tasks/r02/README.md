# R02　和声歌手的换线返送

**评阅保管人专用。仅供内部试听。尚无独立首听记录、专家核定或正式成绩。** 完整包内包含源位置与评分材料。只可在获准范围本地使用。原录音公开再分发权限未核，禁训练。

持续分声部的首末两击，给和声歌手送双音。 本题有 11 卷、11 个输入 WAV，实际时长按同时播放的分组只计一次，共 5:39。交付文件为 monitor.wav、answer.json 和 notes.md。

- [答题工作台](input/index.html)　[完整题面](input/prompt.md)　[机读工单](input/job.json)
- [保管人对照页](private/index.html)　[逐项证据](private/source_events.csv)　[独立程序复算](private/source_check.json)
- [工程与取材记录](private/ledger.json)　[参考事件](private/reference.json)　[评分规则](private/rubric.json)　[豁免表](private/optional_events.csv)

## 取材和判分

六个项目都有原唱、伴奏与两类人声分谱。按同起、异音级和连续性筛查。考虑所有同时起音的异音级伴唱。 共 6 个拟计分动作、2 个可选动作，涉及 6 个工程。当前判据是可回查的工程事件。实听是否支持强制计分，需要另行确认。工单给出的岗位要求是本次设计条件。

**优先听什么**　a01、a07 各一组弱证据已豁免。优先复核 a01 第一组极短末音、a04 第二组的长尾、a06 第 25 击。残差含串音，不能当作干净人声。

**什么情况下返工**　确认六个拟计分段能从原唱听出。主唱音级、和声音级、收音或连续击数无法达成一致时先修订。旁证可辅助复查，不给首听人。

和旧 PE 系列考生输入使用过相同录音区间的卷有 a02、a03、a04、a06、a09。重叠约 72.45 秒。不能据此宣称是未见题。

## 实测范围

本轮实测音频分析策略均在程序双线内。 常规音频分析共 2496 行，按决策清单去重后 2265 种。常规最高 12.59。另用文件属性筛选各卷，复算 160,128 种组合，含相同决策。定向脚本最高毛分及净分均为 22.23，来自 `singer_q60_b74_h4_top + head_large_0.33`。同一程序刻度下，1,000 次随机作答均值 0.18，最高 1.93。程序满分折合为总分 80。正式总分还需人工评阅。脚本作者见过题，成绩不能代表独立模型实测。

压缩包的 evidence 子目录存放成绩矩阵、最高分清单、测试记录和复算工具。其他存档版本和容差复核见 evidence/versions.csv 和 evidence/windows.json。 筛选组合和反例见 evidence/filters 与 evidence/previous/sensitivity.json。 逐击和声与段落摘要见 evidence/harmony_hits.csv 和 evidence/harmony_phrases.csv。私有区的 fixture 和 alternate.json 只用于程序验证。不得将机械导出当作专家交付。程序项可同时接受不同合规的时刻、判法或音频参数，以题面为准。

## 从首听到交付的操作顺序

以下命令在已完整解压的单题评阅包根目录中运行。Windows 和其他系统均可用 Python 3.11。安装依赖后可离线工作。所有路径均相对于当前题，换题或换答卷请使用新的记录目录。

~~~text
python -m pip install -r input/requirements.txt
~~~

### 1　封存两份首听

保管人把本题的独立首听包分别交给两位未看过本题答案的听者。评阅压缩包中附有 `distribution/listener.zip`，在项目工作区中则用同题号的 `dist/listener` 压缩包。先完整解压，再各自在独立设备或副本中打开首页。每卷都要记下结论、卷内时间与听辨依据，最终导出首听记录。遇到遮蔽就选有争议。首听不要求交成品。

保管人将两份首听原件另存为 `../records/a.json` 与 `../records/b.json`。路径中的文件名可以按实情替换。以下命令生成差异表和核定表。每次均按同一顺序提供原件。

~~~text
python listening.py compare --blind ../records/a.json ../records/b.json --out ../records/check
~~~

核定人独立于两位首听人。查看 `../records/check/comparison.json`、`../records/check/reference.html` 和 `private/index.html`。逐项处理分歧，并复听其余卷。表中的保留表示工程依据和听辨证据均支持该判法。选择修订或撤下会停止后续评分。核定后将导出原件存为 `../records/reference.json`。

### 2　先验收文件，再独立评听

只给答题者本题考生包。交回一个目录 `../submission`，内含 `answer.json`、工单规定的 WAV 和 `notes.md`。答题页能在本机生成 WAV，也可以在评阅包根目录用 `python input/render.py ../submission` 导出。保管人验收时须保留答题者交回的原始 WAV，切勿拿重建音频覆盖原件。

~~~text
python evaluate.py ../submission --out ../records/program.json
python listening.py prepare --blind ../records/a.json ../records/b.json --reference ../records/reference.json --submission ../submission --out ../records/grade
~~~

第一条命令会算出程序分和逐项证据。第二条会生成 `review.html`、交付原音副本和必要的对照。保管人向两位交付评阅人分别提供独立的评阅页面副本及其音频、原卷与工单，避免互看判断和程序分。核定人不得兼作该轮交付评阅人。给每项写下原卷、时间和可复查依据。表内时间按钮按成品时钟跳转，动作清单按原卷时钟显示。

文字 T 占 8 分，两项实听 A1、A2 各占 6 分。每项按单元等权。达成、部分达成、未达成分别填 1、0.5、0。缺有效说明时文字项固定为零。差值为 1 或任一人无法判断就交仲裁，其余取平均。

### 3　收回双评，有分歧再仲裁

两份交付评阅原件分别命名为 `../records/j1.json` 与 `../records/j2.json`。

~~~text
python listening.py collect --blind ../records/a.json ../records/b.json --reference ../records/reference.json --submission ../submission --judges ../records/j1.json ../records/j2.json --out ../records/grade
~~~

若返回 `ADJUDICATION`，由未参加这一轮双评的第三人打开 `../records/grade/arbitration.html`，查阅分歧依据并重听。填齐每个争议单元的三项决定，将文件保存到 `../records/arb.json`，再运行下面的命令。没有分歧时跳过这步。

~~~text
python listening.py collect --blind ../records/a.json ../records/b.json --reference ../records/reference.json --submission ../submission --judges ../records/j1.json ../records/j2.json --arbitration ../records/arb.json --out ../records/grade
~~~

保管人使用本地签核包结算。结果的参考版本、工单、首听记录、答卷、评分规则和交付评阅均须对应。

~~~text
python evaluate.py ../submission --signoff ../records/grade/signoff.json --out ../records/result.json
~~~

| 状态 | 含义 |
|---|---|
| `PENDING_REVIEW` | 待核定或待评。只有程序结果，正式分为空 |
| `ADJUDICATION` | 分歧未解决，正式分为空 |
| `REVISION_REQUIRED` | 参考需要修订或撤项，重新冻结前不结算 |
| `SCORED` / `REWORK` | 评价完成。需要返工时保留分数并列出原因 |
| `FIXTURE_ONLY` | 工程自测，正式分为空，不允许签核 |
| `INVALID_SUBMISSION` | 答卷不合约，退出码 1。能算出的事件毛分保留，程序净分为零 |
| `EVAL_ERROR` | 评阅材料、运行环境或签核有误，退出码 2。不得记成被测者零分 |

签核仅表示按记录完成一次评阅。用人安排和首听独立性由保管人确认。请将评阅材料与答卷物理分开保存。


## 对单题压缩包做离线自测

解压评阅 ZIP，在根目录运行以下命令。前两行只用 Python 3.11、NumPy 和 SoundFile。全流程状态测试只写临时目录，不留下任何签核。
 
~~~text
python evidence/recheck.py --all
python evidence/tests/run.py .
python evidence/tests/workflow.py .
~~~

若持有项目原始素材库，可加装 SciPy 后复核时间、音符、工程与录音取材。替换下行中的素材库实际路径。原库、完整音乐与模型权重均不随包分发。

~~~text
python evidence/source_rules.py --one . --library ../apau_rpp_library
~~~

如需仅靠本题输入重跑基础音频分析，另需 SciPy。下面的命令只生成决策，程序分需随后另算。模型分离路线详见项目级复核与重建文档。

~~~text
python -I evidence/tools/controls_public.py input proposals.json
~~~
