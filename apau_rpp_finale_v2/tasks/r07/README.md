# R07　片尾四次切镜与主持开麦

**评阅保管人专用。已撤下，仅供内部研究。禁止正式计分。** 完整包内包含源位置与评分材料。只可在获准范围本地使用。原录音公开再分发权限未核，禁训练。

演出尾声的四次切镜和开麦窗口。 本题有 4 卷、4 个输入 WAV，实际时长按同时播放的分组只计一次，共 2:30。交付文件为 calls.wav、answer.json 和 notes.md。

- [答题工作台](input/index.html)　[完整题面](input/prompt.md)　[机读工单](input/job.json)
- [保管人对照页](private/index.html)　[逐项证据](private/source_events.csv)　[独立程序复算](private/source_check.json)
- [工程与取材记录](private/ledger.json)　[参考事件](private/reference.json)　[评分规则](private/rubric.json)　[豁免表](private/optional_events.csv)

## 取材和判分

原谱给出切镜事件、末次主唱收音与器乐起音。开麦窗由新拟的导播约定计算。 共 4 个拟计分动作、0 个可选动作，涉及 4 个工程。当前判据是可回查的工程事件。实听是否支持强制计分，需要另行确认。工单给出的岗位要求是本次设计条件。

**优先听什么**　按公开声音分离并追踪末句的多组脚本超过限制。现版仅保留失败证据和复现能力。

**什么情况下返工**　暂停交付评阅，只能比较独立首听。重新出题并复测前不恢复。

和旧 PE 系列考生输入使用过相同录音区间的卷有 a01、a03。重叠约 78.00 秒。不能据此宣称是未见题。

## 实测范围

现有 134 组音频分析策略超线。 常规音频分析共 855 行，按决策清单去重后 850 种。定向脚本最高毛分及净分均为 42.40，来自 `end_pitch18_peak95_phrases`。同一程序刻度下，1,000 次随机作答均值 3.36，最高 17.65。程序满分折合为总分 80。正式总分还需人工评阅。脚本作者见过题，成绩不能代表独立模型实测。

压缩包的 evidence 子目录存放成绩矩阵、最高分清单、测试记录和复算工具。其他存档版本和容差复核见 evidence/versions.csv 和 evidence/windows.json。私有区的 fixture 和 alternate.json 只用于程序验证。不得将机械导出当作专家交付。程序项可同时接受不同合规的时刻、判法或音频参数，以题面为准。

本题停止在程序诊断阶段。允许运行 compare 比对首听，禁止进入交付签核。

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
