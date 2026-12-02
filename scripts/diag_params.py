#!/usr/bin/env python3
"""诊断：MoveItConfigsBuilder 到底吐出了哪些参数。

只读，不启动任何 ROS 节点。
"""

import pprint

import moveit_configs_utils
from moveit_configs_utils import MoveItConfigsBuilder


def main():
    print("moveit_configs_utils 版本:", getattr(moveit_configs_utils, "__version__", "未标注"))

    cfg = (
        MoveItConfigsBuilder("moveit_resources_panda")
        .planning_pipelines(pipelines=["ompl"])
        .to_moveit_configs()
    )
    d = cfg.to_dict()

    print()
    print("=== 顶层键 ===")
    for k in sorted(d.keys()):
        v = d[k]
        t = type(v).__name__
        n = len(v) if isinstance(v, (dict, list)) else ""
        print(f"  {k:35s} {t:8s} {n}")

    print()
    print("planning_pipelines =", d.get("planning_pipelines"))
    print("字典里有没有 'ompl' 这个键:", "ompl" in d)

    if "ompl" in d and isinstance(d["ompl"], dict):
        print()
        print("=== ompl 内部前 10 个键 ===")
        pprint.pprint(list(d["ompl"].keys())[:10])

    # MoveItPy 自己认的是这个属性，一并看看
    print()
    print("cfg.planning_pipelines 类型:", type(cfg.planning_pipelines).__name__)


if __name__ == "__main__":
    main()
