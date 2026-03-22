"""药品知识库 - 存储药品信息、相互作用、禁忌症和剂量范围"""
import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class ContraindicationType(str, Enum):
    """禁忌症类型"""
    ALLERGY = "allergy"  # 过敏
    PREGNANCY = "pregnancy"  # 妊娠
    LIVER_DYSFUNCTION = "liver_dysfunction"  # 肝功能不全
    KIDNEY_DYSFUNCTION = "kidney_dysfunction"  # 肾功能不全
    BREASTFEEDING = "breastfeeding"  # 哺乳期
    CHILDREN = "children"  # 儿童禁用
    ELDERLY = "elderly"  # 老年人慎用
    OTHER = "other"  # 其他


class InteractionSeverity(str, Enum):
    """药物相互作用严重程度"""
    MILD = "mild"  # 轻度
    MODERATE = "moderate"  # 中度
    SEVERE = "severe"  # 重度
    CONTRAINDICATED = "contraindicated"  # 禁忌


@dataclass
class DrugInteraction:
    """药物相互作用"""
    drug_a: str  # 药物A名称
    drug_b: str  # 药物B名称
    severity: InteractionSeverity  # 严重程度
    description: str  # 相互作用描述
    mechanism: str | None = None  # 机制说明
    clinical_effect: str | None = None  # 临床效应
    management: str | None = None  # 处理建议


@dataclass
class Contraindication:
    """禁忌症"""
    drug_name: str  # 药品名称
    type: ContraindicationType  # 禁忌类型
    description: str  # 禁忌描述
    severity: str = "severe"  # 严重程度


@dataclass
class DosageRange:
    """剂量范围"""
    drug_name: str  # 药品名称
    min_single_dose: float  # 单次最小剂量
    max_single_dose: float  # 单次最大剂量
    daily_max_dose: float  # 日最大剂量
    unit: str  # 剂量单位
    route: str | None = None  # 给药途径（可选，区分不同途径的剂量）


@dataclass
class DrugInfo:
    """药品完整信息"""
    name: str
    generic_name: str | None = None
    brand_name: str | None = None
    dosage_form: str | None = None
    specification: str | None = None
    unit: str = "mg"
    default_route: str | None = None
    default_frequency: str | None = None
    min_single_dose: float | None = None
    max_single_dose: float | None = None
    daily_max_dose: float | None = None
    contraindications: list[Contraindication] = field(default_factory=list)
    interactions: list[DrugInteraction] = field(default_factory=list)
    category: str | None = None
    is_antibiotic: bool = False
    is_high_risk: bool = False
    storage_conditions: str | None = None


