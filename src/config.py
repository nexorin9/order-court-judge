"""配置管理模块 - 管理应用配置和环境变量"""
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)


# 查找项目根目录（包含 .env 文件的目录）
def _find_project_root() -> Path:
    """查找项目根目录"""
    current = Path(__file__).resolve().parent
    # 向上查找找到包含 .env 或 requirements.txt 的目录
    for parent in [current] + list(current.parents):
        if (parent / ".env").exists() or (parent / "requirements.txt").exists():
            return parent
    # 默认返回 src 的父目录
    return current.parent


PROJECT_ROOT = _find_project_root()


class AnthropicConfig(BaseModel):
    """Anthropic API 配置"""
    api_key: str | None = Field(default=None, description="Anthropic API 密钥")
    model: str = Field(default="claude-opus-4-5", description="默认模型")
    max_tokens: int = Field(default=4096, description="最大 token 数")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="温度参数")

    @field_validator("api_key", mode="before")
    @classmethod
    def validate_api_key(cls, v: str | None) -> str | None:
        if v is not None and len(v.strip()) == 0:
            return None
        return v


class TrialConfig(BaseModel):
    """审判引擎配置"""
    timeout: int = Field(default=300, ge=1, description="单次审判超时时间（秒）")
    max_workers: int = Field(default=4, ge=1, le=32, description="批量审判并行工作数")
    mock_mode: bool = Field(default=True, description="默认使用模拟模式")
    progress_callback_enabled: bool = Field(default=True, description="启用进度回调")


class KnowledgeBaseConfig(BaseModel):
    """知识库配置"""
    path: str = Field(default="data/drug_knowledge.json", description="药品知识库路径")
    auto_reload: bool = Field(default=False, description="自动热重载知识库")


class LoggingConfig(BaseModel):
    """日志配置"""
    level: str = Field(default="INFO", description="日志级别")
    format: str = Field(
        default="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        description="日志格式"
    )
    file_enabled: bool = Field(default=False, description="启用文件日志")
    file_path: str = Field(default="logs/order_court.log", description="日志文件路径")


class ReportConfig(BaseModel):
    """报告配置"""
    default_format: str = Field(default="terminal", description="默认报告格式")
    output_dir: str = Field(default="output", description="报告输出目录")

    @field_validator("default_format")
    @classmethod
    def validate_format(cls, v: str) -> str:
        allowed = ["json", "markdown", "terminal"]
        if v.lower() not in allowed:
            raise ValueError(f"格式必须是 {allowed} 之一")
        return v.lower()


class DataConfig(BaseModel):
    """数据配置"""
    sample_data_path: str = Field(default="data/sample_orders.json", description="示例数据路径")
    test_data_path: str = Field(default="data/test_orders.json", description="测试数据路径")


class AgentConfig(BaseModel):
    """Agent 配置"""
    prosecution_style: str = Field(default="formal", description="起诉方风格")
    defense_style: str = Field(default="professional", description="辩护方风格")
    judge_style: str = Field(default="authoritative", description="法官风格")


