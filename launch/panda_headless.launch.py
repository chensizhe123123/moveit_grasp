"""Panda 全 headless 场景启动文件。

只起四样东西，不碰 RViz、不开 GUI：
  1. robot_state_publisher  —— 把 URDF 转成 TF
  2. static_transform_publisher —— 补 world -> panda_link0 这一节
  3. move_group             —— 规划主节点，提供 /plan_kinematic_path 等服务
  4. mock 控制器 + spawner  —— 假硬件，执行轨迹时不报错（阶段 2 要用）

用法：
  source /opt/ros/humble/setup.bash
  ros2 launch /mnt/d/projects/moveit_grasp/launch/panda_headless.launch.py
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from moveit_configs_utils import MoveItConfigsBuilder


def generate_launch_description():
    pkg_share = get_package_share_directory("moveit_resources_panda_moveit_config")

    hw_arg = DeclareLaunchArgument(
        "ros2_control_hardware_type",
        default_value="mock_components",
        description="假硬件类型，headless 下用 mock_components",
    )

    moveit_config = (
        MoveItConfigsBuilder("moveit_resources_panda")
        .robot_description(
            file_path="config/panda.urdf.xacro",
            mappings={
                "ros2_control_hardware_type": LaunchConfiguration(
                    "ros2_control_hardware_type"
                )
            },
        )
        .robot_description_semantic(file_path="config/panda.srdf")
        .robot_description_kinematics(file_path="config/kinematics.yaml")
        .joint_limits(file_path="config/joint_limits.yaml")
        .trajectory_execution(file_path="config/gripper_moveit_controllers.yaml")
        .planning_pipelines(pipelines=["ompl"])
        .to_moveit_configs()
    )

    static_tf = Node(
        package="tf2_ros",
        executable="static_transform_publisher",
        name="static_transform_publisher",
        output="log",
        arguments=["0", "0", "0", "0", "0", "0", "world", "panda_link0"],
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="log",
        parameters=[moveit_config.robot_description],
    )

    move_group = Node(
        package="moveit_ros_move_group",
        executable="move_group",
        output="screen",
        parameters=[moveit_config.to_dict()],
        arguments=["--ros-args", "--log-level", "info"],
    )

    ros2_control = Node(
        package="controller_manager",
        executable="ros2_control_node",
        parameters=[
            os.path.join(pkg_share, "config", "ros2_controllers.yaml"),
            moveit_config.robot_description,
        ],
        remappings=[("/controller_manager/robot_description", "/robot_description")],
        output="screen",
    )

    spawners = [
        Node(
            package="controller_manager",
            executable="spawner",
            arguments=[name, "-c", "/controller_manager"],
            output="log",
        )
        for name in ("joint_state_broadcaster", "panda_arm_controller")
    ]

    return LaunchDescription(
        [
            hw_arg,
            static_tf,
            robot_state_publisher,
            move_group,
            ros2_control,
            *spawners,
        ]
    )
