"""审判上下文构建器 - 构建完整的审判上下文"""
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..agents.defense import DefenseResult
from ..agents.judge import JudgeResult
from ..agents.prosecutor import ProsecutionResult
from ..models.evidence import Evidence, EvidenceBundle
from ..models.order import Order
from ..models.patient import Patient

logger = logging.getLogger(__name__)


@dataclass
class TrialPhase:
    """审判阶段信息"""
    phase_name: str
    start_time: datetime
    end_time: datetime | None = None
    status: str = "pending"  # pending, in_progress, completed, failed
    notes: str = ""

    def duration_seconds(self) -> float | None:
        """计算阶段耗时（秒）"""
        if self.end_time and self.start_time:
            return (self.end_time - self.start_time).total_seconds()
        return None


@dataclass
class ProsecutionViewpoint:
    """起诉方观点摘要"""
    order_id: str
    patient_id: str

    # 开场陈述
    opening_statement: str = ""

    # 风险证据摘要
    evidence_summary: str = ""
    evidence_count: int = 0
    critical_count: int = 0
    high_risk_count: int = 0

    # 风险论证
    risk_arguments: list[str] = field(default_factory=list)

    # 结案陈词
    closing_statement: str = ""

    # 评分
    total_risk_score: float = 0.0

    # 模型信息
    model_used: str | None = None


@dataclass
class DefenseViewpoint:
    """辩护方观点摘要"""
    order_id: str
    patient_id: str

    # 开场陈述
    opening_statement: str = ""

    # 合理性证据摘要
    evidence_summary: str = ""
    evidence_count: int = 0
    strong_support_count: int = 0
    moderate_support_count: int = 0

    # 辩护论证
    defense_arguments: list[str] = field(default_factory=list)

    # 结案陈词
    closing_statement: str = ""

    # 评分
    total_defense_score: float = 0.0

    # 模型信息
    model_used: str | None = None


@dataclass
class CaseInfo:
    """案件基本信息"""
    order_id: str
    patient_id: str

    # 医嘱信息
    item_name: str
    dosage: float | None = None
    dosage_unit: str | None = None
    route: str | None = None
    frequency: str | None = None
    diagnosis: str | None = None
    indication: str | None = None
    doctor_name: str = ""

    # 患者信息
    patient_name: str = ""
    patient_age: int = 0
    patient_gender: str = ""
    allergies: list[str] = field(default_factory=list)
    comorbidities: list[str] = field(default_factory=list)

    # 特殊状态
    is_elderly: bool = False
    is_pediatric: bool = False
    is_pregnant: bool = False
    liver_function: str | None = None
    kidney_function: str | None = None