class Config(BaseModel):
    """应用配置"""
    anthropic: AnthropicConfig = Field(default_factory=AnthropicConfig)
    trial: TrialConfig = Field(default_factory=TrialConfig)
    knowledge_base: KnowledgeBaseConfig = Field(default_factory=KnowledgeBaseConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    report: ReportConfig = Field(default_factory=ReportConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)

    # 内部状态
    _loaded: bool = False
    _env_path: Path | None = None


# 全局配置实例
_config: Config | None = None


def load_config(env_path: str | None = None, verbose: bool = False) -> Config:
    """加载配置

    Args:
        env_path: .env 文件路径，默认为项目根目录的 .env
        verbose: 是否显示详细日志

    Returns:
        Config: 配置对象
    """
    global _config

    if _config is not None and _config._loaded:
        return _config

    # 确定 .env 文件路径
    env_file = Path(env_path) if env_path else PROJECT_ROOT / ".env"

    # 加载 .env 文件
    if env_file.exists():
        load_dotenv(env_file)
        logger.debug(f"已加载环境变量文件: {env_file}")
    else:
        logger.debug(f"未找到环境变量文件: {env_file}，将使用默认值")

    # 构建配置
    config = Config(
        anthropic=AnthropicConfig(
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            model=os.getenv("ANTHROPIC_MODEL", "claude-opus-4-5"),
            max_tokens=_parse_int_env("ANTHROPIC_MAX_TOKENS", 4096),
            temperature=_parse_float_env("ANTHROPIC_TEMPERATURE", 0.7),
        ),
        trial=TrialConfig(
            timeout=_parse_int_env("TRIAL_TIMEOUT", 300),
            max_workers=_parse_int_env("TRIAL_MAX_WORKERS", 4),
            mock_mode=os.getenv("TRIAL_MOCK_MODE", "true").lower() != "false",
            progress_callback_enabled=os.getenv("TRIAL_PROGRESS_CALLBACK", "true").lower() != "false",
        ),
        knowledge_base=KnowledgeBaseConfig(
            path=os.getenv("KNOWLEDGE_BASE_PATH", "data/drug_knowledge.json"),
            auto_reload=os.getenv("KNOWLEDGE_BASE_AUTO_RELOAD", "false").lower() == "true",
        ),
        logging=LoggingConfig(
            level=os.getenv("LOG_LEVEL", "INFO"),
            format=os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
            file_enabled=os.getenv("LOG_FILE_ENABLED", "false").lower() == "true",
            file_path=os.getenv("LOG_FILE_PATH", "logs/order_court.log"),
        ),
        report=ReportConfig(
            default_format=os.getenv("REPORT_DEFAULT_FORMAT", "terminal"),
            output_dir=os.getenv("REPORT_OUTPUT_DIR", "output"),
        ),
        data=DataConfig(
            sample_data_path=os.getenv("DATA_SAMPLE_PATH", "data/sample_orders.json"),
            test_data_path=os.getenv("DATA_TEST_PATH", "data/test_orders.json"),
        ),
        agent=AgentConfig(
            prosecution_style=os.getenv("AGENT_PROSECUTION_STYLE", "formal"),
            defense_style=os.getenv("AGENT_DEFENSE_STYLE", "professional"),
            judge_style=os.getenv("AGENT_JUDGE_STYLE", "authoritative"),
        ),
    )

    config._loaded = True
    config._env_path = env_file

    _config = config

    if verbose:
        logger.info(f"配置已加载（来源: {env_file}）")
        logger.info(f"  - API 密钥: {'已设置' if config.anthropic.api_key else '未设置'}")
        logger.info(f"  - 模型: {config.anthropic.model}")
        logger.info(f"  - 模拟模式: {config.trial.mock_mode}")
        logger.info(f"  - 超时: {config.trial.timeout}秒")
        logger.info(f"  - 并行工作数: {config.trial.max_workers}")

    return config


def get_config() -> Config:
    """获取全局配置实例

    Returns:
        Config: 配置对象

    Raises:
        RuntimeError: 如果配置未加载
    """
    global _config
    if _config is None or not _config._loaded:
        raise RuntimeError("配置未加载，请先调用 load_config()")
    return _config


def reload_config() -> Config:
    """重新加载配置"""
    global _config
    _config = None
    return load_config()


def validate_config(config: Config | None = None) -> list[str]:
    """验证配置有效性

    Args:
        config: 要验证的配置，默认为全局配置

    Returns:
        List[str]: 验证错误列表，空列表表示验证通过
    """
    if config is None:
        config = get_config()

    errors: list[str] = []

    # 验证 API 密钥
    if not config.anthropic.api_key:
        errors.append("ANTHROPIC_API_KEY 未设置，将使用模拟模式")

    # 验证模型
    valid_models = ["claude-opus-4-5", "claude-sonnet-4-6", "claude-haiku-4-5-20251001"]
    if config.anthropic.model not in valid_models:
        errors.append(f"模型 {config.anthropic.model} 不在已知模型列表中")

    # 验证知识库路径
    kb_path = PROJECT_ROOT / config.knowledge_base.path
    if not kb_path.exists():
        errors.append(f"知识库文件不存在: {kb_path}")

    # 验证超时设置
    if config.trial.timeout < 10:
        errors.append("超时时间过短（建议 >= 10秒）")

    # 验证并行工作数
    if config.trial.max_workers < 1:
        errors.append("并行工作数必须 >= 1")

    return errors


def _parse_int_env(key: str, default: int) -> int:
    """解析整数环境变量"""
    try:
        value = os.getenv(key)
        if value:
            return int(value)
    except (ValueError, TypeError):
        pass
    return default


def _parse_float_env(key: str, default: float) -> float:
    """解析浮点数环境变量"""
    try:
        value = os.getenv(key)
        if value:
            return float(value)
    except (ValueError, TypeError):
        pass
    return default


# 便捷函数
def get_api_key() -> str | None:
    """获取 API 密钥"""
    try:
        return get_config().anthropic.api_key
    except RuntimeError:
        return os.getenv("ANTHROPIC_API_KEY")


def get_model() -> str:
    """获取默认模型"""
    try:
        return get_config().anthropic.model
    except RuntimeError:
        return os.getenv("ANTHROPIC_MODEL", "claude-opus-4-5")


def is_mock_mode() -> bool:
    """是否使用模拟模式"""
    try:
        return get_config().trial.mock_mode
    except RuntimeError:
        return os.getenv("TRIAL_MOCK_MODE", "true").lower() != "false"


def get_timeout() -> int:
    """获取超时时间"""
    try:
        return get_config().trial.timeout
    except RuntimeError:
        return _parse_int_env("TRIAL_TIMEOUT", 300)


def get_max_workers() -> int:
    """获取最大并行工作数"""
    try:
        return get_config().trial.max_workers
    except RuntimeError:
        return _parse_int_env("TRIAL_MAX_WORKERS", 4)
