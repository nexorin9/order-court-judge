"""起诉方 Agent - 列举用药风险证据，进行法律推理式指控"""
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime

from ..models.evidence import Evidence, EvidenceBundle, EvidenceSeverity
from ..models.order import Order
from ..models.patient import Patient

logger = logging.getLogger(__name__)


@dataclass
class ProsecutionResult:
    """起诉方审判结果"""
    order_id: str
    patient_id: str

    # 开场陈述
    opening_statement: str = ""

    # 证据列表（结构化）
    evidence_list: list[Evidence] = field(default_factory=list)

    # 证据包
    evidence_bundle: EvidenceBundle | None = None

    # 风险论证
    risk_arguments: list[str] = field(default_factory=list)

    # 结案陈词
    closing_statement: str = ""

    # 总体评分
    total_risk_score: float = 0.0

    # 严重问题计数
    critical_count: int = 0
    high_risk_count: int = 0

    # 元信息
    model_used: str | None = None
    tokens_used: int = 0

    def has_critical_issues(self) -> bool:
        """是否有严重问题"""
        return self.critical_count > 0

    def has_high_risk_issues(self) -> bool:
        """是否有高风险问题"""
        return self.high_risk_count > 0


class ProsecutorAgent:
    """
    起诉方 Agent - 扮演原告律师角色

    职责：
    1. 从证据中提取风险点
    2. 生成严肃、指控性的风险论证
    3. 列举不利证据
    4. 给出结案陈词
    """

    # 起诉方开场白模板
    OPENING_TEMPLATE = """【法庭开庭 - 起诉方陈述】

案号：{order_id}
被告：{item_name}
原告药师：AI起诉方

尊敬的法庭：

本席代表患者用药安全利益，就上述医嘱提出起诉。

【案情概述】
患者：{patient_name}（ID: {patient_id}）
诊断：{diagnosis}
医嘱内容：{item_name} {dosage}{dosage_unit} {route} {frequency}
开嘱医生：{doctor_name}

经过举证调查，本席发现以下问题：

"""

    # 风险论证模板
    RISK_ARGUMENT_TEMPLATE = """【证据{index}】{title}
- 证据类型：{evidence_type}
- 严重程度：{severity}
- 评分：{score}
- 详细描述：{description}
- 来源：{source}{source_reference}
"""

    # 结案陈词模板
    CLOSING_TEMPLATE = """【起诉方结案陈词】

综合以上{evidence_count}项证据，本席认为：

{summary}

【指控结论】
风险评分：{total_score:.1f}（负分表示风险，越低越危险）
严重问题：{critical_count}项
高风险问题：{high_risk_count}项

根据《处方管理办法》、《药品管理法》及临床药学规范，
本席建议：{recommendation}

证据清册：{evidence_ids}

---
本陈述书由 AI起诉方 基于证据规则生成
生成时间：{timestamp}
"""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-opus-4-5",
        mock_mode: bool = True
    ):
        """
        初始化起诉方 Agent

        Args:
            api_key: Anthropic API 密钥
            model: 使用的模型
            mock_mode: 是否使用模拟模式（无API密钥时）
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model
        self.mock_mode = mock_mode or not self.api_key

        if self.mock_mode:
            logger.warning("起诉方 Agent 运行于模拟模式，未检测到有效 API 密钥")
        else:
            logger.info(f"起诉方 Agent 初始化，使用模型: {self.model}")

    def prosecute(
        self,
        order: Order,
        patient: Patient,
        evidence_bundle: EvidenceBundle,
        related_orders: list[Order] | None = None
    ) -> ProsecutionResult:
        """
        执行起诉方职责

        Args:
            order: 待审判医嘱
            patient: 患者信息
            evidence_bundle: 证据包
            related_orders: 相关医嘱列表

        Returns:
            ProsecutionResult: 起诉方审判结果
        """
        logger.info(f"起诉方开始工作: order={order.order_id}")

        result = ProsecutionResult(
            order_id=order.order_id,
            patient_id=patient.patient_id
        )

        # 提取证据
        result.evidence_list = evidence_bundle.evidences
        result.evidence_bundle = evidence_bundle

        # 计算统计数据
        result.total_risk_score = evidence_bundle.total_score
        result.critical_count = evidence_bundle.severity_summary.get("critical", 0)
        result.high_risk_count = evidence_bundle.severity_summary.get("high", 0)

        if self.mock_mode:
            return self._generate_mock_prosecution(order, patient, result)

        # 生成真实 LLM 响应
        return self._generate_llm_prosecution(order, patient, result)

    def _generate_mock_prosecution(
        self,
        order: Order,
        patient: Patient,
        result: ProsecutionResult
    ) -> ProsecutionResult:
        """生成模拟起诉（无API密钥时）"""

        # 构建开场陈述
        diagnosis = order.diagnosis or patient.diagnosis or "未记录"
        result.opening_statement = self.OPENING_TEMPLATE.format(
            order_id=order.order_id,
            item_name=order.item_name,
            patient_name=patient.name or patient.patient_id,
            patient_id=patient.patient_id,
            diagnosis=diagnosis,
            dosage=order.dosage or 0,
            dosage_unit=order.dosage_unit or "",
            route=order.route or "",
            frequency=order.frequency or "",
            doctor_name=order.doctor_name
        )

        # 生成风险论证
        result.risk_arguments = []
        for i, evidence in enumerate(result.evidence_list, 1):
            argument = self.RISK_ARGUMENT_TEMPLATE.format(
                index=i,
                title=evidence.title,
                evidence_type=evidence.evidence_type.value,
                severity=self._get_severity_text(evidence.severity),
                score=evidence.score,
                description=evidence.description,
                source=evidence.source or "",
                source_reference=f" - {evidence.source_reference}" if evidence.source_reference else ""
            )
            result.risk_arguments.append(argument)

        # 生成结案陈词
        summary = self._generate_mock_summary(result)
        recommendation = self._get_mock_recommendation(result)

        evidence_ids = ", ".join([e.evidence_id for e in result.evidence_list[:5]])
        if len(result.evidence_list) > 5:
            evidence_ids += f" 等共{len(result.evidence_list)}项"

        result.closing_statement = self.CLOSING_TEMPLATE.format(
            evidence_count=len(result.evidence_list),
            summary=summary,
            total_score=result.total_risk_score,
            critical_count=result.critical_count,
            high_risk_count=result.high_risk_count,
            recommendation=recommendation,
            evidence_ids=evidence_ids,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        result.model_used = "mock"
        logger.info(f"模拟起诉完成: order={order.order_id}, 证据数={len(result.evidence_list)}")

        return result

    def _generate_llm_prosecution(
        self,
        order: Order,
        patient: Patient,
        result: ProsecutionResult
    ) -> ProsecutionResult:
        """使用 LLM 生成起诉"""

        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=self.api_key)
        except Exception as e:
            logger.warning(f"无法初始化 Anthropic 客户端: {e}，降级为模拟模式")
            return self._generate_mock_prosecution(order, patient, result)

        # 构建证据摘要
        evidence_summary = self._build_evidence_summary(result.evidence_list)

        # 构建 prompt
        prompt = self._build_prosecution_prompt(order, patient, evidence_summary)

        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=2048,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )

            result.opening_statement = self.OPENING_TEMPLATE.format(
                order_id=order.order_id,
                item_name=order.item_name,
                patient_name=patient.name or patient.patient_id,
                patient_id=patient.patient_id,
                diagnosis=order.diagnosis or patient.diagnosis or "未记录",
                dosage=order.dosage or 0,
                dosage_unit=order.dosage_unit or "",
                route=order.route or "",
                frequency=order.frequency or "",
                doctor_name=order.doctor_name
            )

            # 解析 LLM 响应
            llm_content = response.content[0].text if response.content else ""
            result.closing_statement = llm_content
            result.model_used = self.model
            result.tokens_used = response.usage.input_tokens + response.usage.output_tokens

            logger.info(f"LLM 起诉完成: order={order.order_id}, tokens={result.tokens_used}")

        except Exception as e:
            logger.warning(f"LLM 调用失败: {e}，降级为模拟模式")
            return self._generate_mock_prosecution(order, patient, result)

        return result

    def _build_evidence_summary(self, evidences: list[Evidence]) -> str:
        """构建证据摘要文本"""
        if not evidences:
            return "无明显风险证据"

        lines = []
        for i, ev in enumerate(evidences, 1):
            severity_label = self._get_severity_text(ev.severity)
            lines.append(
                f"{i}. [{severity_label}] {ev.title}\n"
                f"   描述: {ev.description}\n"
                f"   来源: {ev.source or '未知'}"
            )

        return "\n".join(lines)

    def _build_prosecution_prompt(
        self,
        order: Order,
        patient: Patient,
        evidence_summary: str
    ) -> str:
        """构建起诉 prompt"""

        prompt = f"""你是一位严肃的医院药学起诉方法律顾问。你的职责是基于证据对医嘱进行指控性审查。

