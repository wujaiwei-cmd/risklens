# 项目风险报告 / Project Risk Report

**项目 / Project：** 星图计划 · 履约交付 / Project Atlas · Delivery  
**生成时间 / Generated：** 2026-11-27 23:42  
**报告编号 / Report ID：** RPT-20261127-234203-A8ED  
**统计范围 / Scope：** 全部风险（含已关闭） / All risks (incl. closed)  
**编制 / Prepared by：** 项目管理办公室 / PMO

## 执行摘要 / Executive Summary

截至 2026-11-27，本期共跟踪 9 项风险，其中 7 项开放或处理中，4 项为高影响风险（影响程度 ≥ 4），2 项已关闭。与上期（2026-11-20）相比，新增 1 项、状态或内容更新 3 项、关闭 1 项。当前重点关注：核心接口联调延后、支付渠道资质复核未完成。

As of 2026-11-27, 9 risks are tracked: 7 open or in progress, 4 high-impact (impact ≥ 4) and 2 closed. Since the previous report (2026-11-20): 1 added, 3 updated and 1 closed. Current focus: Core API integration delayed; Payment provider compliance review incomplete.

## 风险概览 / Risk Snapshot

| 指标 / Metric | 数值 / Value |
| --- | ---: |
| 跟踪风险 / Tracked risks | 9 |
| 开放或处理中 / Open or in progress | 7 |
| 高影响 / High impact | 4 |
| P1 风险 / P1 risks | 2 |
| 已关闭 / Closed | 2 |

## 本期变化 / Changes Since Last Report

对比基线 / Baseline：RPT-BASELINE-DEMO · 2026-11-20 23:41  

- **新增 / New：** 1 项
  - `RSK-2026-009` 云资源预算可能超支 / Cloud budget may exceed plan（P2 · 开放 / Open）
- **更新 / Updated：** 3 项
  - `RSK-2026-001` 核心接口联调延后 / Core API integration delayed（内容或评分更新 / Content or score updated）
  - `RSK-2026-002` 支付渠道资质复核未完成 / Payment provider compliance review incomplete（内容或评分更新 / Content or score updated）
  - `RSK-2026-005` UAT 测试用例覆盖率不足 / UAT test coverage below target（内容或评分更新 / Content or score updated）
- **本期关闭 / Resolved：** 1 项
  - `RSK-2026-008` 移动端兼容性缺陷 / Mobile compatibility defects（开放 → 已关闭）

## 重点关注 / Focus Risks

1. **核心接口联调延后 / Core API integration delayed** — P1 · 影响 极高 5/5 · 处理中 / In Progress · `RSK-2026-001`
2. **支付渠道资质复核未完成 / Payment provider compliance review incomplete** — P2 · 影响 极高 5/5 · 开放 / Open · `RSK-2026-002`
3. **关键后端工程师存在短期缺口 / Short-term gap in key backend engineers** — P1 · 影响 高 4/5 · 处理中 / In Progress · `RSK-2026-004`

## 风险清单 / Risk Register

