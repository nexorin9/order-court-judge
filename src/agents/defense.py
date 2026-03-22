"""辩护方 Agent - 提供临床合理性依据，进行专业辩护性论证"""
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime

from ..models.evidence import Evidence, EvidenceBundle, EvidenceSeverity
from ..models.order import Order
from ..models.patient import Patient

logger = logging.getLogger(__name__)


@dataclass
class DefenseResult:
    """辩护方审判结果"""
    order_id: str
    patient_id: str

    # 开场陈述
    opening_statement: str = ""

    # 证据列表（结构化）
    evidence_list: list[Evidence] = field(default_factory=list)

    # 证据包
    evidence_bundle: EvidenceBundle | None = None

    # 合理性论证
    defense_arguments: list[str] = field(default_factory=list)

    # 结案陈词
    closing_statement: str = ""

    # 总体评分（正值表示支持）
    total_defense_score: float = 0.0

    # 支持性证据计数
    strong_support_count: int = 0
    moderate_support_count: int = 0

    # 元信息
    model_used: str | None = None
    tokens_used: int = 0

    def has_strong_support(self) -> bool:
        """是否有强力支持证据"""
        return self.strong_support_count > 0

    def has_moderate_support(self) -> bool:
        """是否有中等支持证据"""
        return self.moderate_support_count > 0


