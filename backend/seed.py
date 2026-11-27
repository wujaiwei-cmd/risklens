"""Realistic demo data with a prior report baseline and change history.

Run directly to reset the local database to the demo state:

    python -m backend.seed --force
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from typing import Any

from . import repository
from .database import init_db
from .reporting import build_report


def _ago(days: int, hours: int = 0) -> str:
    return (datetime.now().astimezone() - timedelta(days=days, hours=hours)).isoformat(timespec="seconds")


def _due(days: int) -> str:
    return (datetime.now().astimezone().date() + timedelta(days=days)).isoformat()


DEMO_RISKS: list[dict[str, Any]] = [
    {
        "title_zh": "核心接口联调延后",
        "title_en": "Core API integration delayed",
        "description_zh": "支付与订单服务仍有 2 个接口字段未确认，联调窗口已顺延 3 天，可能压缩 UAT 与上线缓冲期。",
        "description_en": "Two payment/order API fields remain unconfirmed. The integration window has slipped by three days, compressing UAT and release contingency.",
        "category": "technical",
        "owner": "陈默 / Mo Chen",
        "status": "open",
        "likelihood": 4,
        "impact": 4,
        "mitigation_zh": "已组织支付与订单团队每日联调，未决字段由架构组裁决。",
        "mitigation_en": "Daily integration sessions are running; unresolved fields are escalated to the architecture group.",
        "due_date": _due(11),
        "tags": ["接口", "关键路径"],
        "created_days_ago": 36,
    },
    {
        "title_zh": "支付渠道资质复核未完成",
        "title_en": "Payment provider compliance review incomplete",
        "description_zh": "第三方支付渠道的准入材料仍有两项待补，若在发布评审前未取得书面结论，将影响正式上线审批。",
        "description_en": "Two onboarding documents for the third-party payment provider are still outstanding. Without written clearance before release review, launch approval will be blocked.",
        "category": "compliance",
        "owner": "李婧 / Jing Li",
        "status": "open",
        "likelihood": 3,
        "impact": 4,
        "mitigation_zh": "合规团队已启动材料补交，法务同步审阅。",
        "mitigation_en": "Compliance has started the document remediation and Legal is reviewing in parallel.",
        "due_date": _due(18),
        "tags": ["合规", "上线门禁"],
        "created_days_ago": 33,
    },
    {
        "title_zh": "数据迁移窗口与业务高峰冲突",
        "title_en": "Data migration window conflicts with peak traffic",
        "description_zh": "计划中的迁移窗口与月末结算高峰重叠，若切换失败可能造成订单数据回滚和客户可见延迟。",
        "description_en": "The planned migration window overlaps the month-end settlement peak. A failed switch could force an order-data rollback and create customer-visible delay.",
        "category": "technical",
        "owner": "周启 / Qi Zhou",
        "status": "open",
        "likelihood": 3,
        "impact": 3,
        "mitigation_zh": "与业务运营确认低峰窗口，完成双跑和回滚演练后再切换。",
        "mitigation_en": "Agree an off-peak window with Operations and complete dual-run plus rollback rehearsal before cutover.",
        "due_date": _due(24),
        "tags": ["数据迁移", "变更窗口"],
        "created_days_ago": 31,
    },
    {
        "title_zh": "关键后端工程师存在短期缺口",
        "title_en": "Short-term gap in key backend engineers",
        "description_zh": "一名关键后端工程师下周起休假两周，支付链路排障与性能调优的备份能力不足。",
        "description_en": "A key backend engineer is on leave for two weeks starting next week, leaving thin backup coverage for payment-path troubleshooting and performance tuning.",
        "category": "resource",
        "owner": "王博 / Bo Wang",
        "status": "open",
        "likelihood": 4,
        "impact": 4,
        "mitigation_zh": "已与研发负责人评估关键模块工作量，优先保障支付链路。",
        "mitigation_en": "Engineering leads have reviewed the critical-module workload and are prioritising the payment path.",
        "due_date": _due(9),
        "tags": ["资源", "排班"],
        "created_days_ago": 30,
    },
    {
        "title_zh": "UAT 测试用例覆盖率不足",
        "title_en": "UAT test coverage below target",
        "description_zh": "异常分支和权限组合的测试覆盖率约为 72%，低于 85% 的发布门槛，存在高优缺陷后置发现风险。",
        "description_en": "Coverage for exception branches and permission combinations is around 72%, below the 85% release threshold, raising the risk of late high-severity defects.",
        "category": "quality",
        "owner": "宋佳 / Jia Song",
        "status": "open",
        "likelihood": 3,
        "impact": 3,
        "mitigation_zh": "测试团队已补充核心用例，覆盖率待复核。",
        "mitigation_en": "The QA team has added core scenarios; coverage is pending re-review.",
        "due_date": _due(14),
        "tags": ["UAT", "质量门禁"],
        "created_days_ago": 28,
    },
    {
        "title_zh": "供应商硬件交付批次延期",
        "title_en": "Vendor hardware shipment delayed",
        "description_zh": "边缘网关第二批硬件的出厂检验推迟，若无法按计划到货，将影响两个分支机构的部署顺序。",
        "description_en": "Factory inspection of the second edge-gateway batch has slipped. Late arrival would change the rollout sequence for two branches.",
        "category": "external",
        "owner": "赵敏 / Min Zhao",
        "status": "open",
        "likelihood": 2,
        "impact": 3,
        "mitigation_zh": "要求供应商提供逐批交付证据，并评估从区域仓调拨的替代方案。",
        "mitigation_en": "Require batch-level delivery evidence from the vendor and evaluate reallocation from the regional warehouse.",
        "due_date": _due(16),
        "tags": ["供应商", "硬件"],
        "created_days_ago": 26,
    },
    {
        "title_zh": "周报风险口径不统一",
        "title_en": "Inconsistent risk definitions in weekly reports",
        "description_zh": "不同工作流使用各自的风险等级和状态定义，导致周会讨论无法对齐，影响决策效率。",
        "description_en": "Workstreams used different risk-level and status definitions, causing weekly discussions to diverge and slowing decisions.",
        "category": "other",
        "owner": "PMO",
        "status": "open",
        "likelihood": 2,
        "impact": 2,
        "mitigation_zh": "统一使用本风险台账作为周报数据源，模板由 PMO 维护。",
        "mitigation_en": "Use this risk register as the single source for weekly reporting; templates are owned by the PMO.",
        "due_date": _due(-5),
        "tags": ["流程", "周报"],
        "created_days_ago": 30,
    },
    {
        "title_zh": "移动端兼容性缺陷",
        "title_en": "Mobile compatibility defects",
        "description_zh": "旧版 Android 系统上的表单渲染异常已定位并修复，剩余兼容性问题集中在两款低版本设备。",
        "description_en": "Form-rendering failures on older Android versions have been isolated and fixed; remaining issues are limited to two low-version devices.",
        "category": "quality",
        "owner": "林可 / Ke Lin",
        "status": "open",
        "likelihood": 1,
        "impact": 2,
        "mitigation_zh": "完成主流机型回归，并在发布前保留兼容性检查清单。",
        "mitigation_en": "Complete regression on mainstream devices and keep a compatibility checklist before release.",
        "due_date": _due(-1),
        "tags": ["移动端", "缺陷"],
        "created_days_ago": 22,
    },
]


def _create_demo_risk(payload: dict[str, Any], when: str) -> dict[str, Any]:
    data = {key: value for key, value in payload.items() if key != "created_days_ago"}
    return repository.create_risk(data, source="demo", actor="seed", when=when)


def seed_demo(force: bool = False) -> dict[str, Any]:
    init_db()
    if repository.risk_count() > 0:
        if not force:
            return {"seeded": False, "reason": "Database already contains risks."}
        repository.purge_all()

    created: list[dict[str, Any]] = []
    for item in DEMO_RISKS:
        risk = _create_demo_risk(item, _ago(int(item["created_days_ago"])))
        created.append(risk)

    by_title = {risk["title_zh"]: risk for risk in created}

    # Updates that happened before the baseline report.
    repository.update_risk(
        by_title["核心接口联调延后"]["id"],
        {"status": "in_progress"},
        actor="陈默",
        when=_ago(14),
    )
    repository.update_risk(
        by_title["关键后端工程师存在短期缺口"]["id"],
        {
            "status": "in_progress",
            "mitigation_zh": "临时引入 1 名后端工程师并复用平台团队容量；冻结非关键需求，关键模块仍由原负责人把关。",
            "mitigation_en": "Add one backend engineer temporarily and reuse platform-team capacity; freeze non-critical scope while the original owner retains module accountability.",
        },
        actor="王博",
        when=_ago(20),
    )
    repository.update_risk(
        by_title["供应商硬件交付批次延期"]["id"],
        {"status": "in_progress"},
        actor="赵敏",
        when=_ago(10),
    )
    repository.update_risk(
        by_title["周报风险口径不统一"]["id"],
        {"status": "closed"},
        actor="PMO",
        when=_ago(18),
    )

    # Capture the state from one week ago as a report baseline. This lets the
    # first live report demonstrate meaningful change detection immediately.
    baseline_report = build_report(include_closed=True, use_latest_previous=False)
    baseline_at = _ago(7)
    repository.save_report(
        baseline_report,
        formats="baseline",
        filters={"demo_baseline": True},
        actor="seed",
        generated_at=baseline_at,
        is_baseline=True,
        report_code="RPT-BASELINE-DEMO",
    )

    # Changes after the baseline: one resolution, one new risk and refreshes to
    # three existing risks. This is what the user sees in "changes this period".
    repository.update_risk(
        by_title["移动端兼容性缺陷"]["id"],
        {
            "status": "closed",
            "mitigation_zh": "完成 12 款主流机型回归并建立发布前兼容性门禁，遗留 2 个低优问题跟踪至下个版本。",
            "mitigation_en": "Regression completed on 12 mainstream devices; a pre-release compatibility gate is in place and two low-severity issues are tracked for the next release.",
        },
        actor="林可",
        when=_ago(3),
    )
    repository.update_risk(
        by_title["支付渠道资质复核未完成"]["id"],
        {
            "impact": 5,
            "mitigation_zh": "由合规负责人牵头在两周内补齐尽调材料；上线评审前须取得法务书面结论，未通过则启用备用渠道。",
            "mitigation_en": "The compliance lead will close due-diligence gaps within two weeks. Written Legal clearance is mandatory before release review; otherwise activate the backup provider.",
        },
        actor="李婧",
        when=_ago(2),
    )
    repository.update_risk(
        by_title["UAT 测试用例覆盖率不足"]["id"],
        {
            "mitigation_zh": "按风险场景补齐接口异常与权限用例；每日更新覆盖率，低于 85% 不进入上线评审。",
            "mitigation_en": "Add API-exception and permission scenarios by risk; report coverage daily, and do not enter release review below 85%.",
        },
        actor="宋佳",
        when=_ago(2),
    )

    new_risk = repository.create_risk(
        {
            "title_zh": "云资源预算可能超支",
            "title_en": "Cloud budget may exceed plan",
            "description_zh": "压测和双活环境持续运行，当前月度云资源消耗较预算高 18%，若不做容量优化将侵蚀项目应急储备。",
            "description_en": "Continued load testing and dual-active environments have pushed monthly cloud spend 18% above plan; without capacity optimisation, the project contingency will be eroded.",
            "category": "cost",
            "owner": "季然 / Ran Ji",
            "status": "open",
            "likelihood": 3,
            "impact": 4,
            "mitigation_zh": "按环境与项目标签治理资源并启用预算告警；评估预留实例、夜间缩容和压测环境回收，在本周内锁定可节省额度。",
            "mitigation_en": "Tag resources by environment and project, enable budget alerts, and assess reserved instances, overnight downscaling and test-environment reclamation; lock in savings this week.",
            "due_date": _due(27),
            "tags": ["预算", "云资源"],
        },
        source="demo",
        actor="seed",
        when=_ago(2, hours=3),
    )

    repository.update_risk(
        by_title["核心接口联调延后"]["id"],
        {
            "impact": 5,
            "mitigation_zh": "接口契约已于本周冻结；剩余字段由架构组每日裁决，联调完成前保留旧通道回滚开关。",
            "mitigation_en": "The API contract was frozen this week; remaining fields are decided daily by the architecture group, with a legacy-channel rollback switch retained until integration completes.",
        },
        actor="陈默",
        when=_ago(1),
    )

    return {
        "seeded": True,
        "risks": repository.risk_count(),
        "new_risk": new_risk["risk_code"],
        "baseline_report": "RPT-BASELINE-DEMO",
        "baseline_at": baseline_at,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed RiskLens demo data.")
    parser.add_argument("--force", action="store_true", help="Delete all data and reseed demo risks.")
    args = parser.parse_args()
    result = seed_demo(force=args.force)
    print(result)


if __name__ == "__main__":
    main()