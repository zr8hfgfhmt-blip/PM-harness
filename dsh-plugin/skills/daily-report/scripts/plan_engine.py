# -*- coding: utf-8 -*-
"""每日计划滚动计算（通用规则）。

规则（三种日报的 FR / Checklist / Defect / DSI 全部适用）:
    滚动值 = 今日计划 - 今日实际 + 初始计划       （今日实际 < 今日计划时）
    滚动值 = 初始计划                              （今日实际 >= 今日计划时）
    最终计划 = min(滚动值, 当前剩余量/当前DSI Gap)

今日计划同样先按昨日计划/实际滚动，再受当前剩余量封顶。这样剩余 Block
只有 4 个时，今日/明日计划最大都是 4，不会机械计算成 5 或 10。
"""
from __future__ import annotations

Number = int | float


def _normalise(value: Number) -> Number:
    value = max(0.0, float(value))
    return int(value) if value.is_integer() else round(value, 2)


def cap_by_remaining(plan: Number, remaining: Number | None) -> Number:
    """计划不得为负，也不得超过当前剩余数量/DSI Gap。"""
    if remaining is None:
        return _normalise(plan)
    return _normalise(min(float(plan), max(0.0, float(remaining))))


def tomorrow_plan(initial: Number, plan_today: Number, actual_today: Number,
                  remaining: Number | None = None) -> Number:
    """计算明天计划，并按当前剩余量封顶。"""
    raw = initial if actual_today >= plan_today else plan_today - actual_today + initial
    return cap_by_remaining(raw, remaining)


def today_plan(initial: Number, prev_plan: Number | None,
               prev_actual: Number | None,
               remaining: Number | None = None) -> Number:
    """根据昨天计划/实际推导今天计划，并按当前剩余量封顶。"""
    if prev_plan is None or prev_actual is None:
        raw = initial
    elif prev_actual >= prev_plan:
        raw = initial
    else:
        raw = prev_plan - prev_actual + initial
    return cap_by_remaining(raw, remaining)


def gap(current: float | int, target: float | int, lower_is_better: bool = True) -> float:
    """返回与目标值的差距，达标返回 0。

    lower_is_better=True  用于 DSI 这类越小越好的指标（current <= target 达标）
    lower_is_better=False 用于完成率这类越大越好的指标（current >= target 达标）
    """
    if lower_is_better:
        return 0.0 if current <= target else round(float(current) - float(target), 2)
    return 0.0 if current >= target else round(float(target) - float(current), 2)


def pct(numerator: float, denominator: float, digits: int = 1) -> float:
    if not denominator:
        return 0.0
    return round(float(numerator) / float(denominator) * 100.0, digits)