| 编号 / ID | 风险 / Risk | 影响 / Impact | 优先级 / Priority | 状态 / Status | 处理建议 / Response | 负责人 / Owner | 更新 / Updated |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `RSK-2026-001` | 🔴 **高影响 / High**<br>**核心接口联调延后**<br>Core API integration delayed<br>*技术 / Technical* | 极高 5/5<br>Critical<br>可能性 4/5 | **P1** · 20 | 处理中<br>In Progress | 接口契约已于本周冻结；剩余字段由架构组每日裁决，联调完成前保留旧通道回滚开关。<br>The API contract was frozen this week; remaining fields are decided daily by the architecture group, with a legacy-channel rollback switch retained until integration completes. | 陈默 / Mo Chen | 2026-11-26 |
| `RSK-2026-002` | 🔴 **高影响 / High**<br>**支付渠道资质复核未完成**<br>Payment provider compliance review incomplete<br>*合规 / Compliance* | 极高 5/5<br>Critical<br>可能性 3/5 | **P2** · 15 | 开放<br>Open | 由合规负责人牵头在两周内补齐尽调材料；上线评审前须取得法务书面结论，未通过则启用备用渠道。<br>The compliance lead will close due-diligence gaps within two weeks. Written Legal clearance is mandatory before release review; otherwise activate the backup provider. | 李婧 / Jing Li | 2026-11-25 |
| `RSK-2026-004` | 🔴 **高影响 / High**<br>**关键后端工程师存在短期缺口**<br>Short-term gap in key backend engineers<br>*资源 / Resource* | 高 4/5<br>High<br>可能性 4/5 | **P1** · 16 | 处理中<br>In Progress | 临时引入 1 名后端工程师并复用平台团队容量；冻结非关键需求，关键模块仍由原负责人把关。<br>Add one backend engineer temporarily and reuse platform-team capacity; freeze non-critical scope while the original owner retains module accountability. | 王博 / Bo Wang | 2026-11-07 |
| `RSK-2026-009` | 🔴 **高影响 / High**<br>**云资源预算可能超支**<br>Cloud budget may exceed plan<br>*成本 / Cost* | 高 4/5<br>High<br>可能性 3/5 | **P2** · 12 | 开放<br>Open | 按环境与项目标签治理资源并启用预算告警；评估预留实例、夜间缩容和压测环境回收，在本周内锁定可节省额度。<br>Tag resources by environment and project, enable budget alerts, and assess reserved instances, overnight downscaling and test-environment reclamation; lock in savings this week. | 季然 / Ran Ji | 2026-11-25 |
| `RSK-2026-005` | **UAT 测试用例覆盖率不足**<br>UAT test coverage below target<br>*质量 / Quality* | 中 3/5<br>Medium<br>可能性 3/5 | **P3** · 9 | 开放<br>Open | 按风险场景补齐接口异常与权限用例；每日更新覆盖率，低于 85% 不进入上线评审。<br>Add API-exception and permission scenarios by risk; report coverage daily, and do not enter release review below 85%. | 宋佳 / Jia Song | 2026-11-25 |
| `RSK-2026-003` | **数据迁移窗口与业务高峰冲突**<br>Data migration window conflicts with peak traffic<br>*技术 / Technical* | 中 3/5<br>Medium<br>可能性 3/5 | **P3** · 9 | 开放<br>Open | 与业务运营确认低峰窗口，完成双跑和回滚演练后再切换。<br>Agree an off-peak window with Operations and complete dual-run plus rollback rehearsal before cutover. | 周启 / Qi Zhou | 2026-10-27 |
| `RSK-2026-006` | **供应商硬件交付批次延期**<br>Vendor hardware shipment delayed<br>*外部 / 供应商 / External / Vendor* | 中 3/5<br>Medium<br>可能性 2/5 | **P3** · 6 | 处理中<br>In Progress | 要求供应商提供逐批交付证据，并评估从区域仓调拨的替代方案。<br>Require batch-level delivery evidence from the vendor and evaluate reallocation from the regional warehouse. | 赵敏 / Min Zhao | 2026-11-17 |
| `RSK-2026-007` | **周报风险口径不统一**<br>Inconsistent risk definitions in weekly reports<br>*其他 / Other* | 低 2/5<br>Low<br>可能性 2/5 | **P4** · 4 | 已关闭<br>Closed | 统一使用本风险台账作为周报数据源，模板由 PMO 维护。<br>Use this risk register as the single source for weekly reporting; templates are owned by the PMO. | PMO | 2026-11-09 |
| `RSK-2026-008` | **移动端兼容性缺陷**<br>Mobile compatibility defects<br>*质量 / Quality* | 低 2/5<br>Low<br>可能性 1/5 | **P4** · 2 | 已关闭<br>Closed | 完成 12 款主流机型回归并建立发布前兼容性门禁，遗留 2 个低优问题跟踪至下个版本。<br>Regression completed on 12 mainstream devices; a pre-release compatibility gate is in place and two low-severity issues are tracked for the next release. | 林可 / Ke Lin | 2026-11-24 |

## 口径说明 / Notes

- 风险评分 = 影响程度 × 可能性（1–5 × 1–5） / Score = Impact × Likelihood
- 优先级 / Priority：P1 ≥ 16；P2 10–15；P3 5–9；P4 ≤ 4
- 高影响 = 影响程度 ≥ 4 且状态非已关闭 / High impact = impact ≥ 4 and not closed
- 状态定义 / Status：开放 Open · 处理中 In Progress · 已关闭 Closed

---
Generated by RiskLens · Claude-assisted project risk reporting
