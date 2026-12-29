"""The saved report must remain useful offline and safe to share."""

import base64
import hashlib
import re
import sys
import unittest
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.db_report import render_db_report


def samples(calls):
    return {
        "requests": 20,
        "db_spans": calls * 20,
        "zero_requests": 0 if calls else 20,
        "p50": calls,
        "p95": calls,
        "max": calls,
        "distribution": [[calls, 20]],
    }


def group(route="/orders", calls=21):
    return {
        "service": "shop-api",
        "method": "GET",
        "route": route,
        "state": "fail" if calls > 2 else "pass",
        "reason": "over_budget" if calls > 2 else "within_budget",
        "baseline": samples(2),
        "candidate": samples(calls),
        "delta": calls - 2,
        "limit": 2,
    }


def report(*groups, state="fail"):
    totals = {"spans": 560, "requests": 20, "duplicates": 0, "unattributed": 0, "incomplete": 0}
    return {
        "format": "tracetrellis-db-check/1",
        "state": state,
        "exit_code": {"fail": 1, "unknown": 2, "pass": 0}[state],
        "policy": {"min_requests": 20, "max_extra": 0, "service": None, "route": None},
        "demo": None,
        "baseline": totals.copy(),
        "candidate": totals.copy(),
        "groups": list(groups),
    }


