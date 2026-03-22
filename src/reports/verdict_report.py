"""裁决报告生成器 - 生成结构化的审判报告，包含裁决结果、证据列表、理由"""
import json
import logging
from datetime import datetime
from enum import Enum
from typing import Any

from ..agents.defense import DefenseResult
from ..agents.judge import JudgeResult
from ..agents.prosecutor import ProsecutionResult
from ..models.evidence import Evidence, EvidenceBundle
from ..models.verdict import Recommendation, VerdictDecision
from ..trial.trial_engine import BatchTrialResult, TrialResult

logger = logging.getLogger(__name__)


class ReportFormat(str, Enum):
    """报告格式枚举"""
    JSON = "json"
    MARKDOWN = "markdown"
    TERMINAL = "terminal"


class VerdictReportGenerator:
    """
    裁决报告生成器 - 生成结构化的审判报告

    支持多种输出格式：
    - JSON: 结构化数据，便于程序处理
    - Markdown: 人类可读的 Markdown 格式
    - Terminal: 终端彩色输出（使用 rich 库）
    """

    def __init__(self, show_prosecution: bool = True, show_defense: bool = True):
        """
        初始化裁决报告生成器

        Args:
            show_prosecution: 是否在报告中显示起诉方内容
            show_defense: 是否在报告中显示辩护方内容
        """
        self.show_prosecution = show_prosecution
        self.show_defense = show_defense

    def generate(
        self,
        trial_result: TrialResult,
        format: ReportFormat = ReportFormat.JSON,
        include_evidence_details: bool = True
    ) -> str:
        """
        生成审判报告

        Args:
            trial_result: 审判结果
            format: 报告格式
            include_evidence_details: 是否包含证据详情

        Returns:
            str: 格式化后的报告
        """
        if format == ReportFormat.JSON:
            return self.generate_json(trial_result, include_evidence_details)
        elif format == ReportFormat.MARKDOWN:
            return self.generate_markdown(trial_result, include_evidence_details)
        elif format == ReportFormat.TERMINAL:
            return self.generate_terminal(trial_result, include_evidence_details)
        else:
            raise ValueError(f"不支持的报告格式: {format}")

    def generate_json(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool = True
    ) -> str:
        """
        生成 JSON 格式报告

        Args:
            trial_result: 审判结果
            include_evidence_details: 是否包含证据详情

        Returns:
            str: JSON 格式的报告
        """
        report = self._build_report_dict(trial_result, include_evidence_details)
        return json.dumps(report, ensure_ascii=False, indent=2, default=str)

    def _build_report_dict(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool
    ) -> dict[str, Any]:
        """构建报告字典"""
        report = {
            "report_type": "medical_order_trial_verdict",
            "generated_at": datetime.now().isoformat(),
            "trial_id": trial_result.trial_id,
            "order_id": trial_result.order_id,
            "patient_id": trial_result.patient_id,
            "status": trial_result.status.value if trial_result.status else None,
            "duration_seconds": trial_result.total_duration_seconds,
            "model_used": trial_result.model_used,
        }

        # 添加错误信息（如果有）
        if trial_result.error:
            report["error"] = trial_result.error

        # 添加起诉方内容
        if self.show_prosecution and trial_result.prosecution_result:
            report["prosecution"] = self._build_prosecution_section(
                trial_result.prosecution_result, include_evidence_details
            )

        # 添加辩护方内容
        if self.show_defense and trial_result.defense_result:
            report["defense"] = self._build_defense_section(
                trial_result.defense_result, include_evidence_details
            )

        # 添加法官裁决
        if trial_result.judge_result:
            report["verdict"] = self._build_verdict_section(trial_result.judge_result)

        # 添加证据汇总
        if trial_result.context and trial_result.context.evidence_bundle:
            report["evidence_summary"] = self._build_evidence_summary(
                trial_result.context.evidence_bundle
            )

        return report

    def _build_prosecution_section(
        self,
        prosecution: ProsecutionResult,
        include_details: bool
    ) -> dict[str, Any]:
        """构建起诉方部分"""
        section = {
            "opening_statement": prosecution.opening_statement,
            "total_risk_score": prosecution.total_risk_score,
            "evidence_count": len(prosecution.evidence_list),
            "critical_count": prosecution.critical_count,
            "high_risk_count": prosecution.high_risk_count,
            "risk_arguments": prosecution.risk_arguments,
            "closing_statement": prosecution.closing_statement,
            "model_used": prosecution.model_used,
        }

        if include_details:
            section["evidence_list"] = [
                self._build_evidence_dict(e) for e in prosecution.evidence_list
            ]

        return section

    def _build_defense_section(
        self,
        defense: DefenseResult,
        include_details: bool
    ) -> dict[str, Any]:
        """构建辩护方部分"""
        section = {
            "opening_statement": defense.opening_statement,
            "total_defense_score": defense.total_defense_score,
            "evidence_count": len(defense.evidence_list),
            "strong_support_count": defense.strong_support_count,
            "moderate_support_count": defense.moderate_support_count,
            "defense_arguments": defense.defense_arguments,
            "closing_statement": defense.closing_statement,
            "model_used": defense.model_used,
        }

        if include_details:
            section["evidence_list"] = [
                self._build_evidence_dict(e) for e in defense.evidence_list
            ]

        return section

    def _build_verdict_section(self, judge: JudgeResult) -> dict[str, Any]:
        """构建裁决部分"""
        section = {
            "opening_statement": judge.opening_statement,
            "detailed_reasoning": judge.detailed_reasoning,
            "closing_statement": judge.closing_statement,
            "summary": judge.summary,
            "risk_level": judge.risk_level,
            "evidence_weights": judge.evidence_weights,
            "model_used": judge.model_used,
        }

        if judge.verdict:
            section["verdict_decision"] = judge.verdict.decision.value
            section["verdict_id"] = judge.verdict.verdict_id
            section["prosecution_score"] = judge.verdict.prosecution_score
            section["defense_score"] = judge.verdict.defense_score
            section["net_score"] = judge.verdict.net_score
            section["reasoning"] = [r.value for r in judge.verdict.reasoning]
            section["recommendations"] = [
                self._build_recommendation_dict(r) for r in judge.verdict.recommendations
            ]
            section["has_conditional_approval"] = judge.verdict.has_conditional_approval
            section["conditions"] = judge.verdict.conditions
            section["risk_factors"] = judge.verdict.risk_factors
            section["created_at"] = judge.verdict.created_at.isoformat()

        return section

    def _build_evidence_dict(self, evidence: Evidence) -> dict[str, Any]:
        """构建证据字典"""
        return {
            "evidence_id": evidence.evidence_id,
            "title": evidence.title,
            "evidence_type": evidence.evidence_type.value if evidence.evidence_type else None,
            "severity": evidence.severity.value if evidence.severity else None,
            "score": evidence.score,
            "description": evidence.description,
            "source": evidence.source,
            "source_reference": evidence.source_reference,
            "party": evidence.party,
            "is_rebutted": evidence.is_rebutted,
            "tags": evidence.tags,
        }

    def _build_recommendation_dict(self, rec: Recommendation) -> dict[str, Any]:
        """构建建议字典"""
        return {
            "recommendation_id": rec.recommendation_id,
            "title": rec.title,
            "description": rec.description,
            "priority": rec.priority,
            "alternative_item": rec.alternative_item,
            "alternative_dosage": rec.alternative_dosage,
            "alternative_route": rec.alternative_route,
            "alternative_frequency": rec.alternative_frequency,
            "requires_monitoring": rec.requires_monitoring,
            "monitoring_items": rec.monitoring_items,
            "follow_up_required": rec.follow_up_required,
            "follow_up_days": rec.follow_up_days,
        }

    def _build_evidence_summary(self, bundle: EvidenceBundle) -> dict[str, Any]:
        """构建证据汇总"""
        return {
            "bundle_id": bundle.bundle_id,
            "total_count": len(bundle.evidences),
            "severity_summary": bundle.severity_summary,
            "total_score": bundle.total_score,
        }

    def generate_markdown(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool = True
    ) -> str:
        """
        生成 Markdown 格式报告

        Args:
            trial_result: 审判结果
            include_evidence_details: 是否包含证据详情

        Returns:
            str: Markdown 格式的报告
        """
        lines = []

        # 标题
        lines.append("# 医嘱审判报告")
        lines.append("")
        lines.append(f"**审判ID**: {trial_result.trial_id}")
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # 案件基本信息
        lines.append("## 案件信息")
        lines.append("")
        lines.append("| 项目 | 内容 |")
        lines.append("|------|------|")
        lines.append(f"| 医嘱ID | {trial_result.order_id} |")
        lines.append(f"| 患者ID | {trial_result.patient_id} |")
        lines.append(f"| 审判状态 | {trial_result.status.value if trial_result.status else '未知'} |")
        lines.append(f"| 审判耗时 | {trial_result.total_duration_seconds:.1f}秒 |")
        if trial_result.model_used:
            lines.append(f"| 使用模型 | {trial_result.model_used} |")
        lines.append("")

        # 起诉状
        if self.show_prosecution and trial_result.prosecution_result:
            lines.extend(self._format_prosecution_markdown(
                trial_result.prosecution_result, include_evidence_details
            ))

        # 辩护词
        if self.show_defense and trial_result.defense_result:
            lines.extend(self._format_defense_markdown(
                trial_result.defense_result, include_evidence_details
            ))

        # 裁决书
        if trial_result.judge_result:
            lines.extend(self._format_verdict_markdown(trial_result.judge_result))

        return "\n".join(lines)

    def _format_prosecution_markdown(
        self,
        prosecution: ProsecutionResult,
        include_details: bool
    ) -> list[str]:
        """格式化起诉方内容为 Markdown"""
        lines = []
        lines.append("## 起诉状")
        lines.append("")
        lines.append("### 开场陈述")
        lines.append("")
        lines.append(prosecution.opening_statement)
        lines.append("")

        if prosecution.risk_arguments:
            lines.append("### 风险论证")
            lines.append("")
            for arg in prosecution.risk_arguments:
                lines.append(f"- {arg}")
            lines.append("")

        lines.append("### 起诉方统计")
        lines.append("")
        lines.append(f"- **风险评分**: {prosecution.total_risk_score:.1f}")
        lines.append(f"- **证据数量**: {len(prosecution.evidence_list)}")
        lines.append(f"- **严重问题**: {prosecution.critical_count}项")
        lines.append(f"- **高风险问题**: {prosecution.high_risk_count}项")
        lines.append("")

        if include_details and prosecution.evidence_list:
            lines.append("### 证据详情")
            lines.append("")
            for i, evidence in enumerate(prosecution.evidence_list, 1):
                lines.append(f"#### {i}. {evidence.title}")
                lines.append(f"- **类型**: {evidence.evidence_type.value if evidence.evidence_type else '未知'}")
                lines.append(f"- **严重程度**: {evidence.severity.value if evidence.severity else '未知'}")
                lines.append(f"- **评分**: {evidence.score:.1f}")
                lines.append(f"- **描述**: {evidence.description}")
                if evidence.source:
                    lines.append(f"- **来源**: {evidence.source}")
                lines.append("")

        lines.append("### 结案陈词")
        lines.append("")
        lines.append(prosecution.closing_statement)
        lines.append("")
        lines.append("---")
        lines.append("")

        return lines

    def _format_defense_markdown(
        self,
        defense: DefenseResult,
        include_details: bool
    ) -> list[str]:
        """格式化辩护方内容为 Markdown"""
        lines = []
        lines.append("## 辩护词")
        lines.append("")
        lines.append("### 开场陈述")
        lines.append("")
        lines.append(defense.opening_statement)
        lines.append("")

        if defense.defense_arguments:
            lines.append("### 辩护论证")
            lines.append("")
            for arg in defense.defense_arguments:
                lines.append(f"- {arg}")
            lines.append("")

        lines.append("### 辩护方统计")
        lines.append("")
        lines.append(f"- **支持评分**: {defense.total_defense_score:.1f}")
        lines.append(f"- **证据数量**: {len(defense.evidence_list)}")
        lines.append(f"- **强力支持**: {defense.strong_support_count}项")
        lines.append(f"- **中等支持**: {defense.moderate_support_count}项")
        lines.append("")

        if include_details and defense.evidence_list:
            lines.append("### 证据详情")
            lines.append("")
            for i, evidence in enumerate(defense.evidence_list, 1):
                lines.append(f"#### {i}. {evidence.title}")
                lines.append(f"- **类型**: {evidence.evidence_type.value if evidence.evidence_type else '未知'}")
                lines.append(f"- **严重程度**: {evidence.severity.value if evidence.severity else '未知'}")
                lines.append(f"- **评分**: {evidence.score:.1f}")
                lines.append(f"- **描述**: {evidence.description}")
                if evidence.source:
                    lines.append(f"- **来源**: {evidence.source}")
                lines.append("")

        lines.append("### 结案陈词")
        lines.append("")
        lines.append(defense.closing_statement)
        lines.append("")
        lines.append("---")
        lines.append("")

        return lines

    def _format_verdict_markdown(self, judge: JudgeResult) -> list[str]:
        """格式化裁决书为 Markdown"""
        lines = []
        lines.append("## 裁决书")
        lines.append("")
        lines.append("### 法官开场陈述")
        lines.append("")
        lines.append(judge.opening_statement)
        lines.append("")

        lines.append("### 裁决详情")
        lines.append("")

        if judge.verdict:
            lines.append(f"**裁决决定**: {self._get_decision_text(judge.verdict.decision)}")
            lines.append(f"**风险等级**: {judge.risk_level}")
            lines.append(f"**净得分**: {judge.verdict.net_score:.1f}")
            lines.append(f"  - 起诉方得分: {judge.verdict.prosecution_score:.1f}")
            lines.append(f"  - 辩护方得分: {judge.verdict.defense_score:.1f}")
            lines.append("")

            if judge.verdict.reasoning:
                lines.append("**裁决理由**:")
                for r in judge.verdict.reasoning:
                    lines.append(f"- {self._get_reasoning_text(r)}")
                lines.append("")

            if judge.verdict.conditions:
                lines.append("**批准条件**:")
                for cond in judge.verdict.conditions:
                    lines.append(f"- {cond}")
                lines.append("")

            if judge.verdict.risk_factors:
                lines.append("**风险因素**:")
                for factor in judge.verdict.risk_factors:
                    lines.append(f"- {factor}")
                lines.append("")

        lines.append("### 详细推理")
        lines.append("")
        lines.append(judge.detailed_reasoning)
        lines.append("")

        lines.append("### 结案陈词")
        lines.append("")
        lines.append(judge.closing_statement)
        lines.append("")

        return lines

    def _get_decision_text(self, decision: VerdictDecision) -> str:
        """获取裁决决定文本"""
        decision_map = {
            VerdictDecision.APPROVED: "批准",
            VerdictDecision.REJECTED: "拒绝",
            VerdictDecision.MODIFIED: "建议修改",
            VerdictDecision.CONDITIONAL: "有条件批准",
            VerdictDecision.DEFERRED: "暂缓决定"
        }
        return decision_map.get(decision, "未知")

    def _get_reasoning_text(self, reasoning) -> str:
        """获取裁决理由文本"""
        reasoning_map = {
            "safe": "安全有效",
            "clinically_justified": "临床合理",
            "dose_adjusted": "需调整剂量",
            "route_adjusted": "需调整途径",
            "monitoring_required": "需监测",
            "alternative_recommended": "建议替代",
            "contraindicated": "禁忌",
            "risk_benefit_unfavorable": "风险大于收益"
        }
        if hasattr(reasoning, 'value'):
            return reasoning_map.get(reasoning.value, reasoning.value)
        return str(reasoning)

    def generate_terminal(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool = True
    ) -> str:
        """
        生成终端输出（使用 rich 库实现彩色输出）

        Args:
            trial_result: 审判结果
            include_evidence_details: 是否包含证据详情

        Returns:
            str: 终端友好的报告文本（不含 ANSI 转义序列）
        """
        try:
            # rich 库可用性检查（仅用于 print_terminal 方法）
            import rich
            del rich  # 仅检查可用性，不在此方法中使用
        except ImportError:
            pass

        output = []
        output.append("=" * 60)
        output.append("  医嘱审判报告")
        output.append("=" * 60)

        # 案件信息
        output.append("")
        output.append("[案件信息]")
        output.append(f"  审判ID: {trial_result.trial_id}")
        output.append(f"  医嘱ID: {trial_result.order_id}")
        output.append(f"  患者ID: {trial_result.patient_id}")
        output.append(f"  状态: {trial_result.status.value if trial_result.status else '未知'}")
        if trial_result.total_duration_seconds:
            output.append(f"  耗时: {trial_result.total_duration_seconds:.1f}秒")

        # 起诉状
        if self.show_prosecution and trial_result.prosecution_result:
            output.extend(self._format_prosecution_terminal(
                trial_result.prosecution_result, include_evidence_details
            ))

        # 辩护词
        if self.show_defense and trial_result.defense_result:
            output.extend(self._format_defense_terminal(
                trial_result.defense_result, include_evidence_details
            ))

        # 裁决书
        if trial_result.judge_result:
            output.extend(self._format_verdict_terminal(trial_result.judge_result))

        output.append("")
        output.append("=" * 60)

        return "\n".join(output)

    def _format_prosecution_terminal(
        self,
        prosecution: ProsecutionResult,
        include_details: bool
    ) -> list[str]:
        """格式化起诉方内容为终端文本"""
        lines = []
        lines.append("")
        lines.append("-" * 60)
        lines.append("[起诉状] - 风险评估")
        lines.append("-" * 60)
        lines.append(f"风险评分: {prosecution.total_risk_score:.1f}")
        lines.append(f"证据数量: {len(prosecution.evidence_list)}")
        lines.append(f"严重问题: {prosecution.critical_count}项 | 高风险: {prosecution.high_risk_count}项")
        lines.append("")

        if prosecution.risk_arguments:
            lines.append("风险论证:")
            for arg in prosecution.risk_arguments[:3]:
                arg_clean = arg.replace("\n", " ").strip()
                lines.append(f"  - {arg_clean[:80]}...")
            lines.append("")

        if include_details and prosecution.evidence_list:
            lines.append("证据详情:")
            for i, evidence in enumerate(prosecution.evidence_list[:5], 1):
                severity = evidence.severity.value if evidence.severity else "unknown"
                lines.append(f"  [{i}] {evidence.title} [{severity}] ({evidence.score:.1f}分)")
            lines.append("")

        lines.append(prosecution.closing_statement[:200] + "..." if len(prosecution.closing_statement) > 200 else prosecution.closing_statement)

        return lines

    def _format_defense_terminal(
        self,
        defense: DefenseResult,
        include_details: bool
    ) -> list[str]:
        """格式化辩护方内容为终端文本"""
        lines = []
        lines.append("")
        lines.append("-" * 60)
        lines.append("[辩护词] - 合理性支持")
        lines.append("-" * 60)
        lines.append(f"支持评分: {defense.total_defense_score:.1f}")
        lines.append(f"证据数量: {len(defense.evidence_list)}")
        lines.append(f"强力支持: {defense.strong_support_count}项 | 中等支持: {defense.moderate_support_count}项")
        lines.append("")

        if defense.defense_arguments:
            lines.append("辩护论证:")
            for arg in defense.defense_arguments[:3]:
                arg_clean = arg.replace("\n", " ").strip()
                lines.append(f"  - {arg_clean[:80]}...")
            lines.append("")

        lines.append(defense.closing_statement[:200] + "..." if len(defense.closing_statement) > 200 else defense.closing_statement)

        return lines

    def _format_verdict_terminal(self, judge: JudgeResult) -> list[str]:
        """格式化裁决书为终端文本"""
        lines = []
        lines.append("")
        lines.append("=" * 60)
        lines.append("[裁决书] - 最终判决")
        lines.append("=" * 60)

        if judge.verdict:
            decision_text = self._get_decision_text(judge.verdict.decision)
            lines.append(f"裁决决定: [bold]{decision_text}[/bold]")
            lines.append(f"风险等级: {judge.risk_level}")
            lines.append(f"净得分: {judge.verdict.net_score:.1f} (起诉:{judge.verdict.prosecution_score:.1f} vs 辩护:{judge.verdict.defense_score:.1f})")

            if judge.verdict.reasoning:
                lines.append("裁决理由: " + ", ".join([str(r.value) for r in judge.verdict.reasoning]))

        lines.append("")
        lines.append("详细推理:")
        lines.append(judge.detailed_reasoning[:300] + "..." if len(judge.detailed_reasoning) > 300 else judge.detailed_reasoning)
        lines.append("")
        lines.append(judge.closing_statement)

        return lines

    def _generate_terminal_fallback(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool
    ) -> str:
        """降级为普通文本输出"""
        lines = []
        lines.append("=" * 60)
        lines.append("  医嘱审判报告")
        lines.append("=" * 60)
        lines.append(f"审判ID: {trial_result.trial_id}")
        lines.append(f"医嘱ID: {trial_result.order_id}")
        lines.append(f"状态: {trial_result.status.value if trial_result.status else '未知'}")

        if trial_result.prosecution_result:
            lines.append("")
            lines.append("--- 起诉状 ---")
            lines.append(f"风险评分: {trial_result.prosecution_result.total_risk_score:.1f}")

        if trial_result.defense_result:
            lines.append("")
            lines.append("--- 辩护词 ---")
            lines.append(f"支持评分: {trial_result.defense_result.total_defense_score:.1f}")

        if trial_result.judge_result and trial_result.judge_result.verdict:
            lines.append("")
            lines.append("--- 裁决书 ---")
            lines.append(f"决定: {self._get_decision_text(trial_result.judge_result.verdict.decision)}")
            lines.append(f"风险等级: {trial_result.judge_result.risk_level}")

        lines.append("=" * 60)
        return "\n".join(lines)

    def print_terminal(
        self,
        trial_result: TrialResult,
        include_evidence_details: bool = True
    ) -> None:
        """
        直接打印到终端（使用 rich 库）

        Args:
            trial_result: 审判结果
            include_evidence_details: 是否包含证据详情
        """
        try:
            from rich.console import Console
            from rich.panel import Panel
            from rich.text import Text

            console = Console()

            # 标题
            console.print(Panel(
                Text("医嘱审判报告", style="bold cyan"),
                title=f"审判ID: {trial_result.trial_id}"
            ))

            # 案件信息表格
            from rich.table import Table
            table = Table(show_header=True, header_style="bold magenta")
            table.add_column("项目", style="cyan")
            table.add_column("内容", style="white")
            table.add_row("医嘱ID", trial_result.order_id)
            table.add_row("患者ID", trial_result.patient_id)
            table.add_row("状态", trial_result.status.value if trial_result.status else "未知")
            if trial_result.total_duration_seconds:
                table.add_row("耗时", f"{trial_result.total_duration_seconds:.1f}秒")
            console.print(table)

            # 起诉状
            if self.show_prosecution and trial_result.prosecution_result:
                self._print_prosecution_rich(console, trial_result.prosecution_result)

            # 辩护词
            if self.show_defense and trial_result.defense_result:
                self._print_defense_rich(console, trial_result.defense_result)

            # 裁决书
            if trial_result.judge_result:
                self._print_verdict_rich(console, trial_result.judge_result)

        except ImportError:
            # 降级为普通打印
            print(self.generate_terminal(trial_result, include_evidence_details))

    def _print_prosecution_rich(self, console, prosecution: ProsecutionResult) -> None:
        """使用 rich 打印起诉方内容"""
        from rich.panel import Panel
        from rich.text import Text

        content = Text()
        content.append(f"风险评分: {prosecution.total_risk_score:.1f}\n")
        content.append(f"证据数量: {len(prosecution.evidence_list)}\n")
        content.append(f"严重问题: {prosecution.critical_count}项 | 高风险: {prosecution.high_risk_count}项")

        console.print(Panel(
            content,
            title="[red]起诉状 - 风险评估[/red]",
            border_style="red"
        ))

    def _print_defense_rich(self, console, defense: DefenseResult) -> None:
        """使用 rich 打印辩护方内容"""
        from rich.panel import Panel
        from rich.text import Text

        content = Text()
        content.append(f"支持评分: {defense.total_defense_score:.1f}\n")
        content.append(f"证据数量: {len(defense.evidence_list)}\n")
        content.append(f"强力支持: {defense.strong_support_count}项 | 中等支持: {defense.moderate_support_count}项")

        console.print(Panel(
            content,
            title="[green]辩护词 - 合理性支持[/green]",
            border_style="green"
        ))

    def _print_verdict_rich(self, console, judge: JudgeResult) -> None:
        """使用 rich 打印裁决书"""
        from rich.panel import Panel
        from rich.text import Text

        if judge.verdict:
            decision_text = self._get_decision_text(judge.verdict.decision)
            risk_color = self._get_risk_color(judge.risk_level)

            content = Text()
            content.append(f"裁决决定: {decision_text}\n")
            content.append(f"风险等级: {judge.risk_level}\n")
            content.append(f"净得分: {judge.verdict.net_score:.1f}")

            console.print(Panel(
                content,
                title=f"[{risk_color}]裁决书 - 最终判决[/{risk_color}]",
                border_style=risk_color
            ))

    def _get_risk_color(self, risk_level: str) -> str:
        """获取风险等级对应的颜色"""
        color_map = {
            "low": "green",
            "moderate": "yellow",
            "high": "red",
            "critical": "bold red"
        }
        return color_map.get(risk_level, "white")

    def generate_batch_report(
        self,
        batch_result: BatchTrialResult,
        format: ReportFormat = ReportFormat.JSON
    ) -> str:
        """
        生成批量审判报告

        Args:
            batch_result: 批量审判结果
            format: 报告格式

        Returns:
            str: 格式化后的报告
        """
        if format == ReportFormat.JSON:
            return self._generate_batch_json(batch_result)
        elif format == ReportFormat.MARKDOWN:
            return self._generate_batch_markdown(batch_result)
        else:
            # 终端格式
            return self._generate_batch_terminal(batch_result)

    def _generate_batch_json(self, batch_result: BatchTrialResult) -> str:
        """生成批量审判 JSON 报告"""
        report = {
            "report_type": "batch_trial_verdict",
            "generated_at": datetime.now().isoformat(),
            "batch_id": batch_result.batch_id,
            "total_orders": batch_result.total_orders,
            "successful_trials": batch_result.successful_trials,
            "failed_trials": batch_result.failed_trials,
            "timed_out_trials": batch_result.timed_out_trials,
            "success_rate": batch_result.success_rate(),
            "start_time": batch_result.start_time.isoformat() if batch_result.start_time else None,
            "end_time": batch_result.end_time.isoformat() if batch_result.end_time else None,
            "results": [
                {
                    "trial_id": r.trial_id,
                    "order_id": r.order_id,
                    "status": r.status.value if r.status else None,
                    "verdict": r.judge_result.verdict.decision.value if r.judge_result and r.judge_result.verdict else None,
                    "risk_level": r.judge_result.risk_level if r.judge_result else None,
                }
                for r in batch_result.results
            ]
        }
        return json.dumps(report, ensure_ascii=False, indent=2, default=str)

    def _generate_batch_markdown(self, batch_result: BatchTrialResult) -> str:
        """生成批量审判 Markdown 报告"""
        lines = []
        lines.append("# 批量医嘱审判报告")
        lines.append("")
        lines.append(f"**批次ID**: {batch_result.batch_id}")
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        lines.append("## 汇总统计")
        lines.append("")
        lines.append("| 项目 | 数值 |")
        lines.append("|------|------|")
        lines.append(f"| 总医嘱数 | {batch_result.total_orders} |")
        lines.append(f"| 成功审判 | {batch_result.successful_trials} |")
        lines.append(f"| 失败审判 | {batch_result.failed_trials} |")
        lines.append(f"| 超时审判 | {batch_result.timed_out_trials} |")
        lines.append(f"| 成功率 | {batch_result.success_rate():.1f}% |")
        lines.append("")

        lines.append("## 审判结果汇总")
        lines.append("")
        lines.append("| 审判ID | 医嘱ID | 状态 | 裁决 | 风险等级 |")
        lines.append("|--------|--------|------|------|----------|")
        for r in batch_result.results:
            verdict = r.judge_result.verdict.decision.value if r.judge_result and r.judge_result.verdict else "N/A"
            risk = r.judge_result.risk_level if r.judge_result else "N/A"
            lines.append(f"| {r.trial_id} | {r.order_id} | {r.status.value if r.status else '未知'} | {verdict} | {risk} |")

        return "\n".join(lines)

    def _generate_batch_terminal(self, batch_result: BatchTrialResult) -> str:
        """生成批量审判终端报告"""
        lines = []
        lines.append("=" * 60)
        lines.append("  批量医嘱审判报告")
        lines.append("=" * 60)
        lines.append(f"批次ID: {batch_result.batch_id}")
        lines.append(f"总医嘱数: {batch_result.total_orders}")
        lines.append(f"成功: {batch_result.successful_trials} | 失败: {batch_result.failed_trials} | 超时: {batch_result.timed_out_trials}")
        lines.append(f"成功率: {batch_result.success_rate():.1f}%")
        lines.append("")
        lines.append("结果汇总:")
        for r in batch_result.results:
            verdict = r.judge_result.verdict.decision.value if r.judge_result and r.judge_result.verdict else "N/A"
            lines.append(f"  [{r.trial_id}] {r.order_id} -> {verdict}")
        lines.append("=" * 60)
        return "\n".join(lines)
