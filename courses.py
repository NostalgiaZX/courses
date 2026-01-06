import requests
import time
from datetime import datetime
import sys
import json
import ctypes  # 用于Windows弹窗

# ================= 配置区域 =================

# 接口地址 (两个课程共用同一个接口)
TARGET_URL = "https://i.sjtu.edu.cn/design/funcData_cxFuncDataList.html?func_widget_guid=8B04B7BBB49C4455E0530200A8C06482&gnmkdm=N2199113"

# 身份验证 Cookie (请确保有效)
COOKIE_STRING = "keepalive='7KCG3pf49cywgaO0XpIGm8ojuis9RiX9jVD9wQUB4sA=; JSESSIONID=CD15683FD7F0E50021F5ECBF85F4E6BF"

# 循环设置
MAIN_LOOP_INTERVAL = 3  # 每一大轮查询后的休息时间 (秒)
TASK_INTERVAL = 1  # 两个不同课程查询之间的间隔 (秒，防止请求太快)

# === 监控任务配置列表 ===
# 可以在这里添加更多课程
MONITOR_TASKS = [
    {
        "name": "🔵 设计与制造",
        "form_data": {

            "kcdm": "ME2220",
            "kcmc": "设计与制造",
            "nj": "2024"
            # 黄老师的课似乎只需要这两个参数即可，如果查不到可以补上 xnm/xqm
        },
        "targets": [
            "(2025-2026-2)-ME2220-09",  # 黄诺帝
            "(2025-2026-2)-ME2220-08",
            "(2025-2026-2)-ME2220-01",
            "(2025-2026-2)-ME2220-04",
            "(2025-2026-2)-ME2220-05"
        ]
    }
]

# ===========================================

# 全局变量，用于存储上一次的选课人数状态
# Key: 班级代码, Value: 人数
monitor_state = {}


def get_current_time():
    return datetime.now().strftime("%H:%M:%S")


def show_popup(title, message):
    """在Windows上显示弹窗，其他系统仅打印"""
    try:
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40 | 0x1)
    except:
        print(f"\n!!! {title}: {message} !!!\n")


def check_single_task(task_config):
    """执行单个任务的查询"""
    task_name = task_config["name"]
    form_data = task_config["form_data"]
    target_classes = task_config["targets"]

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Cookie": COOKIE_STRING,
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://i.sjtu.edu.cn/"
    }

    try:
        # 发送请求
        response = requests.post(TARGET_URL, headers=headers, data=form_data, timeout=8)

        # 解析数据
        try:
            data = response.json()
        except json.JSONDecodeError:
            print(f"[{get_current_time()}] ❌ {task_name}: 返回非JSON数据 (Cookie可能失效)")
            # print(f"预览: {response.text[:50]}...")
            return

        items = data.get("items", [])
        found_any = False
        status_report = []

        for item in items:
            # 获取关键字段
            class_code = item.get("jxbmc", "").strip()
            teacher_info = item.get("rkjs", "")
            current_count = int(item.get("xkrs", 0))

            # 提取老师名字 (例如 "15886|李艳平" -> "李艳平")
            teacher_name = teacher_info.split("|")[-1] if "|" in teacher_info else teacher_info

            # === 核心检查：是否是我们要蹲守的班级 ===
            if class_code in target_classes:
                found_any = True

                # 记录状态字符串
                # 格式: 李艳平(19班):106
                short_class_code = class_code.split("-")[-1] if "-" in class_code else class_code
                status_report.append(f"{teacher_name}({short_class_code}):{current_count}")

                # === 变化检测 ===
                prev_count = monitor_state.get(class_code)

                # 初始化记录
                if prev_count is None:
                    monitor_state[class_code] = current_count

                # 发现变化
                elif prev_count != current_count:
                    change_msg = f"🚨 {task_name} 发生变化！\n{teacher_name} ({class_code})\n人数: {prev_count} -> {current_count}"
                    print(f"\n[{get_current_time()}] {change_msg}\n")
                    monitor_state[class_code] = current_count
                    show_popup("抢课提醒", change_msg)

        # 打印当前任务的监控结果
        if not found_any:
            print(f"[{get_current_time()}] {task_name}: 未找到目标班级 (可能在第二页或未开课)")
        else:
            print(f"[{get_current_time()}] {task_name}: {' | '.join(status_report)}")

    except requests.exceptions.RequestException as e:
        print(f"[{get_current_time()}] ❌ {task_name}: 网络请求失败")
    except Exception as e:
        print(f"[{get_current_time()}] ❌ {task_name}: 发生未知错误 {e}")


def main():
    print(f"=== 全课程监控启动 ===")
    print(f"监控列表:")
    for task in MONITOR_TASKS:
        print(f" - {task['name']}: {task['targets']}")

    if not COOKIE_STRING:
        print("⚠️ 警告: 未设置 Cookie。")
    print("--------------------------------")

    try:
        while True:
            # 遍历每一个监控任务
            for index, task in enumerate(MONITOR_TASKS):
                check_single_task(task)

                # 任务之间的间隔 (如果是最后一个任务，就不需要这个间隔)
                if index < len(MONITOR_TASKS) - 1:
                    time.sleep(TASK_INTERVAL)

            # 所有任务轮询一遍后，休息较长时间
            time.sleep(MAIN_LOOP_INTERVAL)
            print("-" * 30)  # 打印分隔线，方便查看一轮的结束

    except KeyboardInterrupt:
        print(f"\n\n[{get_current_time()}] 程序已停止。")
        sys.exit(0)


if __name__ == "__main__":
    main()