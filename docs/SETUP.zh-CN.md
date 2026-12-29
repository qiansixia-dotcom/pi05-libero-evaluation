# π0.5 pick-and-place 仿真 demo

使用官方 OpenPI `pi05_libero` 微调检查点，在 LIBERO/MuJoCo 中闭环控制机械臂。
默认执行 `libero_spatial` 的 task 0，运行三次，保存并排的主视角/腕部视角视频、动作轨迹和逐次成功记录。
这里展示的是 LIBERO 微调模型的抓放能力，不是论文中家庭移动操作系统的完整复现，也不是基础模型零样本操作任意环境。

## 环境

- 目标系统：Ubuntu 22.04、NVIDIA GPU、可工作的驱动；仿真采用无显示器 EGL 渲染。
- 官方推理内存要求为 >8GB；本 demo 建议预留 24GB 显存，避免初次编译与渲染争用。实际需求以运行观测为准。
- 单独环境：OpenPI 使用 Python >=3.11，旧版 LIBERO 使用 Python 3.8。
- 需要连接 GitHub、Python 包源、PyTorch wheel 源和 Google Cloud Storage。
- 不需要下载训练数据或进行训练；需要模型检查点，以及 LIBERO 自带的资产/初始状态。
- 建议给依赖、安装缓存、模型预留至少 40GB 可用磁盘。可把策略虚拟环境放系统盘、模型放数据盘。

先安装系统图形依赖（需要 root/sudo）：

```bash
apt-get update
apt-get install -y git ffmpeg libegl1 libgl1 libgles2 libglib2.0-0 libosmesa6 libglfw3
python -m pip install uv
```

## 安装与运行

```bash
cd /path/to/pi05-pick-place
export UV_PROJECT_ENVIRONMENT=/root/pi05-policy-env
bash bootstrap.sh
bash run_demo.sh --list-tasks
bash run_demo.sh --smoke-test --episodes 1
```

两个终端分别启动模型与仿真：

```bash
export UV_PROJECT_ENVIRONMENT=/root/pi05-policy-env
bash serve.sh 2>&1 | tee policy.log
```

```bash
bash run_demo.sh --task-id 0 --episodes 3 2>&1 | tee demo.log
```

首次加载会下载模型并执行 JAX 编译，首个推理请求可能明显慢于后续请求。
若需要无人值守，可用 `nohup`/`tmux` 管理服务和实验；停止时只终止本 demo 的进程，不要清理其他项目。

## 输出与真实性

每次运行写入独立的 `outputs/<UTC时间>/`：

- `episode_000.mp4`：主视角在左、腕部视角在右；20fps为回放速度，不代表实时推理吞吐。
- `episode_000_actions.jsonl`：实际送入仿真的7维动作。
- `results.json`：检查点、代码版本、语言指令、初始状态编号、步数、耗时、逐次成功和推理延迟。

成功由 LIBERO 环境的任务完成信号判定，不根据视频主观认定。失败也保留视频；发生异常会明确写入错误并以非零状态退出。
`--smoke-test` 只发送静止动作检查仿真，报告的 `success` 为 null，绝不作为 π0.5 成功结果。
默认每5个动作重新获取观察并调用策略；图像旋转、缩放、状态拼接与官方 LIBERO 示例保持一致。

## 安全

官方策略服务器监听 `0.0.0.0:8000`，没有部署级认证。只允许本机/可信网络连接，**不要把8000端口开放到公网**。
仿真客户端默认连接 `127.0.0.1`。不在项目文件中保存 SSH 密码或云凭证。

## 本次云端部署

工作目录为 `/root/autodl-tmp/pi05-demo`，不改动服务器上的其他项目。
推理环境为 `/root/pi05-policy312-env`（Python 3.12）；仿真环境为 `openpi/examples/libero/.venv`（Python 3.8）。
推理环境通过 `--system-site-packages` 复用服务器已有的 PyTorch 2.8/CUDA 12.8 库，避免重复下载；实际模型推理使用 JAX。此部署不是完全照搬官方锁文件，完整模型兼容性仍需以实际加载和推理结果确认。
仿真实际使用 `torch==1.11.0+cpu`，模型仍由 JAX 在 GPU 上推理。
网络安装采用官方 `uv.lock` 导出的版本清单和国内包镜像；LeRobot使用同一固定提交源码归档。

```bash
cd /root/autodl-tmp/pi05-demo
bash status.sh
cat pipeline.status
```

`cloud_pipeline.sh` 等待依赖，检查 GPU 计算并执行静止渲染，然后等待完整检查点、启动模型、执行三次抓放。
正常结束或执行失败时会停止自己启动的模型服务，但**不会自动关机或停止云实例计费**。
输出视频只有静止渲染时，不表示模型已经执行成功；请检查对应 `results.json` 的 `mode`。
后台工作通过 `nohup` 启动，不依赖当前 SSH 会话；发生错误后需要读取日志修复并重新启动流水线。

可用 `download_checkpoint.py checkpoints/pi05_libero` 下载并校验官方检查点；如果存在 `aria2c`，自动启用分段续传。
使用 `--mirror-base` 时必须提供仍与 Google 官方 MD5 清单匹配的同文件镜像，不能借此跳过文件校验。

## 多任务小样本评估

`benchmark.py` 依次运行四个套件（Spatial、Object、Goal、LIBERO-10），每套件10个任务，每任务使用前5个官方初始状态，共200次主实验。
步数上限遵循固定版本官方示例，分别为220、280、300、520；主实验每5个动作重新观察。之后在Spatial每任务前2个匹配初始状态上运行每动作重新观察的参数敏感性对照，共20次。
此前单任务demo使用300步上限，不能与这里Spatial的220步协议直接混为一组。

模型服务启动后，运行 `bash run_benchmark.sh /root/autodl-tmp/pi05-demo/benchmark-<new-run-id>`；服务PID从 `benchmark-policy.pid` 读取，仅停止本次服务。
批量评估输出包括 `protocol.json`、实时 `progress.json`、`summary.json`、`REPORT.md` 和各回合视频/动作/原始结果；`python3 benchmark.py <output-dir> --summarize-only` 可重新统计。

统计包含各任务/套件成功率、成功回合步数、推理中位数与P95、首轮调用延迟和失败清单。Wilson区间仅作描述，不能忽略同任务重复回合之间的相关性。
每任务5次是小样本试运行，少于官方示例默认50次，不是正式榜单复现。所有套件使用同一个LIBERO微调权重，不代表开放世界零样本泛化。
参数敏感性对照使用同模型，不能冒充不同模型对比或训练方法消融；后两项本次没有运行。

## 本地逻辑检查

```bash
python3 -m unittest discover -s . -v
bash -n bootstrap.sh serve.sh run_demo.sh
```

这些检查不等同于 GPU 推理或仿真成功；实际运行结果应以取回的 `results.json` 和视频为准。

## 官方参考（已核对固定版本）

- OpenPI commit: `215abfb217dbac7d5f1273282331b9b1866c0479`
- 仿真说明：`Physical-Intelligence/openpi/examples/libero/README.md`
- 仿真预处理：`Physical-Intelligence/openpi/examples/libero/main.py`
- 服务入口：`Physical-Intelligence/openpi/scripts/serve_policy.py`
- 检查点：`gs://openpi-assets/checkpoints/pi05_libero`