【案件信息】
- 医嘱ID: {order.order_id}
- 药品: {order.item_name}
- 剂量: {order.dosage}{order.dosage_unit}
- 频率: {order.frequency}
- 途径: {order.route}
- 患者: {patient.name or patient.patient_id}
- 年龄: {patient.age}岁
- 诊断: {order.diagnosis or patient.diagnosis or '未记录'}
- 过敏史: {', '.join(patient.allergies) if patient.allergies else '无'}

【提取的风险证据】
{evidence_summary}

【你的任务】
作为起诉方，你需要：

1. **开场陈述**（已由系统生成）
2. **逐项论证风险**：对每项证据进行法律推理式的风险论证
3. **结案陈词**：总结指控，给出风险评级和建议

【语气要求】
- 严肃、正式、具有法律文书的严谨性
- 指控性明确，但不夸张
- 引用具体的证据和数据

【输出格式】
生成一段专业的结案陈词，包含：
- 风险总结（3-5句话）
- 风险评级（critical/high/moderate/low）
- 具体建议（修改剂量/增加监测/建议替代/拒绝等）

请直接输出结案陈词内容，不要包含额外解释。"""
        return prompt

    def _generate_mock_summary(self, result: ProsecutionResult) -> str:
        """生成模拟总结"""
        if result.critical_count > 0:
            return (
                f"本席认为，该医嘱存在{result.critical_count}项致命性风险问题，"
                f"包括严重超剂量、明确禁忌症等。证据显示风险评分达到{result.total_risk_score:.1f}分，"
                f"风险极高，建议拒绝该医嘱。"
            )
        elif result.high_risk_count > 0:
            return (
                f"本席认为，该医嘱存在{result.high_risk_count}项高风险问题，"
                f"包括剂量偏高、相互作用等。风险评分为{result.total_risk_score:.1f}分，"
                f"建议有条件批准，需密切监测。"
            )
        elif result.evidence_list:
            return (
                f"本席认为，该医嘱存在一定风险，共发现{len(result.evidence_list)}项需关注的问题，"
                f"风险评分为{result.total_risk_score:.1f}分，建议加强监测。"
            )
        else:
            return "本席审查后未发现明显风险证据，但建议持续监测。"

    def _get_mock_recommendation(self, result: ProsecutionResult) -> str:
        """获取模拟建议"""
        if result.critical_count > 0:
            return "拒绝该医嘱，建议重新评估用药方案"
        elif result.high_risk_count > 0:
            return "有条件批准，需降低剂量或增加监测措施"
        elif result.evidence_list:
            return "批准通过，加强用药监测"
        else:
            return "批准通过，按常规监测"

    def _get_severity_text(self, severity: EvidenceSeverity) -> str:
        """获取严重程度文本"""
        severity_map = {
            EvidenceSeverity.CRITICAL: "致命风险",
            EvidenceSeverity.HIGH: "高风险",
            EvidenceSeverity.MODERATE: "中风险",
            EvidenceSeverity.LOW: "低风险",
            EvidenceSeverity.INFO: "信息性"
        }
        return severity_map.get(severity, "未知")