class DefenseAgent:
    """
    辩护方 Agent - 扮演辩护律师角色

    职责：
    1. 提临床合理性和受益证据
    2. 生成专业、辩护性的论证
    3. 反驳起诉方的不利证据
    4. 给出结案陈词
    """

    # 辩护方开场白模板
    OPENING_TEMPLATE = """【法庭开庭 - 辩护方陈述】

案号：{order_id}
被告：{item_name}
辩护药师：AI辩护方

尊敬的法庭：

本席作为辩护方，就上述医嘱提出辩护意见。

【案情概述】
患者：{patient_name}（ID: {patient_id}）
诊断：{diagnosis}
医嘱内容：{item_name} {dosage}{dosage_unit} {route} {frequency}
开嘱医生：{doctor_name}

经过专业评估，本席提出以下辩护意见：

"""

    # 合理性论证模板
    DEFENSE_ARGUMENT_TEMPLATE = """【辩护证据{index}】{title}
- 证据类型：{evidence_type}
- 支持程度：{support_level}
- 评分：{score}
- 详细描述：{description}
- 来源：{source}{source_reference}
"""

    # 反驳模板
    REBUTTAL_TEMPLATE = """【反驳起诉方证据 {prosecution_evidence_id}】
- 起诉方主张：{prosecution_claim}
- 辩护方回应：{rebuttal}
- 依据：{basis}
"""

    # 结案陈词模板
    CLOSING_TEMPLATE = """【辩护方结案陈词】

综合以上{defense_count}项辩护证据，本席认为：

{summary}

【辩护结论】
支持评分：{total_score:.1f}（正分表示支持，越高越合理）
强力支持证据：{strong_count}项
中等支持证据：{moderate_count}项

根据临床药学指南、药品说明书及循证医学证据，
本席建议：{recommendation}

辩护证据清册：{evidence_ids}

---
本陈述书由 AI辩护方 基于临床证据规则生成
生成时间：{timestamp}
"""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-opus-4-5",
        mock_mode: bool = True
    ):
        """
        初始化辩护方 Agent

        Args:
            api_key: Anthropic API 密钥
            model: 使用的模型
            mock_mode: 是否使用模拟模式（无API密钥时）
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model
        self.mock_mode = mock_mode or not self.api_key

        if self.mock_mode:
            logger.warning("辩护方 Agent 运行于模拟模式，未检测到有效 API 密钥")
        else:
            logger.info(f"辩护方 Agent 初始化，使用模型: {self.model}")

    def defend(
        self,
        order: Order,
        patient: Patient,
        evidence_bundle: EvidenceBundle,
        related_orders: list[Order] | None = None,
        prosecution_evidence: list[Evidence] | None = None
    ) -> DefenseResult:
        """
        执行辩护方职责

        Args:
            order: 待审判医嘱
            patient: 患者信息
            evidence_bundle: 证据包
            related_orders: 相关医嘱列表
            prosecution_evidence: 起诉方证据列表（用于反驳）

        Returns:
            DefenseResult: 辩护方审判结果
        """
        logger.info(f"辩护方开始工作: order={order.order_id}")

        result = DefenseResult(
            order_id=order.order_id,
            patient_id=patient.patient_id
        )

        # 提取证据
        result.evidence_list = evidence_bundle.evidences
        result.evidence_bundle = evidence_bundle

        # 计算统计数据
        result.total_defense_score = evidence_bundle.total_score
        result.strong_support_count = evidence_bundle.severity_summary.get("critical", 0) + \
                                      evidence_bundle.severity_summary.get("high", 0)
        result.moderate_support_count = evidence_bundle.severity_summary.get("moderate", 0)

        if self.mock_mode:
            return self._generate_mock_defense(order, patient, result, prosecution_evidence)

        # 生成真实 LLM 响应
        return self._generate_llm_defense(order, patient, result)

    def _generate_mock_defense(
        self,
        order: Order,
        patient: Patient,
        result: DefenseResult,
        prosecution_evidence: list[Evidence] | None = None
    ) -> DefenseResult:
        """生成模拟辩护（无API密钥时）"""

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

        # 生成辩护论证
        result.defense_arguments = []
        for i, evidence in enumerate(result.evidence_list, 1):
            support_level = self._get_support_level(evidence.severity)
            argument = self.DEFENSE_ARGUMENT_TEMPLATE.format(
                index=i,
                title=evidence.title,
                evidence_type=evidence.evidence_type.value,
                support_level=support_level,
                score=evidence.score,
                description=evidence.description,
                source=evidence.source or "",
                source_reference=f" - {evidence.source_reference}" if evidence.source_reference else ""
            )
            result.defense_arguments.append(argument)

        # 生成反驳（如有起诉方证据）
        if prosecution_evidence:
            rebuttal_section = "\n【辩护方对起诉方证据的反驳】\n"
            for ev in prosecution_evidence[:3]:  # 最多反驳3项
                rebuttal = self._generate_mock_rebuttal(ev)
                rebuttal_section += rebuttal + "\n"
            result.defense_arguments.append(rebuttal_section)

        # 生成结案陈词
        summary = self._generate_mock_summary(result)
        recommendation = self._get_mock_recommendation(result)

        evidence_ids = ", ".join([e.evidence_id for e in result.evidence_list[:5]])
        if len(result.evidence_list) > 5:
            evidence_ids += f" 等共{len(result.evidence_list)}项"

        result.closing_statement = self.CLOSING_TEMPLATE.format(
            defense_count=len(result.evidence_list),
            summary=summary,
            total_score=result.total_defense_score,
            strong_count=result.strong_support_count,
            moderate_count=result.moderate_support_count,
            recommendation=recommendation,
            evidence_ids=evidence_ids,
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        result.model_used = "mock"
        logger.info(f"模拟辩护完成: order={order.order_id}, 证据数={len(result.evidence_list)}")

        return result

    def _generate_llm_defense(
        self,
        order: Order,
        patient: Patient,
        result: DefenseResult
    ) -> DefenseResult:
        """使用 LLM 生成辩护"""

        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=self.api_key)
        except Exception as e:
            logger.warning(f"无法初始化 Anthropic 客户端: {e}，降级为模拟模式")
            return self._generate_mock_defense(order, patient, result, None)

        # 构建证据摘要
        evidence_summary = self._build_evidence_summary(result.evidence_list)

        # 构建 prompt
        prompt = self._build_defense_prompt(order, patient, evidence_summary)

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

            logger.info(f"LLM 辩护完成: order={order.order_id}, tokens={result.tokens_used}")

        except Exception as e:
            logger.warning(f"LLM 调用失败: {e}，降级为模拟模式")
            return self._generate_mock_defense(order, patient, result, None)

        return result

    def _build_evidence_summary(self, evidences: list[Evidence]) -> str:
        """构建证据摘要文本"""
        if not evidences:
            return "无明显支持证据"

        lines = []
        for i, ev in enumerate(evidences, 1):
            support_label = self._get_support_level(ev.severity)
            lines.append(
                f"{i}. [{support_label}] {ev.title}\n"
                f"   描述: {ev.description}\n"
                f"   来源: {ev.source or '未知'}"
            )

        return "\n".join(lines)

    def _build_defense_prompt(
        self,
        order: Order,
        patient: Patient,
        evidence_summary: str
    ) -> str:
        """构建辩护 prompt"""

        prompt = f"""你是一位专业的医院临床药学辩护方法律顾问。你的职责是基于临床证据对医嘱进行辩护性审查。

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

