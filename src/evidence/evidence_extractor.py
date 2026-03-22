"""证据提取引擎 - 从医嘱和患者数据中提取证据"""
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

from ..knowledge.drug_database import ContraindicationType, DrugDatabase, InteractionSeverity
from ..models.evidence import Evidence, EvidenceBundle, EvidenceSeverity, EvidenceType
from ..models.order import Order
from ..models.patient import Patient

logger = logging.getLogger(__name__)


@dataclass
class EvidenceExtractionResult:
    """证据提取引擎结果"""
    order_id: str
    patient_id: str

    # 风险证据（起诉方用）
    risk_evidences: list[Evidence] = field(default_factory=list)

    # 合理性证据（辩护方用）
    rationale_evidences: list[Evidence] = field(default_factory=list)

    # 综合证据包
    prosecution_bundle: EvidenceBundle | None = None
    defense_bundle: EvidenceBundle | None = None

    # 提取统计
    total_risk_score: float = 0.0
    total_rationale_score: float = 0.0
    critical_issues_count: int = 0
    high_risk_issues_count: int = 0

    def has_critical_issues(self) -> bool:
        """是否有严重问题"""
        return self.critical_issues_count > 0

    def has_high_risk_issues(self) -> bool:
        """是否有高风险问题"""
        return self.high_risk_issues_count > 0