class DrugDatabase:
    """药品知识库"""

    def __init__(self, data_path: str | None = None):
        """
        初始化药品知识库

        Args:
            data_path: 知识库JSON文件路径，默认为 data/drug_knowledge.json
        """
        self.data_path = data_path
        self._drugs: dict[str, DrugInfo] = {}
        self._interactions: list[DrugInteraction] = []
        self._contraindications: list[Contraindication] = []
        self._dosage_ranges: list[DosageRange] = []
        self._interactions_index: dict[str, list[DrugInteraction]] = {}  # 加速查找

        if data_path:
            self.load_from_file(data_path)

    def load_from_file(self, file_path: str) -> bool:
        """
        从JSON文件加载知识库数据

        Args:
            file_path: JSON文件路径

        Returns:
            加载是否成功
        """
        try:
            path = Path(file_path)
            if not path.exists():
                logger.warning(f"知识库文件不存在: {file_path}")
                return False

            with open(path, encoding="utf-8") as f:
                data = json.load(f)

            # 加载药品信息
            drugs_data = data.get("drugs", [])
            for drug_data in drugs_data:
                self.add_drug(drug_data)

            # 加载相互作用
            interactions_data = data.get("interactions", [])
            for inter_data in interactions_data:
                self.add_interaction(inter_data)

            # 加载禁忌症
            contraindications_data = data.get("contraindications", [])
            for cont_data in contraindications_data:
                self.add_contraindication(cont_data)

            # 加载剂量范围
            dosage_data = data.get("dosage_ranges", [])
            for dos_data in dosage_data:
                self.add_dosage_range(dos_data)

            logger.info(f"成功加载知识库: {len(self._drugs)} 个药品")
            return True

        except Exception as e:
            logger.error(f"加载知识库失败: {e}")
            return False

    def save_to_file(self, file_path: str | None = None) -> bool:
        """
        保存知识库到JSON文件

        Args:
            file_path: 保存路径，默认为初始化时的路径

        Returns:
            保存是否成功
        """
        target_path = file_path or self.data_path
        if not target_path:
            logger.error("未指定保存路径")
            return False

        try:
            data = {
                "drugs": [self._drug_to_dict(name, info) for name, info in self._drugs.items()],
                "interactions": [self._interaction_to_dict(i) for i in self._interactions],
                "contraindications": [self._contraindication_to_dict(c) for c in self._contraindications],
                "dosage_ranges": [self._dosage_range_to_dict(d) for d in self._dosage_ranges]
            }

            Path(target_path).parent.mkdir(parents=True, exist_ok=True)
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            logger.info(f"知识库已保存到: {target_path}")
            return True

        except Exception as e:
            logger.error(f"保存知识库失败: {e}")
            return False

    def add_drug(self, drug_data: dict[str, Any]) -> bool:
        """
        添加药品到知识库

        Args:
            drug_data: 药品数据字典

        Returns:
            添加是否成功
        """
        try:
            name = drug_data["name"]
            drug_info = DrugInfo(
                name=name,
                generic_name=drug_data.get("generic_name"),
                brand_name=drug_data.get("brand_name"),
                dosage_form=drug_data.get("dosage_form"),
                specification=drug_data.get("specification"),
                unit=drug_data.get("unit", "mg"),
                default_route=drug_data.get("default_route"),
                default_frequency=drug_data.get("default_frequency"),
                min_single_dose=drug_data.get("min_single_dose"),
                max_single_dose=drug_data.get("max_single_dose"),
                daily_max_dose=drug_data.get("daily_max_dose"),
                category=drug_data.get("category"),
                is_antibiotic=drug_data.get("is_antibiotic", False),
                is_high_risk=drug_data.get("is_high_risk", False),
                storage_conditions=drug_data.get("storage_conditions")
            )
            self._drugs[name] = drug_info
            return True
        except Exception as e:
            logger.error(f"添加药品失败: {e}")
            return False

    def add_interaction(self, interaction_data: dict[str, Any]) -> bool:
        """
        添加药物相互作用

        Args:
            interaction_data: 相互作用数据字典

        Returns:
            添加是否成功
        """
        try:
            interaction = DrugInteraction(
                drug_a=interaction_data["drug_a"],
                drug_b=interaction_data["drug_b"],
                severity=InteractionSeverity(interaction_data.get("severity", "moderate")),
                description=interaction_data.get("description", ""),
                mechanism=interaction_data.get("mechanism"),
                clinical_effect=interaction_data.get("clinical_effect"),
                management=interaction_data.get("management")
            )
            self._interactions.append(interaction)

            # 更新索引
            self._update_interactions_index(interaction)
            return True
        except Exception as e:
            logger.error(f"添加相互作用失败: {e}")
            return False

    def add_contraindication(self, cont_data: dict[str, Any]) -> bool:
        """
        添加禁忌症

        Args:
            cont_data: 禁忌症数据字典

        Returns:
            添加是否成功
        """
        try:
            contraindication = Contraindication(
                drug_name=cont_data["drug_name"],
                type=ContraindicationType(cont_data.get("type", "other")),
                description=cont_data.get("description", ""),
                severity=cont_data.get("severity", "severe")
            )
            self._contraindications.append(contraindication)
            return True
        except Exception as e:
            logger.error(f"添加禁忌症失败: {e}")
            return False

    def add_dosage_range(self, dosage_data: dict[str, Any]) -> bool:
        """
        添加剂量范围

        Args:
            dosage_data: 剂量范围数据字典

        Returns:
            添加是否成功
        """
        try:
            dosage_range = DosageRange(
                drug_name=dosage_data["drug_name"],
                min_single_dose=dosage_data["min_single_dose"],
                max_single_dose=dosage_data["max_single_dose"],
                daily_max_dose=dosage_data["daily_max_dose"],
                unit=dosage_data.get("unit", "mg"),
                route=dosage_data.get("route")
            )
            self._dosage_ranges.append(dosage_range)
            return True
        except Exception as e:
            logger.error(f"添加剂量范围失败: {e}")
            return False

    def get_drug(self, drug_name: str) -> DrugInfo | None:
        """获取药品信息"""
        return self._drugs.get(drug_name)

    def get_all_drugs(self) -> list[DrugInfo]:
        """获取所有药品"""
        return list(self._drugs.values())

    def check_interactions(self, drug_names: list[str]) -> list[DrugInteraction]:
        """
        检查药物相互作用

        Args:
            drug_names: 药品名称列表

        Returns:
            发现的相互作用列表
        """
        found_interactions = []
        drug_set = set(drug_names)

        for drug in drug_set:
            if drug in self._interactions_index:
                for interaction in self._interactions_index[drug]:
                    other_drug = interaction.drug_b if interaction.drug_a == drug else interaction.drug_a
                    if other_drug in drug_set and interaction not in found_interactions:
                        found_interactions.append(interaction)

        return found_interactions

    def check_contraindications(
        self,
        drug_name: str,
        patient_allergies: list[str] | None = None,
        pregnancy: bool = False,
        liver_dysfunction: bool = False,
        kidney_dysfunction: bool = False,
        breastfeeding: bool = False,
        age_category: str | None = None
    ) -> list[Contraindication]:
        """
        检查禁忌症

        Args:
            drug_name: 药品名称
            patient_allergies: 患者过敏列表
            pregnancy: 是否妊娠
            liver_dysfunction: 是否肝功能不全
            kidney_dysfunction: 是否肾功能不全
            breastfeeding: 是否哺乳期
            age_category: 年龄类别（children/elderly/adult）

        Returns:
            发现的禁忌症列表
        """
        found = []

        for cont in self._contraindications:
            if cont.drug_name != drug_name:
                continue

            # 过敏检查
            if cont.type == ContraindicationType.ALLERGY and patient_allergies:
                if any(allergy.lower() in cont.description.lower() for allergy in patient_allergies):
                    found.append(cont)
                # 也检查药品通用名是否在过敏列表中
                drug_info = self.get_drug(drug_name)
                if drug_info and drug_info.generic_name and any(
                    allergy.lower() in drug_info.generic_name.lower() for allergy in patient_allergies
                ) and cont not in found:
                    found.append(cont)

            # 妊娠禁忌
            elif cont.type == ContraindicationType.PREGNANCY and pregnancy or cont.type == ContraindicationType.LIVER_DYSFUNCTION and liver_dysfunction or cont.type == ContraindicationType.KIDNEY_DYSFUNCTION and kidney_dysfunction or cont.type == ContraindicationType.BREASTFEEDING and breastfeeding or cont.type == ContraindicationType.CHILDREN and age_category == "children" or cont.type == ContraindicationType.ELDERLY and age_category == "elderly":
                found.append(cont)

        return found

    def check_dosage(
        self,
        drug_name: str,
        single_dose: float,
        frequency: str | None = None,
        route: str | None = None
    ) -> dict[str, Any]:
        """
        检查剂量是否在安全范围内

        Args:
            drug_name: 药品名称
            single_dose: 单次剂量
            frequency: 给药频率
            route: 给药途径

        Returns:
            检查结果字典，包含 is_safe, issues, dosage_range
        """
        result: dict[str, Any] = {
            "is_safe": True,
            "issues": [],
            "dosage_range": None
        }

        # 查找匹配的剂量范围
        matching_range = None
        for dr in self._dosage_ranges:
            if dr.drug_name == drug_name and (dr.route is None or dr.route == route):
                matching_range = dr
                break

        # 如果没有特定剂量范围，使用药品信息中的范围
        if matching_range is None:
            drug_info = self.get_drug(drug_name)
            if drug_info and drug_info.min_single_dose and drug_info.max_single_dose:
                matching_range = DosageRange(
                    drug_name=drug_name,
                    min_single_dose=drug_info.min_single_dose,
                    max_single_dose=drug_info.max_single_dose,
                    daily_max_dose=drug_info.daily_max_dose or float('inf'),
                    unit=drug_info.unit,
                    route=route
                )

        if matching_range:
            result["dosage_range"] = {
                "min_single_dose": matching_range.min_single_dose,
                "max_single_dose": matching_range.max_single_dose,
                "daily_max_dose": matching_range.daily_max_dose,
                "unit": matching_range.unit
            }

            # 检查单次剂量
            if single_dose < matching_range.min_single_dose:
                result["is_safe"] = False
                result["issues"].append(
                    f"单次剂量 {single_dose}{matching_range.unit} 低于最小推荐剂量 "
                    f"{matching_range.min_single_dose}{matching_range.unit}"
                )
            elif single_dose > matching_range.max_single_dose:
                result["is_safe"] = False
                result["issues"].append(
                    f"单次剂量 {single_dose}{matching_range.unit} 超过最大推荐剂量 "
                    f"{matching_range.max_single_dose}{matching_range.unit}"
                )

            # 估算日剂量并检查
            if frequency and matching_range.daily_max_dose != float('inf'):
                daily_dose = self._estimate_daily_dose(single_dose, frequency)
                if daily_dose > matching_range.daily_max_dose:
                    result["is_safe"] = False
                    result["issues"].append(
                        f"估算日剂量 {daily_dose}{matching_range.unit} 超过日最大剂量 "
                        f"{matching_range.daily_max_dose}{matching_range.unit}"
                    )

        return result

    def _estimate_daily_dose(self, single_dose: float, frequency: str) -> float:
        """根据频率估算日剂量"""
        freq_map = {
            "每日1次": 1, "QD": 1, "qid": 4,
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

    def _update_interactions_index(self, interaction: DrugInteraction):
        """更新相互作用索引"""
        if interaction.drug_a not in self._interactions_index:
            self._interactions_index[interaction.drug_a] = []
        if interaction.drug_b not in self._interactions_index:
            self._interactions_index[interaction.drug_b] = []

        self._interactions_index[interaction.drug_a].append(interaction)
        self._interactions_index[interaction.drug_b].append(interaction)

    def _drug_to_dict(self, name: str, info: DrugInfo) -> dict[str, Any]:
        """将药品信息转为字典"""
        return {
            "name": info.name,
            "generic_name": info.generic_name,
            "brand_name": info.brand_name,
            "dosage_form": info.dosage_form,
            "specification": info.specification,
            "unit": info.unit,
            "default_route": info.default_route,
            "default_frequency": info.default_frequency,
            "min_single_dose": info.min_single_dose,
            "max_single_dose": info.max_single_dose,
            "daily_max_dose": info.daily_max_dose,
            "category": info.category,
            "is_antibiotic": info.is_antibiotic,
            "is_high_risk": info.is_high_risk,
            "storage_conditions": info.storage_conditions
        }

    def _interaction_to_dict(self, interaction: DrugInteraction) -> dict[str, Any]:
        """将相互作用转为字典"""
        return {
            "drug_a": interaction.drug_a,
            "drug_b": interaction.drug_b,
            "severity": interaction.severity.value,
            "description": interaction.description,
            "mechanism": interaction.mechanism,
            "clinical_effect": interaction.clinical_effect,
            "management": interaction.management
        }

    def _contraindication_to_dict(self, cont: Contraindication) -> dict[str, Any]:
        """将禁忌症转为字典"""
        return {
            "drug_name": cont.drug_name,
            "type": cont.type.value,
            "description": cont.description,
            "severity": cont.severity
        }

    def _dosage_range_to_dict(self, dr: DosageRange) -> dict[str, Any]:
        """将剂量范围转为字典"""
        return {
            "drug_name": dr.drug_name,
            "min_single_dose": dr.min_single_dose,
            "max_single_dose": dr.max_single_dose,
            "daily_max_dose": dr.daily_max_dose,
            "unit": dr.unit,
            "route": dr.route
        }

    def search_drugs(self, keyword: str) -> list[DrugInfo]:
        """
        搜索药品

        Args:
            keyword: 搜索关键词（匹配名称、通用名、商品名）

        Returns:
            匹配的药品列表
        """
        keyword_lower = keyword.lower()
        results = []

        for drug in self._drugs.values():
            if (keyword_lower in drug.name.lower() or
                (drug.generic_name and keyword_lower in drug.generic_name.lower()) or
                (drug.brand_name and keyword_lower in drug.brand_name.lower())):
                results.append(drug)

        return results