@dataclass
class TrialContext:
    """
    审判上下文 - 整合完整审判所需的所有信息

    用于在审判过程中传递和共享数据，确保各 Agent 之间信息一致。
    """

    # 元信息
    context_id: str
    created_at: datetime = field(default_factory=datetime.now)

    # 案件信息
    case_info: CaseInfo | None = None

    # 审判阶段
    phases: dict[str, TrialPhase] = field(default_factory=dict)

    # 原始数据
    order: Order | None = None
    patient: Patient | None = None
    related_orders: list[Order] = field(default_factory=list)

    # 起诉方
    prosecution_result: ProsecutionResult | None = None
    prosecution_viewpoint: ProsecutionViewpoint | None = None

    # 辩护方
    defense_result: DefenseResult | None = None
    defense_viewpoint: DefenseViewpoint | None = None

    # 法官
    judge_result: JudgeResult | None = None

    # 证据包
    evidence_bundle: EvidenceBundle | None = None

    # 上下文状态
    is_complete: bool = False
    validation_errors: list[str] = field(default_factory=list)

    # 扩展字段
    extra: dict[str, Any] = field(default_factory=dict)

    def build_from_data(
        self,
        order: Order,
        patient: Patient,
        related_orders: list[Order] | None = None
    ) -> "TrialContext":
        """
        从原始数据构建案件信息

        Args:
            order: 医嘱数据
            patient: 患者数据
            related_orders: 相关医嘱列表

        Returns:
            self: 返回自身以支持链式调用
        """
        self.order = order
        self.patient = patient
        self.related_orders = related_orders or []

        # 构建案件信息
        self.case_info = CaseInfo(
            order_id=order.order_id,
            patient_id=patient.patient_id,
            item_name=order.item_name,
            dosage=order.dosage,
            dosage_unit=order.dosage_unit,
            route=order.route,
            frequency=order.frequency,
            diagnosis=order.diagnosis or patient.diagnosis,
            indication=order.indication,
            doctor_name=order.doctor_name,
            patient_name=patient.name,
            patient_age=patient.age,
            patient_gender=patient.gender,
            allergies=patient.allergies,
            comorbidities=patient.comorbidities,
            is_elderly=patient.is_elderly,
            is_pediatric=patient.is_pediatric,
            is_pregnant=patient.is_pregnant,
            liver_function=patient.liver_function,
            kidney_function=patient.kidney_function
        )

        logger.info(f"案件信息构建完成: order={order.order_id}, patient={patient.patient_id}")
        return self

    def integrate_prosecution(self, result: ProsecutionResult) -> "TrialContext":
        """
        整合起诉方结果

        Args:
            result: 起诉方审判结果

        Returns:
            self: 返回自身以支持链式调用
        """
        self.prosecution_result = result

        # 构建起诉方观点摘要
        self.prosecution_viewpoint = ProsecutionViewpoint(
            order_id=result.order_id,
            patient_id=result.patient_id,
            opening_statement=result.opening_statement,
            evidence_summary=self._build_evidence_summary(result.evidence_list),
            evidence_count=len(result.evidence_list),
            critical_count=result.critical_count,
            high_risk_count=result.high_risk_count,
            risk_arguments=result.risk_arguments,
            closing_statement=result.closing_statement,
            total_risk_score=result.total_risk_score,
            model_used=result.model_used
        )

        # 记录起诉阶段
        self._record_phase("prosecution", result)

        logger.info(f"起诉方观点整合完成: order={result.order_id}, 证据数={len(result.evidence_list)}")
        return self

    def integrate_defense(self, result: DefenseResult) -> "TrialContext":
        """
        整合辩护方结果

        Args:
            result: 辩护方审判结果

        Returns:
            self: 返回自身以支持链式调用
        """
        self.defense_result = result

        # 构建辩护方观点摘要
        self.defense_viewpoint = DefenseViewpoint(
            order_id=result.order_id,
            patient_id=result.patient_id,
            opening_statement=result.opening_statement,
            evidence_summary=self._build_evidence_summary(result.evidence_list),
            evidence_count=len(result.evidence_list),
            strong_support_count=result.strong_support_count,
            moderate_support_count=result.moderate_support_count,
            defense_arguments=result.defense_arguments,
            closing_statement=result.closing_statement,
            total_defense_score=result.total_defense_score,
            model_used=result.model_used
        )

        # 记录辩护阶段
        self._record_phase("defense", result)

        logger.info(f"辩护方观点整合完成: order={result.order_id}, 证据数={len(result.evidence_list)}")
        return self

    def integrate_judge(self, result: JudgeResult) -> "TrialContext":
        """
        整合法官结果

        Args:
            result: 法官审判结果

        Returns:
            self: 返回自身以支持链式调用
        """
        self.judge_result = result

        # 记录裁决阶段
        self._record_phase("judgment", result)

        logger.info(f"法官结果整合完成: order={result.order_id}")
        return self

    def _record_phase(self, phase_name: str, result: Any) -> None:
        """记录审判阶段信息"""
        if phase_name not in self.phases:
            self.phases[phase_name] = TrialPhase(
                phase_name=phase_name,
                start_time=datetime.now(),
                status="completed"
            )
            self.phases[phase_name].end_time = datetime.now()

    def _build_evidence_summary(self, evidences: list[Evidence]) -> str:
        """构建证据摘要文本"""
        if not evidences:
            return "无证据"

        lines = []
        for i, ev in enumerate(evidences[:5], 1):
            lines.append(f"{i}. [{ev.severity.value}] {ev.title}")

        if len(evidences) > 5:
            lines.append(f"... 共{len(evidences)}项证据")

        return "\n".join(lines)

    def format_for_judge(self) -> str:
        """
        格式化上下文供法官使用

        Returns:
            str: 格式化的审判上下文文本
        """
        if not self.case_info:
            return "错误：缺少案件信息"

        lines = [
            "=" * 60,
            "【审判上下文摘要】",
            "=" * 60,
            "",
            "【案件基本信息】",
            f"医嘱ID: {self.case_info.order_id}",
            f"患者ID: {self.case_info.patient_id}",
            f"药品: {self.case_info.item_name}",
            f"剂量: {self.case_info.dosage or 'N/A'}{self.case_info.dosage_unit or ''}",
            f"频率: {self.case_info.frequency or 'N/A'}",
            f"途径: {self.case_info.route or 'N/A'}",
            f"诊断: {self.case_info.diagnosis or 'N/A'}",
            f"开嘱医生: {self.case_info.doctor_name}",
            "",
            "【患者信息】",
            f"姓名: {self.case_info.patient_name}",
            f"年龄: {self.case_info.patient_age}岁",
            f"性别: {self.case_info.patient_gender}",
            f"过敏史: {', '.join(self.case_info.allergies) if self.case_info.allergies else '无'}",
            f"基础疾病: {', '.join(self.case_info.comorbidities) if self.case_info.comorbidities else '无'}",
            "",
        ]

        # 起诉方观点
        if self.prosecution_viewpoint:
            lines.extend([
                "【起诉方观点】",
                f"风险评分: {self.prosecution_viewpoint.total_risk_score:.1f}",
                f"严重问题: {self.prosecution_viewpoint.critical_count}项",
                f"高风险问题: {self.prosecution_viewpoint.high_risk_count}项",
                f"证据数量: {self.prosecution_viewpoint.evidence_count}",
                "",
                "起诉方结案陈词:",
                self.prosecution_viewpoint.closing_statement or "（无）",
                "",
            ])

        # 辩护方观点
        if self.defense_viewpoint:
            lines.extend([
                "【辩护方观点】",
                f"支持评分: {self.defense_viewpoint.total_defense_score:.1f}",
                f"强力支持: {self.defense_viewpoint.strong_support_count}项",
                f"中等支持: {self.defense_viewpoint.moderate_support_count}项",
                f"证据数量: {self.defense_viewpoint.evidence_count}",
                "",
                "辩护方结案陈词:",
                self.defense_viewpoint.closing_statement or "（无）",
                "",
            ])

        # 法官参考（如有）
        if self.judge_result:
            lines.extend([
                "【法官分析】",
                f"风险等级: {self.judge_result.risk_level}",
                f"裁决摘要: {self.judge_result.summary}",
                "",
            ])

        lines.append("=" * 60)

        return "\n".join(lines)

    def format_full_context(self) -> str:
        """
        格式化完整审判上下文

        Returns:
            str: 完整的审判上下文文本
        """
        if not self.case_info:
            return "错误：缺少案件信息"

        lines = [
            "=" * 60,
            "【完整审判上下文】",
            "=" * 60,
            f"上下文ID: {self.context_id}",
            f"创建时间: {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
        ]

        # 案件信息
        lines.extend([
            "-" * 40,
            "【案件信息】",
            "-" * 40,
            f"医嘱ID: {self.case_info.order_id}",
            f"患者ID: {self.case_info.patient_id}",
            f"药品名称: {self.case_info.item_name}",
            f"剂量: {self.case_info.dosage or 'N/A'} {self.case_info.dosage_unit or ''}",
            f"给药途径: {self.case_info.route or 'N/A'}",
            f"给药频率: {self.case_info.frequency or 'N/A'}",
            f"诊断: {self.case_info.diagnosis or 'N/A'}",
            f"用药目的: {self.case_info.indication or 'N/A'}",
            f"开嘱医生: {self.case_info.doctor_name}",
            "",
            f"患者姓名: {self.case_info.patient_name}",
            f"患者年龄: {self.case_info.patient_age}岁",
            f"患者性别: {self.case_info.patient_gender}",
            f"过敏史: {', '.join(self.case_info.allergies) if self.case_info.allergies else '无'}",
            f"基础疾病: {', '.join(self.case_info.comorbidities) if self.case_info.comorbidities else '无'}",
            f"特殊状态: {self._get_patient_special_status()}",
            "",
        ])

        # 起诉方完整观点
        if self.prosecution_result:
            lines.extend([
                "-" * 40,
                "【起诉方 - 完整陈述】",
                "-" * 40,
                self.prosecution_result.opening_statement or "（无开场陈述）",
                "",
            ])
            if self.prosecution_result.risk_arguments:
                lines.append("【风险论证】")
                for arg in self.prosecution_result.risk_arguments:
                    lines.append(arg)
                lines.append("")
            lines.extend([
                self.prosecution_result.closing_statement or "（无结案陈词）",
                "",
                f"风险评分: {self.prosecution_result.total_risk_score:.1f}",
                f"使用模型: {self.prosecution_result.model_used or 'N/A'}",
                "",
            ])

        # 辩护方完整观点
        if self.defense_result:
            lines.extend([
                "-" * 40,
                "【辩护方 - 完整陈述】",
                "-" * 40,
                self.defense_result.opening_statement or "（无开场陈述）",
                "",
            ])
            if self.defense_result.defense_arguments:
                lines.append("【辩护论证】")
                for arg in self.defense_result.defense_arguments:
                    lines.append(arg)
                lines.append("")
            lines.extend([
                self.defense_result.closing_statement or "（无结案陈词）",
                "",
                f"支持评分: {self.defense_result.total_defense_score:.1f}",
                f"使用模型: {self.defense_result.model_used or 'N/A'}",
                "",
            ])

        # 法官裁决
        if self.judge_result:
            lines.extend([
                "-" * 40,
                "【法官 - 裁决】",
                "-" * 40,
                self.judge_result.opening_statement or "（无开场陈述）",
                "",
                self.judge_result.detailed_reasoning or "（无详细推理）",
                "",
                self.judge_result.closing_statement or "（无结案陈词）",
                "",
                f"风险等级: {self.judge_result.risk_level}",
                f"裁决摘要: {self.judge_result.summary}",
                "",
            ])

        # 审判阶段信息
        if self.phases:
            lines.extend([
                "-" * 40,
                "【审判阶段】",
                "-" * 40,
            ])
            for name, phase in self.phases.items():
                duration = phase.duration_seconds()
                duration_str = f"{duration:.1f}秒" if duration else "进行中"
                lines.append(f"{name}: {phase.status} ({duration_str})")
            lines.append("")

        lines.append("=" * 60)

        return "\n".join(lines)

    def _get_patient_special_status(self) -> str:
        """获取患者特殊状态描述"""
        statuses = []
        if self.case_info.is_elderly:
            statuses.append("老年患者")
        if self.case_info.is_pediatric:
            statuses.append("儿童患者")
        if self.case_info.is_pregnant:
            statuses.append("妊娠期")
        if self.case_info.liver_function and self.case_info.liver_function != "normal":
            statuses.append(f"肝功能{self.case_info.liver_function}")
        if self.case_info.kidney_function and self.case_info.kidney_function != "normal":
            statuses.append(f"肾功能{self.case_info.kidney_function}")
        return ", ".join(statuses) if statuses else "无特殊"

    def validate(self) -> bool:
        """
        验证上下文完整性和一致性

        Returns:
            bool: 验证是否通过
        """
        self.validation_errors = []

        # 检查基本数据
        if not self.order:
            self.validation_errors.append("缺少医嘱数据")
        if not self.patient:
            self.validation_errors.append("缺少患者数据")
        if not self.case_info:
            self.validation_errors.append("缺少案件信息")

        # 检查数据一致性
        if self.order and self.patient and self.order.patient_id != self.patient.patient_id:
            self.validation_errors.append(
                f"医嘱与患者ID不匹配: order.patient_id={self.order.patient_id}, "
                f"patient.patient_id={self.patient.patient_id}"
            )

        # 检查审判完整性
        if not self.prosecution_result:
            self.validation_errors.append("缺少起诉方结果")
        if not self.defense_result:
            self.validation_errors.append("缺少辩护方结果")
        if not self.judge_result:
            self.validation_errors.append("缺少法官结果")

        # 检查双方观点一致性
        if self.prosecution_result and self.prosecution_viewpoint and self.prosecution_result.order_id != self.prosecution_viewpoint.order_id:
            self.validation_errors.append("起诉方结果与观点order_id不一致")

        if self.defense_result and self.defense_viewpoint and self.defense_result.order_id != self.defense_viewpoint.order_id:
            self.validation_errors.append("辩护方结果与观点order_id不一致")

        is_valid = len(self.validation_errors) == 0
        if is_valid:
            self.is_complete = True
            logger.info(f"审判上下文验证通过: context_id={self.context_id}")
        else:
            logger.warning(
                f"审判上下文验证失败: context_id={self.context_id}, "
                f"errors={self.validation_errors}"
            )

        return is_valid

    def get_trial_summary(self) -> dict[str, Any]:
        """
        获取审判摘要字典

        Returns:
            Dict: 审判摘要
        """
        return {
            "context_id": self.context_id,
            "order_id": self.case_info.order_id if self.case_info else None,
            "patient_id": self.case_info.patient_id if self.case_info else None,
            "item_name": self.case_info.item_name if self.case_info else None,
            "is_complete": self.is_complete,
            "has_prosecution": self.prosecution_result is not None,
            "has_defense": self.defense_result is not None,
            "has_judgment": self.judge_result is not None,
            "risk_score": (
                self.prosecution_result.total_risk_score
                if self.prosecution_result else None
            ),
            "defense_score": (
                self.defense_result.total_defense_score
                if self.defense_result else None
            ),
            "risk_level": (
                self.judge_result.risk_level
                if self.judge_result else None
            ),
            "verdict": (
                self.judge_result.verdict.decision.value
                if self.judge_result and self.judge_result.verdict else None
            ),
            "validation_errors": self.validation_errors,
        }

    def __str__(self) -> str:
        """字符串表示"""
        status = "完整" if self.is_complete else "不完整"
        parts = [f"TrialContext({self.context_id}, {status})"]

        if self.case_info:
            parts.append(f"case={self.case_info.order_id}")

        if self.prosecution_result:
            parts.append(f"prosecution={self.prosecution_result.total_risk_score:.1f}")

        if self.defense_result:
            parts.append(f"defense={self.defense_result.total_defense_score:.1f}")

        if self.judge_result:
            parts.append(f"risk={self.judge_result.risk_level}")

        return " | ".join(parts)
