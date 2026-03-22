"""法官 Agent - 综合双方观点做出最终裁决"""
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from ..models.order import Order
from ..models.patient import Patient
from ..models.verdict import Recommendation, Verdict, VerdictDecision, VerdictReasoning
from .defense import DefenseResult
from .prosecutor import ProsecutionResult

logger = logging.getLogger(__name__)


@dataclass
class JudgeResult:
    """法官审判结果"""
    order_id: str
    patient_id: str

    # 开场陈述
    opening_statement: str = ""

    # 证据权衡分析
    evidence_weights: dict[str, float] = field(default_factory=dict)

    # 综合裁决
    verdict: Verdict | None = None

    # 详细裁决理由
    detailed_reasoning: str = ""

    # 结案陈词
    closing_statement: str = ""

    # 裁决摘要
    summary: str = ""

    # 风险等级
    risk_level: str = "low"

    # 元信息
    model_used: str | None = None
    tokens_used: int = 0


class JudgeAgent:
    """
    法官 Agent - 扮演公正的裁决者角色

    职责：
    1. 分析起诉方和辩护方的证据
    2. 进行证据权重分析
    3. 综合双方观点做出裁决
    4. 生成详细的裁决理由
    """

    # 法官开场白模板
    OPENING_TEMPLATE = """【法庭开庭 - 法官陈述】

案号：{order_id}
被告：{item_name}
审判长：AI法官

各位诉讼参与人：

本席宣布开庭。现在审理关于上述医嘱的用药合理性问题。

【案情概要】
患者：{patient_name}（ID: {patient_id}）
诊断：{diagnosis}
医嘱内容：{item_name} {dosage}{dosage_unit} {route} {frequency}
开嘱医生：{doctor_name}

现在进入法庭调查阶段。

"""

    # 证据权衡模板
    EVIDENCE_WEIGHT_TEMPLATE = """【证据权衡分析】

起诉方风险评分：{prosecution_score:.1f}（负分表示风险）
辩护方支持评分：{defense_score:.1f}（正分表示支持）

净得分：{net_score:.1f}（正值支持用药，负值反对）

起诉方证据分析：
{prosecution_analysis}

辩护方证据分析：
{defense_analysis}

"""

    # 裁决模板
    VERDICT_TEMPLATE = """【法官裁决】

经过全面审查证据、权衡双方论点，本席现宣布裁决如下：

【裁决决定】
{decision}

【风险等级】
{risk_level}

【裁决理由】
{reasoning}

【建议事项】
{recommendations}

"""

    # 结案陈词模板
    CLOSING_TEMPLATE = """【法官结案陈词】

综合起诉方的指控意见和辩护方的辩护意见，
经过审慎分析证据、权衡利弊得失，
本席作出上述裁决。

本案证据清册已归档，裁决生效。

---
本裁决书由 AI法官 基于法律推理框架生成
生成时间：{timestamp}
"""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-opus-4-5",
        mock_mode: bool = True
    ):
        """
        初始化法官 Agent

        Args:
            api_key: Anthropic API 密钥
            model: 使用的模型
            mock_mode: 是否使用模拟模式（无API密钥时）
        """
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model
        self.mock_mode = mock_mode or not self.api_key

        if self.mock_mode:
            logger.warning("法官 Agent 运行于模拟模式，未检测到有效 API 密钥")
        else:
            logger.info(f"法官 Agent 初始化，使用模型: {self.model}")

    def judge(
        self,
        order: Order,
        patient: Patient,
        prosecution_result: ProsecutionResult,
        defense_result: DefenseResult
    ) -> JudgeResult:
        """
        执行法官裁决职责

        Args:
            order: 待审判医嘱
            patient: 患者信息
            prosecution_result: 起诉方审判结果
            defense_result: 辩护方审判结果

        Returns:
            JudgeResult: 法官审判结果
        """
        logger.info(f"法官开始工作: order={order.order_id}")

        result = JudgeResult(
            order_id=order.order_id,
            patient_id=patient.patient_id
        )

        # 计算证据权重
        evidence_weights = self._calculate_evidence_weights(
            prosecution_result, defense_result
        )
        result.evidence_weights = evidence_weights

        if self.mock_mode:
            return self._generate_mock_judgment(
                order, patient, prosecution_result, defense_result, result
            )

        # 生成真实 LLM 响应
        return self._generate_llm_judgment(
            order, patient, prosecution_result, defense_result, result
        )

    def _calculate_evidence_weights(
        self,
        prosecution: ProsecutionResult,
        defense: DefenseResult
    ) -> dict[str, float]:
        """计算证据权重"""
        return {
            "prosecution_weight": 0.5,
            "defense_weight": 0.5,
            "prosecution_score": prosecution.total_risk_score,
            "defense_score": defense.total_defense_score,
            "net_score": defense.total_defense_score - abs(prosecution.total_risk_score),
            "critical_factor": max(prosecution.critical_count, 0),
            "high_risk_factor": max(prosecution.high_risk_count, 0),
            "strong_support_factor": max(defense.strong_support_count, 0)
        }

    def _generate_mock_judgment(
        self,
        order: Order,
        patient: Patient,
        prosecution: ProsecutionResult,
        defense: DefenseResult,
        result: JudgeResult
    ) -> JudgeResult:
        """生成模拟裁决（无API密钥时）"""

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

        # 分析证据
        prosecution_analysis = self._analyze_prosecution_evidence(prosecution)
        defense_analysis = self._analyze_defense_evidence(defense)

        net_score = defense.total_defense_score - abs(prosecution.total_risk_score)

        # 生成证据权衡分析
        evidence_weight_text = self.EVIDENCE_WEIGHT_TEMPLATE.format(
            prosecution_score=prosecution.total_risk_score,
            defense_score=defense.total_defense_score,
            net_score=net_score,
            prosecution_analysis=prosecution_analysis,
            defense_analysis=defense_analysis
        )

        # 确定裁决决定
        decision, reasoning, risk_level, recommendations = self._determine_verdict(
            prosecution, defense, net_score
        )

        # 生成裁决
        verdict_text = self.VERDICT_TEMPLATE.format(
            decision=self._get_decision_text(decision),
            risk_level=risk_level,
            reasoning=reasoning,
            recommendations=recommendations
        )

        # 构建详细推理
        result.detailed_reasoning = evidence_weight_text + verdict_text

        # 生成结案陈词
        result.closing_statement = self.CLOSING_TEMPLATE.format(
            timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )

        # 生成裁决摘要
        result.summary = self._generate_summary(
            decision, risk_level, net_score, prosecution, defense
        )
        result.risk_level = risk_level

        # 构建 Verdict 对象
        result.verdict = self._build_verdict(
            order, patient, prosecution, defense, decision, reasoning, risk_level
        )

        result.model_used = "mock"
        logger.info(f"模拟裁决完成: order={order.order_id}, decision={decision.value}")

        return result

    def _generate_llm_judgment(
        self,
        order: Order,
        patient: Patient,
        prosecution: ProsecutionResult,
        defense: DefenseResult,
        result: JudgeResult
    ) -> JudgeResult:
        """使用 LLM 生成裁决"""

        try:
            from anthropic import Anthropic
            client = Anthropic(api_key=self.api_key)
        except Exception as e:
            logger.warning(f"无法初始化 Anthropic 客户端: {e}，降级为模拟模式")
            return self._generate_mock_judgment(
                order, patient, prosecution, defense, result
            )

        # 构建 prompt
        prompt = self._build_judgment_prompt(
            order, patient, prosecution, defense
        )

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

            # 解析裁决决定
            net_score = defense.total_defense_score - abs(prosecution.total_risk_score)
            decision, reasoning, risk_level, recommendations = self._determine_verdict(
                prosecution, defense, net_score
            )
            result.risk_level = risk_level
            result.summary = self._generate_summary(
                decision, risk_level, net_score, prosecution, defense
            )
            result.verdict = self._build_verdict(
                order, patient, prosecution, defense, decision, reasoning, risk_level
            )

            result.model_used = self.model
            result.tokens_used = response.usage.input_tokens + response.usage.output_tokens

            logger.info(f"LLM 裁决完成: order={order.order_id}, tokens={result.tokens_used}")

        except Exception as e:
            logger.warning(f"LLM 调用失败: {e}，降级为模拟模式")
            return self._generate_mock_judgment(
                order, patient, prosecution, defense, result
            )

        return result

    def _build_judgment_prompt(
        self,
        order: Order,
        patient: Patient,
        prosecution: ProsecutionResult,
        defense: DefenseResult
    ) -> str:
        """构建裁决 prompt"""

        prompt = f"""你是一位公正的医院药学法官。你的职责是综合起诉方和辩护方的观点，做出客观公正的裁决。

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

【起诉方意见】
风险评分: {prosecution.total_risk_score:.1f}
严重问题数: {prosecution.critical_count}
高风险问题数: {prosecution.high_risk_count}

起诉方结案陈词:
{prosecution.closing_statement}

【辩护方意见】
支持评分: {defense.total_defense_score:.1f}
强力支持证据数: {defense.strong_support_count}
中等支持证据数: {defense.moderate_support_count}

辩护方结案陈词:
{defense.closing_statement}

【你的任务】
作为法官，你需要：

1. **开场陈述**（已由系统生成）
2. **分析证据权重**：权衡起诉方和辩护方的证据
3. **做出裁决**：给出明确的裁决决定和理由
4. **结案陈词**：总结裁决意见

【裁决决定选项】
- approved: 批准该医嘱
- rejected: 拒绝该医嘱
- modified: 建议修改后使用
- conditional: 有条件批准
- deferred: 暂缓决定

【风险等级选项】
- low: 低风险
- moderate: 中等风险
- high: 高风险
- critical: 极高风险

【输出格式】
请直接输出一段裁决结案陈词，包含：
- 裁决决定（approved/rejected/conditional/modified/deferred）
- 风险等级（low/moderate/high/critical）
- 裁决理由（3-5句话）
- 具体建议（如有）

请使用中文输出，语气庄重公正。"""
        return prompt

    def _analyze_prosecution_evidence(self, prosecution: ProsecutionResult) -> str:
        """分析起诉方证据"""
        if prosecution.critical_count > 0:
            return f"发现{prosecution.critical_count}项致命性风险问题，风险评分{prosecution.total_risk_score:.1f}分，建议拒绝。"
        elif prosecution.high_risk_count > 0:
            return f"发现{prosecution.high_risk_count}项高风险问题，风险评分{prosecution.total_risk_score:.1f}分，建议加强监测。"
        elif prosecution.evidence_list:
            return f"发现{len(prosecution.evidence_list)}项需关注的问题，风险评分{prosecution.total_risk_score:.1f}分，建议按常规监测。"
        else:
            return "未发现明显风险证据，风险评分0分。"

    def _analyze_defense_evidence(self, defense: DefenseResult) -> str:
        """分析辩护方证据"""
        if defense.strong_support_count > 0:
            return f"具有{defense.strong_support_count}项强力支持证据，支持评分{defense.total_defense_score:.1f}分，用药方案合理。"
        elif defense.moderate_support_count > 0:
            return f"具有{defense.moderate_support_count}项中等支持证据，支持评分{defense.total_defense_score:.1f}分，建议维持但加强监测。"
        elif defense.evidence_list:
            return f"有{len(defense.evidence_list)}项支持证据，支持评分{defense.total_defense_score:.1f}分，建议常规监测。"
        else:
            return "未发现明确支持证据，用药方案尚在合理范围内。"

    def _determine_verdict(
        self,
        prosecution: ProsecutionResult,
        defense: DefenseResult,
        net_score: float
    ) -> tuple:
        """确定裁决决定"""

        # 致命性问题 → 拒绝
        if prosecution.critical_count > 0:
            return (
                VerdictDecision.REJECTED,
                "该医嘱存在致命性风险问题，包括严重超剂量、明确禁忌症等，风险明显大于潜在受益，建议拒绝该医嘱。",
                "critical",
                "拒绝该医嘱，建议重新评估用药方案"
            )

        # 高风险 + 低支持 → 拒绝或有条件
        if prosecution.high_risk_count > 0 and defense.strong_support_count == 0:
            if defense.moderate_support_count > 0:
                return (
                    VerdictDecision.CONDITIONAL,
                    "该医嘱存在高风险问题，但临床有一定依据，建议有条件批准，需降低剂量或增加监测措施。",
                    "high",
                    "有条件批准，需降低剂量或增加监测措施"
                )
            return (
                VerdictDecision.MODIFIED,
                "该医嘱存在高风险问题，临床依据不足，建议修改剂量或替代方案。",
                "high",
                "建议修改剂量或使用替代药品"
            )

        # 高风险 + 高支持 → 有条件批准
        if prosecution.high_risk_count > 0 and defense.strong_support_count > 0:
            return (
                VerdictDecision.CONDITIONAL,
                "该医嘱虽有高风险问题，但具有明确的临床指征和强力支持证据，在密切监测下可考虑有条件批准。",
                "high",
                "有条件批准，需加强监测和随访"
            )

        # 中等风险 + 强支持 → 批准
        if defense.strong_support_count > 0 and net_score > 0:
            return (
                VerdictDecision.APPROVED,
                "该医嘱具有明确的临床指征和强力支持证据，用药方案合理，风险可控。",
                "moderate",
                "批准该医嘱，按常规监测"
            )

        # 中等风险 + 中支持 → 有条件批准
        if defense.moderate_support_count > 0 and net_score > -3:
            return (
                VerdictDecision.CONDITIONAL,
                "该医嘱有一定的临床依据，但证据支持力度中等，建议批准但需加强监测。",
                "moderate",
                "批准通过，加强用药监测"
            )

        # 低证据 → 批准
        if not prosecution.evidence_list and not defense.evidence_list:
            return (
                VerdictDecision.APPROVED,
                "经全面审查，未发现明显风险证据，用药方案在合理范围内。",
                "low",
                "批准通过，按常规监测"
            )

        # 默认：有条件批准
        return (
            VerdictDecision.DEFERRED,
            "证据不足以做出明确裁决，建议进一步评估后决定。",
            "moderate",
            "暂缓决定，建议进一步临床评估"
        )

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

    def _generate_summary(
        self,
        decision: VerdictDecision,
        risk_level: str,
        net_score: float,
        prosecution: ProsecutionResult,
        defense: DefenseResult
    ) -> str:
        """生成裁决摘要"""
        decision_text = self._get_decision_text(decision)
        return f"医嘱 {self._mask_order_id(prosecution.order_id)} 裁决结果：{decision_text}，风险等级：{risk_level}，净得分：{net_score:.1f}"

    def _mask_order_id(self, order_id: str) -> str:
        """脱敏医嘱ID"""
        if len(order_id) > 8:
            return order_id[:4] + "****"
        return order_id

    def _build_verdict(
        self,
        order: Order,
        patient: Patient,
        prosecution: ProsecutionResult,
        defense: DefenseResult,
        decision: VerdictDecision,
        reasoning: str,
        risk_level: str
    ) -> Verdict:
        """构建 Verdict 对象"""

        net_score = defense.total_defense_score - abs(prosecution.total_risk_score)

        # 构建建议列表
        recommendations = []
        if decision == VerdictDecision.CONDITIONAL:
            rec = Recommendation(
                recommendation_id=f"REC-{uuid.uuid4().hex[:8]}",
                order_id=order.order_id,
                recommendation_type="monitoring",
                title="加强用药监测",
                description="批准该医嘱，但需密切监测患者用药反应和不良事件",
                priority="high",
                requires_monitoring=True,
                monitoring_items=["血压", "心率", "不良反应"]
            )
            recommendations.append(rec)
        elif decision == VerdictDecision.MODIFIED:
            rec = Recommendation(
                recommendation_id=f"REC-{uuid.uuid4().hex[:8]}",
                order_id=order.order_id,
                recommendation_type="dose_adjust",
                title="建议调整剂量",
                description="建议降低剂量或使用替代药品",
                priority="high",
                alternative_item=order.item_name
            )
            recommendations.append(rec)

        # 确定裁决理由
        verdict_reasoning = []
        if risk_level == "critical":
            verdict_reasoning.append(VerdictReasoning.CONTRAINDICATED)
            verdict_reasoning.append(VerdictReasoning.RISK_BENEFIT_UNFAVORABLE)
        elif decision == VerdictDecision.APPROVED:
            verdict_reasoning.append(VerdictReasoning.SAFE)
            verdict_reasoning.append(VerdictReasoning.CLINICALLY_JUSTIFIED)
        elif decision == VerdictDecision.CONDITIONAL:
            verdict_reasoning.append(VerdictReasoning.MONITORING_REQUIRED)
        elif decision == VerdictDecision.MODIFIED:
            verdict_reasoning.append(VerdictReasoning.DOSE_ADJUSTED)

        # 确定条件
        conditions = []
        if decision == VerdictDecision.CONDITIONAL:
            conditions = ["密切监测患者反应", "每日记录用药情况", "如有异常立即上报"]

        verdict = Verdict(
            verdict_id=f"V-{uuid.uuid4().hex[:8].upper()}",
            order_id=order.order_id,
            patient_id=patient.patient_id,
            decision=decision,
            reasoning=verdict_reasoning,
            summary=reasoning[:100] + "..." if len(reasoning) > 100 else reasoning,
            detailed_reasoning=reasoning,
            prosecution_score=prosecution.total_risk_score,
            defense_score=defense.total_defense_score,
            net_score=net_score,
            prosecution_evidence_count=len(prosecution.evidence_list),
            defense_evidence_count=len(defense.evidence_list),
            recommendations=recommendations,
            has_conditional_approval=(decision == VerdictDecision.CONDITIONAL),
            conditions=conditions,
            risk_level=risk_level,
            risk_factors=self._extract_risk_factors(prosecution, defense)
        )

        return verdict

    def _extract_risk_factors(
        self,
        prosecution: ProsecutionResult,
        defense: DefenseResult
    ) -> list[str]:
        """提取风险因素"""
        factors = []

        if prosecution.critical_count > 0:
            factors.append("存在致命性风险")
        if prosecution.high_risk_count > 0:
            factors.append("存在高风险问题")
        if defense.strong_support_count == 0 and not defense.evidence_list:
            factors.append("临床支持证据不足")

        return factors
