#!/usr/bin/env python3
"""阶段 0 验收：用 Python 调 move_group 的规划服务，拿到轨迹。

不依赖 moveit_py，纯 rclpy + moveit_msgs，直接调 /plan_kinematic_path。
这样走的正是任务书说的 "service 断言"。

先决条件：另一个终端在跑
  ros2 launch /mnt/d/projects/moveit_grasp/launch/panda_headless.launch.py
"""

import sys
import time

import rclpy
from geometry_msgs.msg import Point, Pose, Quaternion, Vector3
from moveit_msgs.msg import Constraints, OrientationConstraint, PositionConstraint
from moveit_msgs.srv import GetMotionPlan
from rclpy.node import Node
from shape_msgs.msg import SolidPrimitive

EE_LINK = "panda_link8"
BASE_FRAME = "panda_link0"
SERVICE = "/plan_kinematic_path"


def make_request(x, y, z, qx=0.0, qy=0.0, qz=0.0, qw=1.0):
    """拼一个"末端到某点位姿"的规划请求。"""
    req = GetMotionPlan.Request()
    mpr = req.motion_plan_request
    mpr.group_name = "panda_arm"
    mpr.num_planning_attempts = 5
    mpr.allowed_planning_time = 5.0
    mpr.max_velocity_scaling_factor = 0.3
    mpr.max_acceleration_scaling_factor = 0.3

    cons = Constraints()

    # 位置约束：目标点周围一个 2 cm 的小球，末端必须落在球里
    pc = PositionConstraint()
    pc.header.frame_id = BASE_FRAME
    pc.link_name = EE_LINK
    pc.target_point_offset = Vector3(x=0.0, y=0.0, z=0.0)
    sphere = SolidPrimitive()
    sphere.type = SolidPrimitive.SPHERE
    sphere.dimensions = [0.02]
    ball_pose = Pose()
    ball_pose.position = Point(x=x, y=y, z=z)
    ball_pose.orientation = Quaternion(x=0.0, y=0.0, z=0.0, w=1.0)
    pc.constraint_region.primitives = [sphere]
    pc.constraint_region.primitive_poses = [ball_pose]
    pc.weight = 1.0
    cons.position_constraints = [pc]

    # 姿态约束：手腕朝向，容差 0.2 rad 放宽一点，先保证有解
    oc = OrientationConstraint()
    oc.header.frame_id = BASE_FRAME
    oc.link_name = EE_LINK
    oc.orientation = Quaternion(x=qx, y=qy, z=qz, w=qw)
    oc.absolute_x_axis_tolerance = 0.2
    oc.absolute_y_axis_tolerance = 0.2
    oc.absolute_z_axis_tolerance = 0.2
    oc.weight = 1.0
    cons.orientation_constraints = [oc]

    mpr.goal_constraints = [cons]
    return req


class Planner(Node):
    def __init__(self):
        super().__init__("stage0_check")
        self.cli = self.create_client(GetMotionPlan, SERVICE)
        if not self.cli.wait_for_service(timeout_sec=10.0):
            self.get_logger().error(f"找不到服务 {SERVICE}，move_group 起了吗？")
            sys.exit(1)

    def plan(self, req):
        """发一次请求，返回 (是否成功, 耗时, 结果对象)。"""
        t0 = time.time()
        future = self.cli.call_async(req)
        rclpy.spin_until_future_complete(self, future, timeout_sec=30.0)
        cost = time.time() - t0
        if future.result() is None:
            return False, cost, None
        return True, cost, future.result()


def report(ok, cost, resp, tag):
    """把一次规划结果打印成几行。"""
    if not ok or resp is None:
        print(f"[失败] {tag}：服务没有响应")
        return False

    code = resp.motion_plan_response.error_code.val
    if code != 1:  # 1 = SUCCESS
        print(f"[失败] {tag}：规划器拒绝，error_code={code}（1 才是成功）")
        print(f"        往返耗时 {cost * 1000:.0f} ms")
        return False

    traj = resp.motion_plan_response.trajectory.joint_trajectory
    pts = traj.points
    if not pts:
        print(f"[失败] {tag}：返回空轨迹")
        return False

    end = pts[-1].time_from_start
    dur = end.sec + end.nanosec * 1e-9
    plan_time = resp.motion_plan_response.planning_time
    print(f"[成功] {tag}")
    print(f"        规划耗时 {plan_time:.3f} s（服务往返 {cost * 1000:.0f} ms）")
    print(f"        轨迹点数 {len(pts)}，总时长 {dur:.3f} s，关节数 {len(traj.joint_names)}")
    return True


def main():
    rclpy.init()
    node = Planner()
    print(f"已连上 {SERVICE}，开始验证\n")

    cases = [
        ("目标 A：正前方 40 cm、高 40 cm", (0.40, 0.0, 0.40)),
        ("目标 B：侧前方 35 cm、高 50 cm", (0.35, 0.15, 0.50)),
        ("目标 C：明显不可达（1.5 m 外）", (1.50, 0.0, 0.40)),
    ]

    results = []
    for tag, xyz in cases:
        req = make_request(*xyz)
        ok, cost, resp = node.plan(req)
        results.append(report(ok, cost, resp, tag))
        print()

    passed = sum(results)
    print(f"结论：{passed}/{len(results)} 个目标拿到轨迹")
    if results[0] and results[1]:
        print("      阶段 0 验收通过：Python 能通过服务拿到轨迹")
    if not results[2]:
        print("      第 3 个不可达目标被正确拒绝，说明约束校验也在工作")

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
