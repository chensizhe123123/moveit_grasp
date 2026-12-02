#!/usr/bin/env python3
"""阶段 0 验收：Python 能不能驱动 MoveIt2 算出一条轨迹。

两枪：
  1. 规划到 "ready" 命名位形（一定有解，验证通路）
  2. 规划到笛卡尔位姿（验证 IK + 位姿目标）

运行前必须先有一个终端在跑：
  ros2 launch /mnt/d/projects/moveit_grasp/launch/panda_headless.launch.py
"""

import time

import rclpy
from geometry_msgs.msg import PoseStamped
from moveit.planning import MoveItPy
from moveit_configs_utils import MoveItConfigsBuilder
from moveit.utils import create_params_file_from_dict


def build_config():
    """组装 Panda 的 MoveIt 配置，必须显式指定规划管道。"""
    cfg = (
        MoveItConfigsBuilder("moveit_resources_panda")
        .robot_description(
            file_path="config/panda.urdf.xacro",
            mappings={"ros2_control_hardware_type": "mock_components"},
        )
        .robot_description_semantic(file_path="config/panda.srdf")
        .robot_description_kinematics(file_path="config/kinematics.yaml")
        .joint_limits(file_path="config/joint_limits.yaml")
        .planning_pipelines(pipelines=["ompl"])
        .to_moveit_configs()
    )
    return cfg.to_dict()


def make_moveit_py(node_name, params_dict):
    """把参数字典写成 YAML 临时文件再交给 MoveItPy。

    这个版本的 MoveItPy 不吃 config_dict（构造器是泛型签名，
    传了也被静默丢弃），只认 launch_params_filepaths 里的 YAML。
    """
    yaml_path = create_params_file_from_dict(params_dict, node_name)
    print(f"[信息] 参数文件: {yaml_path}")
    try:
        return MoveItPy(node_name=node_name, launch_params_filepaths=[yaml_path])
    except TypeError as exc:
        print(f"[信息] 关键字方式不被接受（{exc}），改用位置参数")
        return MoveItPy(node_name, [yaml_path])


def summarize(result, cost, tag):
    """把一条规划结果压成一行字。"""
    if not result:
        print(f"[失败] {tag}：规划器没给出解（超时或不可达）")
        return False

    traj = result.trajectory
    points = traj.joint_trajectory.points
    if not points:
        print(f"[失败] {tag}：返回了空轨迹")
        return False

    end = points[-1].time_from_start
    duration = end.sec + end.nanosec * 1e-9
    print(f"[成功] {tag}")
    print(f"        规划耗时 {cost * 1000:.1f} ms")
    print(f"        轨迹点数 {len(points)}，总时长 {duration:.3f} s")
    print(f"        关节数   {len(traj.joint_trajectory.joint_names)}")
    return True


def main():
    rclpy.init()

    params = build_config()
    panda = make_moveit_py("check_plan", params)
    arm = panda.get_planning_component("panda_arm")

    # ---- 第一枪：命名位形 ready ----
    arm.set_start_state_to_current_state()
    arm.set_goal_state(configuration_name="ready")
    t0 = time.time()
    ok1 = summarize(arm.plan(), time.time() - t0, "规划到命名位形 ready")

    # ---- 第二枪：笛卡尔位姿 ----
    pose = PoseStamped()
    pose.header.frame_id = "panda_link0"
    pose.pose.position.x = 0.4
    pose.pose.position.y = 0.0
    pose.pose.position.z = 0.4
    pose.pose.orientation.x = 1.0
    pose.pose.orientation.y = 0.0
    pose.pose.orientation.z = 0.0
    pose.pose.orientation.w = 0.0

    arm.set_start_state_to_current_state()
    arm.set_goal_state(pose_stamped_msg=pose, pose_link="panda_link8")
    t0 = time.time()
    ok2 = summarize(arm.plan(), time.time() - t0, "规划到笛卡尔位姿 (0.40, 0, 0.40)")

    print()
    if ok1 and ok2:
        print("结论：阶段 0 验收通过，Python 拿到了轨迹")
    elif ok1:
        print("结论：通路已通，位姿目标没解出来，下一步调 IK 参数")
    else:
        print("结论：还没通，看上面的报错")

    rclpy.shutdown()


if __name__ == "__main__":
    main()
