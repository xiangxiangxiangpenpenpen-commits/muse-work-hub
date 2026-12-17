# WorkBuddy 独立边界实测：cost.py block 预占/提交语义
import sys, tempfile, threading, json
from pathlib import Path
sys.path.insert(0, r"C:/Users/EDY/WorkBuddy/spaces/2026_12_16_00-33-21/muse-work-hub/agent-hub")
from agenthub.cost import CostTracker, get_tracker, reset_tracker, _Reservation  # noqa

failures = []

def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name} {detail}")
    if not cond:
        failures.append(name)

with tempfile.TemporaryDirectory() as td:
    tdp = Path(td)

    # 1) 重复 commit fail-loud
    t1 = CostTracker(tdp/"a.jsonl", prices={"*": 0.0}, monthly_limit=5, action="block")
    r, msg = t1.reserve_api()
    check("1a reserve 返回句柄", r is not None)
    t1.commit_api(r, "ad", "m")
    try:
        t1.commit_api(r, "ad", "m")
        check("1b 重复 commit 抛错", False)
    except RuntimeError:
        check("1b 重复 commit 抛错", True)

    # 2) commit 后 release fail-loud
    t2 = CostTracker(tdp/"b.jsonl", prices={"*": 0.0}, monthly_limit=5, action="block")
    r2, _ = t2.reserve_api()
    t2.commit_api(r2, "ad", "m")
    try:
        t2.release_api(r2)
        check("2 commit 后 release 抛错", False)
    except RuntimeError:
        check("2 commit 后 release 抛错", True)

    # 3) 失败调用：预占释放、记 failed、不再占用额度
    t3 = CostTracker(tdp/"c.jsonl", prices={"*": 0.0}, monthly_limit=1, action="block")
    r3, _ = t3.reserve_api()
    t3.commit_api(r3, "ad", "m", ok=False)
    s3 = t3.month_summary()
    check("3a 失败记 failed_calls", s3["failed_calls"] == 1, str(s3))
    check("3b 失败不占 api_calls", s3["api_calls"] == 0, str(s3))
    check("3c 预占表清空", t3._reserved_by_month == {}, str(t3._reserved_by_month))
    r3b, msg3b = t3.reserve_api()
    check("3d 失败后仍可再次放行", r3b is not None, msg3b)
    t3.commit_api(r3b, "ad", "m")

    # 4) 告警区（>=80%）不阻断、仍预占
    t4 = CostTracker(tdp/"d.jsonl", prices={"*": 0.0}, monthly_limit=10, action="block")
    for _ in range(8):
        rr, _ = t4.reserve_api()
        t4.commit_api(rr, "ad", "m")
    r4, msg4 = t4.reserve_api()
    check("4a 告警区不阻断", r4 is not None, msg4)
    check("4b 告警区有提示", "告警区" in msg4, msg4)
    t4.commit_api(r4, "ad", "m")

    # 5) 激进并发：limit=1，50 线程 → 恰 1 次放行
    t5 = CostTracker(tdp/"e.jsonl", prices={"*": 0.0}, monthly_limit=1, action="block")
    ok5 = {"n": 0}
    lk = threading.Lock()
    start5 = threading.Barrier(50)
    def race5(_):
        start5.wait(timeout=10)
        rr, _m = t5.reserve_api()
        if rr is not None:
            t5.commit_api(rr, "ad", "m")
            with lk: ok5["n"] += 1
    ths = [threading.Thread(target=race5, args=(i,)) for i in range(50)]
    [t.start() for t in ths]
    [t.join(timeout=20) for t in ths]
    check("5a limit=1 恰放行 1 次", ok5["n"] == 1, f"放行 {ok5['n']}")
    check("5b 预占无残留", t5._reserved_by_month == {}, str(t5._reserved_by_month))
    check("5c 账本恰 1 条成功", t5.month_summary()["api_calls"] == 1)

    # 6) 异常路径：reserve 后 commit 前 tracker 状态一致性（release 后额度回归）
    t6 = CostTracker(tdp/"f.jsonl", prices={"*": 0.0}, monthly_limit=1, action="block")
    r6, _ = t6.reserve_api()
    t6.release_api(r6)
    r6b, _ = t6.reserve_api()
    check("6 release 后额度回归可再放行", r6b is not None)
    t6.commit_api(r6b, "ad", "m")
    r6c, msg6c = t6.reserve_api()
    check("6b 达线后阻断且消息含 block", r6c is None and "block" in msg6c, msg6c)

print("\n结果:", "ALL PASS" if not failures else f"FAILURES: {failures}")
sys.exit(0 if not failures else 1)
