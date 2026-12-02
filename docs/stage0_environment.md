# 阶段 0：环境与可行性确认

周期：1 周（实际 1 天完成）
交付：环境记录 + 可行性结论

## 一、结论先行

**无独显条件下可以完成全 headless 的 MoveIt2 规划与执行验证，不需要降级。**

- 核显不影响规划，因为整条链路不碰渲染
- 未使用 RViz，未使用 Gazebo，只跑命令行与服务
- 阶段 0 两条验收标准均已通过

## 二、硬件与系统

| 项 | 实测 |
|---|---|
| 机型 | HUAWEI MCLG-XX（HUAWEID16） |
| CPU | 13th Gen i5-13420H，8 核 12 线程（4 性能核 + 4 能效核） |
| 内存 | 15.7 GB 物理，实测可用约 7.8 GB |
| 显卡 | Intel UHD 核显，AdapterRAM 约 1 GB |
| 系统 | Windows 11 家庭版 build 26300 |
| WSL 版本 | WSL 3.0.5，内核 6.18.58.1 |
| 发行版 | Ubuntu 22.04.5 LTS，安装在 `E:\WSL\Ubuntu-22.04\ext4.vhdx` |

## 三、WSL 资源限制

配置文件 `C:\Users\Chen\.wslconfig`：

```ini
[wsl2]
memory=6GB
processors=8
swap=2GB
localhostForwarding=true

[experimental]
autoMemoryReclaim=gradual
sparseVhd=true
```

改动理由：

- 原配置为 `memory=8GB`、`swap=0`。8 GB 上限高于 Windows 侧剩余可用内存（约 7.8 GB），WSL 吃满会把宿主压进页面文件；`swap=0` 则内存一超就直接 OOM 杀进程，表现为程序无报错消失。改为 6 GB 上限加 2 GB swap，最坏情况是变慢而不是被杀。
- `processors=8` 与 4 性能核 + 4 能效核对应；批量并行数上限按性能核数量设为 4。
- `autoMemoryReclaim=gradual` 让 WSL 空闲时把内存还给 Windows，缓解 16 GB 内存的紧张。
- `sparseVhd=true` 允许虚拟磁盘回收空间。

实测生效结果：可用内存 5.8 GiB、Swap 2.0 GiB、8 核。

## 四、软件清单

| 组件 | 版本 | 来源 |
|---|---|---|
| ROS 2 | Humble（desktop 0.10.0） | 清华镜像 `mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu` |
| MoveIt2 | 2.5.10 | 同上 |
| moveit_py | 2.5.10 | `ros-humble-moveit-py` |
| ros2_control | 2.54.4 | `ros-humble-ros2-control` |
| 控制器插件 | 2.54.1 | `ros-humble-ros2-controllers` |
| 机器人模型 | Panda（moveit_resources 2.0.7） | `ros-humble-moveit-resources-panda-moveit-config` |
| Python | 3.10.12 | 系统自带 |

apt 源已为清华镜像（Ubuntu 与 ROS2 两处），无 VPN 环境下下载正常，镜像响应约 0.4 s。

## 五、headless 运行方式

`moveit_resources_panda_moveit_config` 自带的 `demo.launch.py` 中 RViz 为无条件启动，无开关参数；同时它会拉起 `joint_state_publisher_gui`。在核显 + WSL 环境下这两者属于纯风险项，因此另写启动文件 `launch/panda_headless.launch.py`，只启动四个节点：

1. `static_transform_publisher`：补 `world → panda_link0`
2. `robot_state_publisher`：URDF 转 TF
3. `move_group`：规划主节点，提供 `/plan_kinematic_path` 等服务
4. `ros2_control_node` + `joint_state_broadcaster`、`panda_arm_controller`：mock 假硬件，供后续执行轨迹

启动成功标志为日志出现 `You can start planning now!`。

## 六、验收记录

### 验收 1：move_group 能启动

通过。日志出现 `You can start planning now!`，两个控制器均 `Configured and activated`。

### 验收 2：规划服务可被 Python 调用并返回轨迹

通过。调用 `/plan_kinematic_path`（`moveit_msgs/srv/GetMotionPlan`），三个目标结果：

| 目标 | 位置 (m) | 结果 | 规划耗时 | 轨迹点数 | 轨迹时长 |
|---|---|---|---|---|---|
| A 正前方 | (0.40, 0.00, 0.40) | 成功 | 0.023 s | 36 | 3.474 s |
| B 侧前方 | (0.35, 0.15, 0.50) | 成功 | 0.024 s | 52 | 5.065 s |
| C 不可达 | (1.50, 0.00, 0.40) | 拒绝 | — | — | — |

目标 C 返回 `error_code=99999`，服务往返 5052 ms，与设定的 `allowed_planning_time=5.0` 一致：规划器耗尽时间预算后判定失败，而非崩溃。说明位置与姿态约束确实在参与校验。

约束设置为：位置约束为半径 2 cm 的球，姿态约束容差 0.2 rad，速度与加速度缩放 0.3，规划尝试次数 5。

## 七、踩过的坑

**1. `ros-humble-moveit` 元包不带 Panda 配置与 moveit_py**

主包安装后只有 26 个包，缺少 `moveit_resources_panda_moveit_config` 与 `moveit_py`，需单独安装。

**2. 缺 `controller_manager` 导致启动失败**

精简安装（`--no-install-recommends`）时 ros2_control 不在 MoveIt2 硬依赖中，启动报 `package 'controller_manager' not found`，需补 `ros-humble-ros2-control` 与 `ros-humble-ros2-controllers`。

**3. moveit_py 参数注入失败（未解决，已绕过）**

`MoveItPy(node_name=..., config_dict=...)` 在本版本中静默丢弃 `config_dict`，构造器为泛型 `(*args, **kwargs)` 签名，不校验关键字；改用 `create_params_file_from_dict` 生成 YAML 后仍报 `Failed to load planning pipelines from parameter server`，且该函数并未实际落盘。当前阶段改用 `/plan_kinematic_path` 服务接口完成验收，阶段 2 涉及执行时需重新解决。

**4. `MotionPlanResponse` 无 `planner_id` 字段**

该版本消息定义中不存在此字段，读取会抛 `AttributeError`。

## 八、对后续阶段的影响

- 规划层与服务层已验证稳定，单次规划耗时在 25 ms 量级，为阶段 3 的批量实验留出充足余量
- 执行层（mock 控制器）已就绪，阶段 2 可直接验证“规划 → 执行 → 校验末端位姿”
- 内存是唯一紧张点，批量并行数不超过 4
