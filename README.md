# MoveIt2 机械臂抓取规划批量验证

在无独显笔记本上，用 WSL2 + ROS2 Humble + MoveIt2 做机械臂抓取规划的全 headless 验证：
规划 → 执行 → 校验末端位姿，批量跑目标位姿，统计成功率、规划耗时、碰撞次数与路径长度。

不训练模型、不需要 GPU、不开 RViz。

## 环境

| 项 | 版本 / 配置 |
|---|---|
| 系统 | Windows 11 + WSL2（Ubuntu 22.04.5 LTS） |
| ROS | ROS 2 Humble（desktop 版） |
| 运动规划 | MoveIt2 2.5.10 |
| 控制层 | ros2_control 2.54（mock_components 假硬件） |
| 机器人模型 | Franka Panda（moveit_resources_panda） |
| 硬件 | i5-13420H / 16GB / Intel UHD 核显 |
| WSL 资源上限 | 6GB 内存 + 2GB swap，8 核 |

headless 的原因：核显在 WSL 里跑 Ogre 渲染（RViz）大概率黑屏或崩溃，任务本身也不需要图形界面。

## 目录

```
moveit_grasp/
├── launch/     启动文件（全 headless，不拉 RViz）
├── scripts/    Python 脚本
├── results/    各阶段产出的 CSV 与运行日志
├── docs/       阶段说明与实验结论
└── README.md
```

## 运行

项目放在 Windows 侧 `D:\projects\moveit_grasp`，WSL 里通过 `/mnt/d/projects/moveit_grasp` 访问。

终端 1，启动规划与执行节点：

```bash
source /opt/ros/humble/setup.bash
ros2 launch /mnt/d/projects/moveit_grasp/launch/panda_headless.launch.py
```

终端 2，验证规划服务：

```bash
cd /mnt/d/projects/moveit_grasp
source /opt/ros/humble/setup.bash
python3 scripts/check_plan_service.py
```

## 进度

- [x] 阶段 0 环境与可行性：WSL 资源限制、ROS2 + MoveIt2 安装、move_group 启动、规划服务调用
- [ ] 阶段 1 模型与场景：规划组、末端执行器、桌面与碰撞体、IK 验证
- [ ] 阶段 2 demo 跑通：规划 → 执行 → 末端位姿校验
- [ ] 阶段 3 批量执行：随机目标位姿批量跑，输出 CSV
- [ ] 阶段 4 指标与退化：成功率、耗时、碰撞次数、路径长度；加障碍与工作空间受限对比
- [ ] 阶段 5 报告收尾

## 说明

- 抓取验证止于规划层与执行层，不做 Gazebo 物理接触仿真。
- 批量并行数上限 4，与 4 个性能核对齐。