【临床支持证据】
{evidence_summary}

【你的任务】
作为辩护方，你需要：

1. **开场陈述**（已由系统生成）
2. **逐项论证合理性**：对每项证据进行专业辩护性论证
3. **反驳不利证据**：如有可能，提供相反的临床依据
4. **结案陈词**：总结辩护意见，给出支持评级和建议

【语气要求】
- 专业、严谨、具有临床药学的权威性
- 辩护性明确，用证据说话
- 引用具体的指南、文献和临床经验

【输出格式】
生成一段专业的结案陈词，包含：
- 辩护总结（3-5句话）
- 支持评级（strong/moderate/limited）
- 具体建议（维持原方案/增加监测/继续观察等）

请直接输出结案陈词内容，不要包含额外解释。"""
        return prompt

    def _generate_mock_rebuttal(self, prosecution_evidence: Evidence) -> str:
        """生成对起诉方证据的模拟反驳"""
        # 常见的反驳理由
        rebuttal_bases = [
            "该用药方案符合《中国药典》和药品说明书的指导范围",
            "在密切监测下，该剂量在患者可耐受范围内",
            "临床指南允许在该特定情况下使用",
            "患者知情同意并理解潜在风险",
            "当前诊断需要使用该药物进行治疗"
        ]
        import random
        basis = random.choice(rebuttal_bases)

        return self.REBUTTAL_TEMPLATE.format(
            prosecution_evidence_id=prosecution_evidence.evidence_id,
            prosecution_claim=prosecution_evidence.title,
            rebuttal=f"辩护方认为：{prosecution_evidence.description}",
            basis=basis
        )

    def _generate_mock_summary(self, result: DefenseResult) -> str:
        """生成模拟总结"""
        if result.strong_support_count > 0:
            return (
                f"本席认为，该医嘱具有{result.strong_support_count}项强力支持证据，"
                f"包括明确的临床指征、指南推荐等。支持评分达到{result.total_defense_score:.1f}分，"
                f"用药方案合理，应当维持。"
            )
        elif result.moderate_support_count > 0:
            return (
                f"本席认为，该医嘱具有{result.moderate_support_count}项中等支持证据，"
                f"临床有一定依据。支持评分为{result.total_defense_score:.1f}分，"
                f"建议维持方案但需加强监测。"
            )
        elif result.evidence_list:
            return (
                f"本席认为，该医嘱有一定的支持证据，共{len(result.evidence_list)}项，"
                f"支持评分为{result.total_defense_score:.1f}分，建议继续观察。"
            )
        else:
            return "本席审查后未发现明确的支持证据，但用药方案尚在合理范围内，建议常规监测。"

    def _get_mock_recommendation(self, result: DefenseResult) -> str:
        """获取模拟建议"""
        if result.strong_support_count > 0:
            return "维持原医嘱方案，该用药合理且必要"
        elif result.moderate_support_count > 0:
            return "维持原方案，加强用药监测"
        elif result.evidence_list:
            return "建议继续观察，按常规监测"
        else:
            return "建议常规监测，暂不调整"

    def _get_support_level(self, severity: EvidenceSeverity) -> str:
        """获取支持程度文本"""
        severity_map = {
            EvidenceSeverity.CRITICAL: "强力支持",
            EvidenceSeverity.HIGH: "支持",
            EvidenceSeverity.MODERATE: "中等支持",
            EvidenceSeverity.LOW: "有限支持",
            EvidenceSeverity.INFO: "参考信息"
        }
        return severity_map.get(severity, "未知")
