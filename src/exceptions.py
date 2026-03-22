"""医嘱审判官 - 自定义异常类

集中管理所有自定义异常，提供清晰的错误分类和层次结构。
"""

from typing import Any


class OrderCourtError(Exception):
    """医嘱审判官基础异常类"""

    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, Any] | None = None
    ):
        """
        初始化异常

        Args:
            message: 错误消息
            code: 错误代码
            details: 额外详情
        """
        super().__init__(message)
        self.message = message
        self.code = code or "GENERAL_ERROR"
        self.details = details or {}

    def __str__(self) -> str:
        """字符串表示"""
        if self.code:
            return f"[{self.code}] {self.message}"
        return self.message

    def to_dict(self) -> dict[str, Any]:
        """转换为字典格式"""
        return {
            "error": self.__class__.__name__,
            "message": self.message,
            "code": self.code,
            "details": self.details
        }


# ==================== 数据层异常 ====================

class DataError(OrderCourtError):
    """数据相关基础异常"""
    pass


class DataValidationError(DataError):
    """数据验证错误"""
    pass


class DataReadError(DataError):
    """数据读取错误"""
    pass


class DataParseError(DataError):
    """数据解析错误"""
    pass


# ==================== 审判引擎异常 ====================

class TrialError(OrderCourtError):
    """审判引擎基础异常"""
    pass


class TrialTimeoutError(TrialError):
    """审判超时异常"""

    def __init__(
        self,
        message: str = "审判超时",
        elapsed_seconds: float | None = None,
        timeout_seconds: int | None = None
    ):
        details = {}
        if elapsed_seconds is not None:
            details["elapsed_seconds"] = elapsed_seconds
        if timeout_seconds is not None:
            details["timeout_seconds"] = timeout_seconds

        super().__init__(
            message=message,
            code="TRIAL_TIMEOUT",
            details=details
        )


class TrialPhaseError(TrialError):
    """审判阶段异常"""
    pass


class TrialConfigurationError(TrialError):
    """审判配置错误"""
    pass


class EvidenceError(OrderCourtError):
    """证据相关异常"""
    pass


class EvidenceExtractionError(EvidenceError):
    """证据提取失败"""
    pass


class EvidenceNotFoundError(EvidenceError):
    """证据未找到"""
    pass


# ==================== Agent 异常 ====================

class AgentError(OrderCourtError):
    """Agent 基础异常"""
    pass


class AgentInitError(AgentError):
    """Agent 初始化错误"""
    pass


class AgentExecutionError(AgentError):
    """Agent 执行错误"""
    pass


class LLMError(AgentError):
    """LLM 调用错误"""

    def __init__(
        self,
        message: str,
        model: str | None = None,
        api_error: str | None = None
    ):
        details = {}
        if model:
            details["model"] = model
        if api_error:
            details["api_error"] = api_error

        super().__init__(
            message=message,
            code="LLM_ERROR",
            details=details
        )


class MockModeError(AgentError):
    """模拟模式错误（不应该在实际调用时发生）"""
    pass


# ==================== 配置异常 ====================

class ConfigurationError(OrderCourtError):
    """配置相关异常"""
    pass


class APIKeyError(ConfigurationError):
    """API 密钥错误"""

    def __init__(self, message: str = "API 密钥未设置或无效"):
        super().__init__(
            message=message,
            code="API_KEY_ERROR",
            details={"hint": "请设置 ANTHROPIC_API_KEY 环境变量或使用 --api-key 参数"}
        )


class ConfigFileError(ConfigurationError):
    """配置文件错误"""
    pass


# ==================== 知识库异常 ====================

class KnowledgeBaseError(OrderCourtError):
    """知识库基础异常"""
    pass


class DrugInteractionError(KnowledgeBaseError):
    """药物相互作用错误"""
    pass


class ContraindicationError(KnowledgeBaseError):
    """禁忌症错误"""
    pass


class DosageRangeError(KnowledgeBaseError):
    """剂量范围错误"""
    pass


class KnowledgeNotFoundError(KnowledgeBaseError):
    """知识库中未找到相关条目"""
    pass


# ==================== 报告生成异常 ====================

class ReportError(OrderCourtError):
    """报告生成异常"""
    pass


class ReportFormatError(ReportError):
    """报告格式错误"""
    pass


class ReportGenerationError(ReportError):
    """报告生成失败"""
    pass


# ==================== CLI 异常 ====================

class CLIError(OrderCourtError):
    """CLI 相关异常"""
    pass


class InvalidArgumentError(CLIError):
    """无效参数错误"""
    pass


class FileFormatError(CLIError):
    """文件格式错误"""

    def __init__(
        self,
        message: str,
        file_path: str | None = None,
        supported_formats: list | None = None
    ):
        details = {}
        if file_path:
            details["file_path"] = file_path
        if supported_formats:
            details["supported_formats"] = supported_formats

        super().__init__(
            message=message,
            code="FILE_FORMAT_ERROR",
            details=details
        )


class InputError(CLIError):
    """输入错误"""
    pass