class DatabaseReportTests(unittest.TestCase):
    def test_file_totals_are_labeled_separately_from_filtered_requests(self):
        data = report(group())
        data["policy"].update(service="shop-api")
        page = render_db_report(data)
        self.assertIn("全文件去重后 560 个 span", page)
        self.assertIn("选中 20 个请求", page)
        self.assertIn("相关链路", page)

    def test_regression_precedes_stable_route_and_uses_actual_demo_result(self):
        data = report(group("/customers", 2), group())
        data["demo"] = {
            "mode": "regression",
            "orders": 20,
            "requests_per_route": 20,
            "equal_results": True,
        }
        page = render_db_report(data)
        self.assertLess(page.index("/orders"), page.index("/customers"))
        for label in ("合成", "SQLite", "20 笔订单", "结果一致", "超限", "+19", "允许上限", "复测"):
            self.assertIn(label, page)
        self.assertIn('lang="zh-CN"', page)
        self.assertIn("@media print", page)
        self.assertIn('type="search"', page)
        self.assertIn("有变化", page)
        self.assertIn("逐笔查询 20 次明细", page)
        self.assertEqual(render_db_report(data), page)
        self.assertEqual(data["groups"][0]["route"], "/customers")

    def test_external_data_keeps_distribution_and_observation_limits(self):
        entry = group()
        entry["candidate"].update(
            distribution=[[0, 1], [3, 16], [21, 3]],
            zero_requests=1,
            p50=3,
            db_spans=111,
        )
        entry.update(reason="no_db_evidence", delta=None, state="unknown")
        page = render_db_report(report(entry, state="unknown"))
        for label in ("采样", "N+1", "16 个请求", "1 个请求", "3 个请求", "P95", "未归属"):
            self.assertIn(label, page)
        for label in ("SQLite", "合成", "订单", "结果一致"):
            self.assertNotIn(label, page)
        # All buckets share one linear scale, including an observed zero.
        self.assertIn('viewBox="0 0 25 1"', page)
        for calls in (0, 2, 3, 21):
            self.assertIn(f'<rect width="{calls}" height="1"', page)

    def test_missing_observations_are_not_comparisons(self):
        for reason, label in (
            ("missing_baseline", "缺少基线"),
            ("missing_candidate", "缺少本次"),
            ("too_few_requests", "样本不足"),
            ("no_db_evidence", "部分或全部请求未观测到数据库调用，可能是缓存命中或插桩缺失"),
            ("incomplete_trace", "不完整"),
        ):
            with self.subTest(reason=reason):
                entry = group()
                entry.update(state="unknown", reason=reason, delta=None)
                if reason == "missing_baseline":
                    entry.update(baseline=None, limit=None)
                if reason == "missing_candidate":
                    entry["candidate"] = None
                page = render_db_report(report(entry, state="unknown"))
                self.assertIn(label, page)
                self.assertIn("证据不足", page)
                self.assertNotIn("+19", page)
                self.assertNotIn("None", page)
                self.assertNotIn("NaN", page)
                self.assertNotIn("→", page)

    def test_linked_pages_are_opt_in_and_for_synthetic_demos_only(self):
        for mode, target in (("regression", "fixed.html"), ("fixed", "index.html")):
            data = report(group())
            self.assertNotIn("href=", render_db_report(data, published_demo=True))
            data["demo"] = {"mode": mode, "orders": 20, "equal_results": True}
            self.assertNotIn("href=", render_db_report(data))
            page = render_db_report(data, published_demo=True)
            self.assertIn(f'href="{target}"', page)
            self.assertIn('href="https://github.com/Veiluna/tracetrellis#readme"', page)
            self.assertIn("查询退化", page)
            self.assertIn("批量修复", page)
            self.assertIn('aria-current="page"', page)

    def test_fixed_demo_keeps_orders_in_focus_and_explains_equal_counts(self):
        data = report(group("/customers", 1), group("/orders", 2), state="pass")
        data["groups"][0].update(baseline=samples(1), delta=0, limit=1)
        data["demo"] = {"mode": "fixed", "orders": 20, "equal_results": True}
        page = render_db_report(data)
        self.assertLess(page.index("/orders"), page.index("/customers"))
        self.assertIn("批量读取", page)
        self.assertIn("持平", page)
        self.assertIn("1 次订单列表", page)

    def test_budget_changes_verdict_but_does_not_change_observed_calls(self):
        entry = group()
        entry.update(state="pass", reason="within_budget", limit=22)
        data = report(entry, state="pass")
        data["policy"].update(max_extra=20)
        data["demo"] = {"mode": "regression", "orders": 20, "equal_results": True}
        page = render_db_report(data)
        for label in ("逐笔查询 20 次明细", "允许增加 20 次", "+19", "通过", "22"):
            self.assertIn(label, page)
        self.assertNotIn("持平", page)

    def test_scrollable_distribution_announces_all_buckets_and_shows_the_peak(self):
        entry = group(calls=19)
        entry["candidate"].update(
            distribution=[[n, 1] for n in range(1, 21)], p50=10, max=20, db_spans=210
        )
        page = render_db_report(report(entry))
        self.assertIn("共 21 组", page)
        self.assertIn("滚动查看", page)
        self.assertIn('<rect width="20" height="1"', page)

    def test_no_groups_preserves_user_filters_and_explains_next_step(self):
        data = report(state="unknown")
        data["policy"].update(service="billing", route="/missing")
        page = render_db_report(data)
        for label in ("没有", "筛选", "billing", "/missing", "证据不足"):
            self.assertIn(label, page)

    def test_hostile_fields_are_text_only_and_other_attributes_stay_private(self):
        token = """</style></script><img src="https://evil.test" onerror='alert(1)'>&"""
        entry = group()
        entry.update(service=token, method=token, route=token, sql="SELECT private")
        data = report(entry)
        data["policy"].update(service=token, route=token)
        data["trace_id"] = "not-for-display"
        page = render_db_report(data)
        self.assertIn(escape(token), page)
        for forbidden in (token, "SELECT private", "not-for-display", ".innerHTML", "fetch("):
            self.assertNotIn(forbidden, page)
        self.assertNotRegex(page, r"<(?:img|link|iframe|object|script\s|form\s)")
        self.assertIn("default-src 'none'", page)
        for tag in ("script", "style"):
            blocks = re.findall(f"<{tag}>(.*?)</{tag}>", page, re.DOTALL)
            self.assertEqual(len(blocks), 1)
            self.assertNotIn("evil.test", blocks[0])
            digest = base64.b64encode(hashlib.sha256(blocks[0].encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)