class EvidenceExtractor:
    """证据提取引擎"""

    # 严重程度到评分的映射
    SEVERITY_SCORES = {
        EvidenceSeverity.CRITICAL: -10.0,
        EvidenceSeverity.HIGH: -7.0,
        EvidenceSeverity.MODERATE: -4.0,
        EvidenceSeverity.LOW: -2.0,
        EvidenceSeverity.INFO: 0.0,
    }

    # 合理性证据的正面评分
    RATIONALE_SCORES = {
        EvidenceSeverity.INFO: 0.5,
        EvidenceSeverity.LOW: 1.0,
        EvidenceSeverity.MODERATE: 2.0,
        EvidenceSeverity.HIGH: 3.0,
        EvidenceSeverity.CRITICAL: 4.0,
    }

    def __init__(self, drug_database: DrugDatabase | None = None):
        """
        初始化证据提取引擎

        Args:
            drug_database: 药品知识库实例，用于检查药物相互作用、禁忌症、剂量范围
        """
        self.drug_database = drug_database or DrugDatabase()
        self._evidence_counter = 0

    def extract(
        self,
        order: Order,
        patient: Patient,
        related_orders: list[Order] | None = None
    ) -> EvidenceExtractionResult:
        """
        从医嘱和患者数据中提取引据

        Args:
            order: 待审判的医嘱
            patient: 患者信息
            related_orders: 相关医嘱列表（如同患者的既往医嘱）

        Returns:
            EvidenceExtractionResult: 证据提取引擎结果
        """
        self._evidence_counter = 0

        result = EvidenceExtractionResult(
            order_id=order.order_id,
            patient_id=patient.patient_id
        )

        # 提取风险证据（起诉方）
        result.risk_evidences = self._extract_risk_evidences(order, patient, related_orders or [])

        # 提取合理性证据（辩护方）
        result.rationale_evidences = self._extract_rationale_evidences(order, patient)

        # 计算总分
        result.total_risk_score = sum(e.score for e in result.risk_evidences)
        result.total_rationale_score = sum(e.score for e in result.rationale_evidences)

        # 统计严重问题数量
        for evidence in result.risk_evidences:
            if evidence.severity == EvidenceSeverity.CRITICAL:
                result.critical_issues_count += 1
            elif evidence.severity == EvidenceSeverity.HIGH:
                result.high_risk_issues_count += 1

        # 构建证据包
        result.prosecution_bundle = self._build_prosecution_bundle(order, result.risk_evidences)
        result.defense_bundle = self._build_defense_bundle(order, result.rationale_evidences)

        logger.info(
            f"证据提取完成: order={order.order_id}, "
            f"风险证据={len(result.risk_evidences)}, "
            f"合理性证据={len(result.rationale_evidences)}, "
            f"风险总分={result.total_risk_score:.2f}"
        )

        return result

    def _extract_risk_evidences(
        self,
        order: Order,
        patient: Patient,
        related_orders: list[Order]
    ) -> list[Evidence]:
        """提取风险证据（起诉方用）"""
        evidences = []

        # 1. 过敏风险检查
        evidences.extend(self._check_allergy_risk(order, patient))

        # 2. 剂量风险检查
        evidences.extend(self._check_dosage_risk(order))

        # 3. 相互作用检查
        evidences.extend(self._check_interaction_risk(order, related_orders))

        # 4. 禁忌症检查
        evidences.extend(self._check_contraindication_risk(order, patient))

        # 5. 特殊人群风险
        evidences.extend(self._check_special_population_risk(order, patient))

        # 6. 皮试相关风险
        evidences.extend(self._check_skin_test_risk(order, patient))

        # 按优先级排序
        evidences = self._sort_evidences_by_priority(evidences)

        return evidences

    def _extract_rationale_evidences(
        self,
        order: Order,
        patient: Patient
    ) -> list[Evidence]:
        """提取合理性证据（辩护方用）"""
        evidences = []

        # 1. 诊断匹配证据
        evidences.extend(self._check_diagnosis_match(order, patient))

        # 2. 指南依据证据
        evidences.extend(self._check_guideline_basis(order))

        # 3. 剂量合理性证据
        evidences.extend(self._check_dosage_rationale(order))

        # 4. 患者状态适配证据
        evidences.extend(self._check_patient_adaptation(order, patient))

        # 5. 特殊情况下用药必要性
        evidences.extend(self._check_clinical_necessity(order, patient))

        # 按优先级排序
        evidences = self._sort_evidences_by_priority(evidences)

        return evidences

    def _check_allergy_risk(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查过敏风险"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name
        patient_allergies = patient.allergies

        if not patient_allergies:
            return evidences

        # 获取药品信息
        drug_info = self.drug_database.get_drug(drug_name) if drug_name else None

        for allergy in patient_allergies:
            # 检查过敏原是否在药品名称中
            allergy_lower = allergy.lower()
            drug_name_lower = drug_name.lower() if drug_name else ""

            # 检查直接匹配
            is_match = (
                allergy_lower in drug_name_lower or
                (drug_info and drug_info.generic_name and
                 allergy_lower in drug_info.generic_name.lower())
            )

            if is_match:
                reaction = patient.allergic_reactions.get(allergy, "未知")
                severity = EvidenceSeverity.CRITICAL

                evidence = self._create_evidence(
                    order=order,
                    evidence_type=EvidenceType.ALLERGY,
                    title=f"患者存在{allergy}过敏史",
                    description=f"患者记录显示对{allergy}过敏，过敏反应：{reaction}。该医嘱药品为{drug_name}，可能引发过敏反应。",
                    source="患者病历-过敏史记录",
                    severity=severity,
                    party="prosecutor",
                    tags=["过敏", "过敏史", "高风险"]
                )
                evidences.append(evidence)
                break

        # 检查是否有未做皮试的高风险药品
        if order.requires_skin_test and not order.skin_test_result:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.ALLERGY,
                title="需要皮试但未做",
                description=f"药品{drug_name}规定需要皮试，但皮试结果未记录，存在潜在过敏风险。",
                source="药品说明书-注意事项",
                severity=EvidenceSeverity.HIGH,
                party="prosecutor",
                tags=["皮试", "未执行", "风险"]
            )
            evidences.append(evidence)

        # 如果患者有过敏记录但医嘱未体现任何过敏相关关注
        if patient_allergies and not order.requires_skin_test and not order.has_allergy_record:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.ALLERGY,
                title="患者有过敏史但医嘱未标注皮试",
                description=f"患者有过敏史：{', '.join(patient_allergies)}，但该医嘱未要求皮试或标注过敏相关信息。",
                source="处方审核规范",
                severity=EvidenceSeverity.MODERATE,
                party="prosecutor",
                tags=["过敏史", "皮试", "审核"]
            )
            evidences.append(evidence)

        return evidences

    def _check_dosage_risk(self, order: Order) -> list[Evidence]:
        """检查剂量风险"""
        evidences = []

        if order.dosage is None or order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name
        dosage = order.dosage
        frequency = order.frequency
        route = order.route

        # 调用知识库检查剂量
        dosage_check = self.drug_database.check_dosage(
            drug_name=drug_name,
            single_dose=dosage,
            frequency=frequency,
            route=route
        )

        if not dosage_check["is_safe"]:
            for issue in dosage_check["issues"]:
                # 判断严重程度
                if "超过" in issue and "最大" in issue:
                    severity = EvidenceSeverity.HIGH
                elif "低于" in issue and "最小" in issue:
                    severity = EvidenceSeverity.MODERATE
                else:
                    severity = EvidenceSeverity.MODERATE

                evidence = self._create_evidence(
                    order=order,
                    evidence_type=EvidenceType.DOSAGE,
                    title="剂量超出安全范围" if "超过" in issue else "剂量低于推荐范围",
                    description=f"{drug_name}的{issue}。",
                    source="药品说明书-用法用量",
                    severity=severity,
                    party="prosecutor",
                    tags=["剂量", "安全范围", "超剂量" if "超过" in issue else "剂量不足"]
                )
                evidences.append(evidence)

        # 检查频率与剂量的组合是否会导致日剂量过高
        dosage_range = dosage_check.get("dosage_range")
        if dosage_range and frequency:
            daily_max = dosage_range.get("daily_max_dose")
            if daily_max and daily_max != float('inf'):
                daily_dose = self._estimate_daily_dose(dosage, frequency)
                if daily_dose > daily_max:
                    evidence = self._create_evidence(
                        order=order,
                        evidence_type=EvidenceType.DOSAGE,
                        title="日总剂量超过最大限制",
                        description=f"按{frequency}的给药频率，日总剂量{daily_dose}{dosage_range['unit']}超过日最大剂量限制{daily_max}{dosage_range['unit']}。",
                        source="药品说明书-用法用量",
                        severity=EvidenceSeverity.HIGH,
                        party="prosecutor",
                        tags=["日剂量", "超量", "安全"]
                    )
                    evidences.append(evidence)

        return evidences

    def _check_interaction_risk(
        self,
        order: Order,
        related_orders: list[Order]
    ) -> list[Evidence]:
        """检查药物相互作用风险"""
        evidences = []

        if order.item_type.lower() != "药品" or not related_orders:
            return evidences

        current_drug = order.item_name
        other_drugs = [o.item_name for o in related_orders if o.item_name != current_drug]

        if not other_drugs:
            return evidences

        # 检查相互作用
        all_drugs = [current_drug] + other_drugs
        interactions = self.drug_database.check_interactions(all_drugs)

        for interaction in interactions:
            # 确定严重程度
            severity_map = {
                InteractionSeverity.CONTRAINDICATED: EvidenceSeverity.CRITICAL,
                InteractionSeverity.SEVERE: EvidenceSeverity.HIGH,
                InteractionSeverity.MODERATE: EvidenceSeverity.MODERATE,
                InteractionSeverity.MILD: EvidenceSeverity.LOW,
            }
            severity = severity_map.get(interaction.severity, EvidenceSeverity.MODERATE)

            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.INTERACTION,
                title=f"药物相互作用: {interaction.drug_a} + {interaction.drug_b}",
                description=f"{interaction.description}",
                source="药品相互作用数据库",
                severity=severity,
                party="prosecutor",
                tags=["相互作用", interaction.severity.value],
                extra={
                    "interaction_drug_a": interaction.drug_a,
                    "interaction_drug_b": interaction.drug_b,
                    "mechanism": interaction.mechanism,
                    "clinical_effect": interaction.clinical_effect,
                    "management": interaction.management
                }
            )
            evidences.append(evidence)

        return evidences

    def _check_contraindication_risk(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查禁忌症风险"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name

        # 确定年龄类别
        age_category = None
        if patient.is_pediatric:
            age_category = "children"
        elif patient.is_elderly:
            age_category = "elderly"

        # 确定肝肾功能状态
        liver_dysfunction = patient.liver_function not in (None, "normal")
        kidney_dysfunction = patient.kidney_function not in (None, "normal", "mild")

        contraindications = self.drug_database.check_contraindications(
            drug_name=drug_name,
            patient_allergies=patient.allergies,
            pregnancy=patient.is_pregnant,
            liver_dysfunction=liver_dysfunction,
            kidney_dysfunction=kidney_dysfunction,
            breastfeeding=patient.is_breastfeeding,
            age_category=age_category
        )

        for cont in contraindications:
            # 映射禁忌类型到严重程度
            severity = EvidenceSeverity.HIGH
            if cont.type == ContraindicationType.PREGNANCY:
                title = "妊娠期用药禁忌"
                severity = EvidenceSeverity.CRITICAL
            elif cont.type == ContraindicationType.KIDNEY_DYSFUNCTION:
                title = "肾功能不全用药禁忌"
                severity = EvidenceSeverity.HIGH
            elif cont.type == ContraindicationType.LIVER_DYSFUNCTION:
                title = "肝功能不全用药禁忌"
                severity = EvidenceSeverity.HIGH
            elif cont.type == ContraindicationType.BREASTFEEDING:
                title = "哺乳期用药禁忌"
                severity = EvidenceSeverity.HIGH
            else:
                title = f"存在用药禁忌: {cont.description}"

            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CONTRAINDICATION,
                title=title,
                description=cont.description,
                source="药品说明书-禁忌",
                severity=severity,
                party="prosecutor",
                tags=["禁忌", cont.type.value, "高风险"]
            )
            evidences.append(evidence)

        return evidences

    def _check_special_population_risk(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查特殊人群用药风险"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name

        # 儿童用药风险
        if patient.is_pediatric:
            drug_info = self.drug_database.get_drug(drug_name)
            if drug_info:
                for cont in drug_info.contraindications:
                    if cont.type == ContraindicationType.CHILDREN:
                        evidence = self._create_evidence(
                            order=order,
                            evidence_type=EvidenceType.CONTRAINDICATION,
                            title="儿童用药风险",
                            description=f"该药品说明书中标注儿童禁用或慎用：{cont.description}",
                            source="药品说明书-儿童用药",
                            severity=EvidenceSeverity.HIGH,
                            party="prosecutor",
                            tags=["儿童", "特殊人群", "禁用"]
                        )
                        evidences.append(evidence)

        # 老年人用药风险
        if patient.is_elderly:
            drug_info = self.drug_database.get_drug(drug_name)
            if drug_info:
                for cont in drug_info.contraindications:
                    if cont.type == ContraindicationType.ELDERLY:
                        evidence = self._create_evidence(
                            order=order,
                            evidence_type=EvidenceType.CONTRAINDICATION,
                            title="老年人用药风险",
                            description=f"该药品说明书中标注老年人慎用：{cont.description}",
                            source="药品说明书-老年人用药",
                            severity=EvidenceSeverity.MODERATE,
                            party="prosecutor",
                            tags=["老年人", "特殊人群", "慎用"]
                        )
                        evidences.append(evidence)

        # 肝肾功能不全风险
        if patient.liver_function in ("moderate", "severe"):
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CONTRAINDICATION,
                title="肝功能不全用药需谨慎",
                description=f"患者肝功能{patient.liver_function}，部分药品可能需要调整剂量或避免使用。",
                source="临床药学知识库",
                severity=EvidenceSeverity.MODERATE,
                party="prosecutor",
                tags=["肝功能", "剂量调整"]
            )
            evidences.append(evidence)

        if patient.kidney_function in ("moderate", "severe", "severe_esrd"):
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CONTRAINDICATION,
                title="肾功能不全用药需谨慎",
                description=f"患者肾功能{patient.kidney_function}，部分药品可能需要调整剂量或避免使用。",
                source="临床药学知识库",
                severity=EvidenceSeverity.MODERATE,
                party="prosecutor",
                tags=["肾功能", "剂量调整"]
            )
            evidences.append(evidence)

        return evidences

    def _check_skin_test_risk(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查皮试相关风险"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        # 需要皮试但未做
        if order.requires_skin_test and not order.skin_test_result:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.ALLERGY,
                title="皮试未做",
                description=f"药品{order.item_name}规定需要皮试，但当前没有皮试结果记录。",
                source="药学审核规范",
                severity=EvidenceSeverity.HIGH,
                party="prosecutor",
                tags=["皮试", "未执行"]
            )
            evidences.append(evidence)

        # 皮试阳性
        if order.skin_test_result and "阳性" in order.skin_test_result:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.ALLERGY,
                title="皮试结果阳性",
                description=f"患者对药品{order.item_name}的皮试结果为阳性，不应使用该药品。",
                source="皮试结果记录",
                severity=EvidenceSeverity.CRITICAL,
                party="prosecutor",
                tags=["皮试", "阳性", "禁用"]
            )
            evidences.append(evidence)

        return evidences

    def _check_diagnosis_match(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查诊断匹配情况（合理性证据）"""
        evidences = []

        if not order.indication and not order.diagnosis and not patient.diagnosis:
            # 没有诊断信息，记录为信息性证据
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CLINICAL_RATIONALE,
                title="缺乏诊断/适应症信息",
                description="医嘱和患者病历中均未记录明确诊断或用药适应症，无法判断用药合理性。",
                source="处方审核规范",
                severity=EvidenceSeverity.INFO,
                party="defense",
                tags=["诊断", "适应症", "信息缺失"]
            )
            evidences.append(evidence)
            return evidences

        # 检查是否有匹配的诊断
        order_diagnosis = (order.diagnosis or order.indication or "").lower()
        patient_diagnosis = (patient.diagnosis or "").lower()

        # 常见诊断关键词匹配
        common_conditions = {
            "感染": ["肺炎", "支气管炎", "尿路感染", "皮肤感染"],
            "高血压": ["高血压", "血压升高"],
            "糖尿病": ["糖尿病", "高血糖"],
            "疼痛": ["疼痛", "头痛", "腰痛"],
            "胃炎": ["胃炎", "胃痛", "消化不良"],
        }

        for category, keywords in common_conditions.items():
            for keyword in keywords:
                if keyword in patient_diagnosis and keyword in order_diagnosis:
                    evidence = self._create_evidence(
                        order=order,
                        evidence_type=EvidenceType.CLINICAL_RATIONALE,
                        title=f"诊断匹配: {category}",
                        description=f"患者诊断\"{patient.diagnosis}\"与用药适应症\"{order.indication or order.diagnosis}\"匹配。",
                        source="临床诊断记录",
                        severity=EvidenceSeverity.MODERATE,
                        party="defense",
                        tags=["诊断匹配", category]
                    )
                    evidences.append(evidence)
                    return evidences

        # 如果有诊断但没有匹配
        if patient.diagnosis:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.GUIDELINE,
                title="诊断与用药关联待确认",
                description=f"患者诊断为\"{patient.diagnosis}\"，但与当前用药\"{order.item_name}\"的关联需进一步确认。",
                source="临床决策支持",
                severity=EvidenceSeverity.INFO,
                party="defense",
                tags=["诊断", "关联待确认"]
            )
            evidences.append(evidence)

        return evidences

    def _check_guideline_basis(self, order: Order) -> list[Evidence]:
        """检查指南依据（合理性证据）"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name
        drug_info = self.drug_database.get_drug(drug_name)

        if drug_info and drug_info.category:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.GUIDELINE,
                title=f"药品类别: {drug_info.category}",
                description=f"{drug_name}属于{drug_info.category}类药物，在临床上用于相应疾病的治疗。",
                source="药品知识库",
                severity=EvidenceSeverity.LOW,
                party="defense",
                tags=["药品类别", "指南依据"]
            )
            evidences.append(evidence)

        # 抗菌药物依据
        if drug_info and drug_info.is_antibiotic:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.GUIDELINE,
                title="抗菌药物使用",
                description=f"{drug_name}为抗菌药物，需遵循《抗菌药物临床应用指导原则》。",
                source="抗菌药物临床应用指导原则",
                severity=EvidenceSeverity.MODERATE,
                party="defense",
                tags=["抗菌药物", "指南"]
            )
            evidences.append(evidence)

        # 高风险药物
        if drug_info and drug_info.is_high_risk:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.GUIDELINE,
                title="高警示药品",
                description=f"{drug_name}属于高警示药品，需重点关注用药安全。",
                source="高警示药品管理规范",
                severity=EvidenceSeverity.LOW,
                party="defense",
                tags=["高风险", "警示药品"]
            )
            evidences.append(evidence)

        return evidences

    def _check_dosage_rationale(self, order: Order) -> list[Evidence]:
        """检查剂量合理性（合理性证据）"""
        evidences = []

        if order.dosage is None or order.item_type.lower() != "药品":
            return evidences

        drug_name = order.item_name
        dosage = order.dosage

        # 检查剂量是否在正常范围内
        dosage_check = self.drug_database.check_dosage(
            drug_name=drug_name,
            single_dose=dosage,
            frequency=order.frequency,
            route=order.route
        )

        if dosage_check["is_safe"]:
            dosage_range = dosage_check.get("dosage_range")
            if dosage_range:
                evidence = self._create_evidence(
                    order=order,
                    evidence_type=EvidenceType.DOSAGE,
                    title="剂量在安全范围内",
                    description=f"当前剂量{dosage}{dosage_range['unit']}在推荐剂量范围"
                                f"({dosage_range['min_single_dose']}-{dosage_range['max_single_dose']}{dosage_range['unit']})内。",
                    source="药品说明书-用法用量",
                    severity=EvidenceSeverity.INFO,
                    party="defense",
                    tags=["剂量", "安全"]
                )
                evidences.append(evidence)

        # 根据体重计算剂量（如果有）
        if order.extra.get("weight_based"):
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.DOSAGE,
                title="按体重给药",
                description="该医嘱为基于体重的给药方案，剂量计算考虑了患者体重因素。",
                source="临床药学计算",
                severity=EvidenceSeverity.MODERATE,
                party="defense",
                tags=["体重给药", "个体化"]
            )
            evidences.append(evidence)

        return evidences

    def _check_patient_adaptation(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查患者状态适配（合理性证据）"""
        evidences = []

        if order.item_type.lower() != "药品":
            return evidences

        # 老年患者剂量调整
        if patient.is_elderly:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CLINICAL_RATIONALE,
                title="老年患者用药",
                description="患者为老年人，临床考虑使用该药物时应已评估肝肾功能及剂量调整需求。",
                source="老年患者用药指导原则",
                severity=EvidenceSeverity.LOW,
                party="defense",
                tags=["老年人", "剂量调整"]
            )
            evidences.append(evidence)

        # 儿童患者用药
        if patient.is_pediatric and order.extra.get("pediatric_dose"):
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CLINICAL_RATIONALE,
                title="儿童专用剂量",
                description=f"使用了儿童专用剂量：{order.extra.get('pediatric_dose')}。",
                source="儿童用药指南",
                severity=EvidenceSeverity.HIGH,
                party="defense",
                tags=["儿童", "专用剂量"]
            )
            evidences.append(evidence)

        return evidences

    def _check_clinical_necessity(self, order: Order, patient: Patient) -> list[Evidence]:
        """检查临床必要性（合理性证据）"""
        evidences = []

        # 有明确适应症
        if order.indication:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CLINICAL_RATIONALE,
                title="有明确用药适应症",
                description=f"医嘱记录用药目的/适应症为：{order.indication}。",
                source="医嘱记录",
                severity=EvidenceSeverity.MODERATE,
                party="defense",
                tags=["适应症", "临床依据"]
            )
            evidences.append(evidence)

        # 有特殊说明/病情需要
        if order.instructions:
            evidence = self._create_evidence(
                order=order,
                evidence_type=EvidenceType.CLINICAL_RATIONALE,
                title="有特殊用药说明",
                description=f"医嘱包含特殊用药说明：{order.instructions}。",
                source="医嘱记录",
                severity=EvidenceSeverity.LOW,
                party="defense",
                tags=["特殊说明", "临床决策"]
            )
            evidences.append(evidence)

        return evidences

    def _build_prosecution_bundle(
        self,
        order: Order,
        risk_evidences: list[Evidence]
    ) -> EvidenceBundle:
        """构建起诉方证据包"""
        bundle = EvidenceBundle(
            bundle_id=f"PROS-{order.order_id}-{uuid.uuid4().hex[:8]}",
            order_id=order.order_id,
            bundle_type="prosecution",
            evidences=risk_evidences,
            total_score=sum(e.score for e in risk_evidences),
            has_rebuttal=False
        )

        # 统计严重程度
        severity_counts = {"critical": 0, "high": 0, "moderate": 0, "low": 0, "info": 0}
        for e in risk_evidences:
            severity_counts[e.severity.value] += 1
        bundle.severity_summary = severity_counts

        return bundle

    def _build_defense_bundle(
        self,
        order: Order,
        rationale_evidences: list[Evidence]
    ) -> EvidenceBundle:
        """构建辩护方证据包"""
        bundle = EvidenceBundle(
            bundle_id=f"DEF-{order.order_id}-{uuid.uuid4().hex[:8]}",
            order_id=order.order_id,
            bundle_type="defense",
            evidences=rationale_evidences,
            total_score=sum(e.score for e in rationale_evidences),
            has_rebuttal=False
        )

        # 统计严重程度
        severity_counts = {"critical": 0, "high": 0, "moderate": 0, "low": 0, "info": 0}
        for e in rationale_evidences:
            severity_counts[e.severity.value] += 1
        bundle.severity_summary = severity_counts

        return bundle

    def _create_evidence(
        self,
        order: Order,
        evidence_type: EvidenceType,
        title: str,
        description: str,
        source: str | None = None,
        severity: EvidenceSeverity = EvidenceSeverity.MODERATE,
        party: str = "prosecutor",
        tags: list[str] | None = None,
        extra: dict[str, Any] | None = None
    ) -> Evidence:
        """创建证据对象"""
        self._evidence_counter += 1

        # 计算评分
        if party == "prosecutor":
            score = self.SEVERITY_SCORES.get(severity, 0.0)
        else:
            score = self.RATIONALE_SCORES.get(severity, 0.0)

        return Evidence(
            evidence_id=f"EV-{order.order_id}-{self._evidence_counter:03d}",
            order_id=order.order_id,
            evidence_type=evidence_type,
            title=title,
            description=description,
            source=source,
            severity=severity,
            score=score,
            party=party,
            tags=tags or [],
            extra=extra or {}
        )

    def _sort_evidences_by_priority(self, evidences: list[Evidence]) -> list[Evidence]:
        """按优先级排序证据（严重程度高在前，同等程度按评分排序）"""
        priority_map = {
            EvidenceSeverity.CRITICAL: 0,
            EvidenceSeverity.HIGH: 1,
            EvidenceSeverity.MODERATE: 2,
            EvidenceSeverity.LOW: 3,
            EvidenceSeverity.INFO: 4,
        }

        return sorted(
            evidences,
            key=lambda e: (priority_map.get(e.severity, 5), e.score)
        )

    def _estimate_daily_dose(self, single_dose: float, frequency: str) -> float:
        """根据频率估算日剂量"""
        freq_map = {
            "每日1次": 1, "QD": 1,
            "每日2次": 2, "BID": 2,
            "每日3次": 3, "TID": 3,
            "每日4次": 4, "QID": 4,
            "每12小时1次": 2, "Q12H": 2,
            "每8小时1次": 3, "Q8H": 3,
            "每6小时1次": 4, "Q6H": 4,
            "每4小时1次": 6, "Q4H": 6,
            "必要时": 1, "PRN": 1,
            "立即": 1, "STAT": 1
        }
        multiplier = freq_map.get(frequency, 1)
        return single_dose * multiplier
