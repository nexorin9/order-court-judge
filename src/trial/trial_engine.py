"""审判引擎 - 实现完整的审判流程：起诉->辩护->裁决"""
import asyncio
import logging
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

from ..agents.defense import DefenseAgent, DefenseResult
from ..agents.judge import JudgeAgent, JudgeResult
from ..agents.prosecutor import ProsecutionResult, ProsecutorAgent
from ..evidence.evidence_extractor import EvidenceExtractor
from ..exceptions import TrialTimeoutError
from ..models.evidence import EvidenceBundle
from ..models.order import Order
from ..models.patient import Patient
from ..performance import AsyncBatchProcessor, PerformanceMonitor, get_global_monitor
from .trial_context import TrialContext

logger = logging.getLogger(__name__)


class TrialStatus(str, Enum):
    """审判状态枚举"""
    PENDING = "pending"      # 等待开始
    IN_PROGRESS = "in_progress"  # 进行中
    PROSECUTION_PHASE = "prosecution_phase"  # 起诉阶段
    DEFENSE_PHASE = "defense_phase"          # 辩护阶段
    JUDGMENT_PHASE = "judgment_phase"         # 裁决阶段
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"        # 失败
    TIMEOUT = "timeout"      # 超时
    CANCELLED = "cancelled"  # 取消


@dataclass
class TrialProgress:
    """审判进度"""
    trial_id: str
    status: TrialStatus = TrialStatus.PENDING
    current_phase: str = ""
    phases_completed: list[str] = field(default_factory=list)
    phases_in_progress: list[str] = field(default_factory=list)

    # 时间信息
    start_time: datetime | None = None
    end_time: datetime | None = None
    phase_start_times: dict[str, datetime] = field(default_factory=dict)

    # 统计数据
    total_phases: int = 3
    completed_phases: int = 0
    evidence_count: int = 0

    # 错误信息
    error_message: str = ""

    def progress_percentage(self) -> float:
        """计算进度百分比"""
        if self.total_phases == 0:
            return 0.0
        return (self.completed_phases / self.total_phases) * 100

    def current_phase_duration(self) -> float | None:
        """获取当前阶段持续时间（秒）"""
        if self.current_phase and self.current_phase in self.phase_start_times:
            return (datetime.now() - self.phase_start_times[self.current_phase]).total_seconds()
        return None


@dataclass
class TrialResult:
    """审判结果"""
    trial_id: str
    order_id: str
    patient_id: str
    status: TrialStatus

    # 上下文
    context: TrialContext | None = None

    # 各方结果
    prosecution_result: ProsecutionResult | None = None
    defense_result: DefenseResult | None = None
    judge_result: JudgeResult | None = None

    # 进度
    progress: TrialProgress | None = None

    # 时间信息
    start_time: datetime | None = None
    end_time: datetime | None = None
    total_duration_seconds: float | None = None

    # 错误信息
    error: str | None = None

    # 元信息
    model_used: str | None = None


@dataclass
class BatchTrialResult:
    """批量审判结果"""
    batch_id: str
    total_orders: int
    successful_trials: int = 0
    failed_trials: int = 0
    timed_out_trials: int = 0

    results: list[TrialResult] = field(default_factory=list)
    start_time: datetime | None = None
    end_time: datetime | None = None

    def success_rate(self) -> float:
        """计算成功率"""
        if self.total_orders == 0:
            return 0.0
        return (self.successful_trials / self.total_orders) * 100


class TrialEngine:
    """
    审判引擎 - 控制完整的三阶段审判流程

    审判流程：
    1. 准备阶段 - 构建上下文，提取证据
    2. 起诉阶段 - 起诉方 Agent 分析风险证据
    3. 辩护阶段 - 辩护方 Agent 分析合理性证据
    4. 裁决阶段 - 法官 Agent 综合双方观点做出裁决
    """

    DEFAULT_TIMEOUT = 300  # 默认超时时间（秒）

    def __init__(
        self,
        evidence_extractor: EvidenceExtractor | None = None,
        prosecutor_agent: ProsecutorAgent | None = None,
        defense_agent: DefenseAgent | None = None,
        judge_agent: JudgeAgent | None = None,
        default_timeout: int = DEFAULT_TIMEOUT,
        performance_monitor: PerformanceMonitor | None = None,
        enable_async: bool = True
    ):
        """
        初始化审判引擎

        Args:
            evidence_extractor: 证据提取引擎
            prosecutor_agent: 起诉方 Agent
            defense_agent: 辩护方 Agent
            judge_agent: 法官 Agent
            default_timeout: 默认超时时间（秒）
            performance_monitor: 性能监控器（默认使用全局监控器）
            enable_async: 是否启用异步批量处理
        """
        self.evidence_extractor = evidence_extractor or EvidenceExtractor()
        self.prosecutor_agent = prosecutor_agent or ProsecutorAgent()
        self.defense_agent = defense_agent or DefenseAgent()
        self.judge_agent = judge_agent or JudgeAgent()
        self.default_timeout = default_timeout
        self.performance_monitor = performance_monitor or get_global_monitor()
        self.enable_async = enable_async
        self._async_processor = AsyncBatchProcessor(max_concurrent=4) if enable_async else None

        logger.info("审判引擎初始化完成")

    def conduct_trial(
        self,
        order: Order,
        patient: Patient,
        related_orders: list[Order] | None = None,
        timeout: int | None = None,
        progress_callback: Callable[[TrialProgress], None] | None = None
    ) -> TrialResult:
        """
        执行单条医嘱的审判

        Args:
            order: 待审判医嘱
            patient: 患者信息
            related_orders: 相关医嘱列表
            timeout: 超时时间（秒）
            progress_callback: 进度回调函数

        Returns:
            TrialResult: 审判结果
        """
        # 开始性能追踪
        metric_id = self.performance_monitor.start_operation("conduct_trial")

        trial_id = f"TR-{uuid.uuid4().hex[:8].upper()}"
        timeout = timeout or self.default_timeout

        logger.info(f"审判开始: trial_id={trial_id}, order={order.order_id}")

        result = TrialResult(
            trial_id=trial_id,
            order_id=order.order_id,
            patient_id=patient.patient_id,
            status=TrialStatus.IN_PROGRESS,
            start_time=datetime.now()
        )

        progress = TrialProgress(trial_id=trial_id)
        result.progress = progress

        start_time = time.time()

        # 累计 token 使用量
        total_tokens = 0

        try:
            # 创建审判上下文
            context = self._create_trial_context(trial_id, order, patient)
            result.context = context

            # 阶段1: 证据提取
            progress.status = TrialStatus.IN_PROGRESS
            progress.current_phase = "evidence_extraction"
            progress.phase_start_times["evidence_extraction"] = datetime.now()
            progress.phases_in_progress = ["evidence_extraction"]

            if progress_callback:
                progress_callback(progress)

            prosecution_bundle, defense_bundle = self._extract_evidences(
                order, patient, related_orders
            )
            context.evidence_bundle = prosecution_bundle
            progress.evidence_count = len(prosecution_bundle.evidences)

            self._complete_phase(progress, "evidence_extraction")

            # 阶段2: 起诉阶段
            progress.status = TrialStatus.PROSECUTION_PHASE
            progress.current_phase = "prosecution"
            progress.phase_start_times["prosecution"] = datetime.now()
            progress.phases_in_progress = ["prosecution"]

            if progress_callback:
                progress_callback(progress)

            prosecution_result = self._conduct_prosecution(
                context, order, patient, prosecution_bundle
            )
            context.integrate_prosecution(prosecution_result)
            result.prosecution_result = prosecution_result

            # 追踪 token 使用
            if prosecution_result.tokens_used:
                total_tokens += prosecution_result.tokens_used

            self._complete_phase(progress, "prosecution")

            # 检查超时
            elapsed = time.time() - start_time
            if elapsed > timeout:
                raise TrialTimeoutError(f"审判超时: 已用时 {elapsed:.1f} 秒")

            # 阶段3: 辩护阶段
            progress.status = TrialStatus.DEFENSE_PHASE
            progress.current_phase = "defense"
            progress.phase_start_times["defense"] = datetime.now()
            progress.phases_in_progress = ["defense"]

            if progress_callback:
                progress_callback(progress)

            defense_result = self._conduct_defense(
                context, order, patient, prosecution_bundle, defense_bundle
            )
            context.integrate_defense(defense_result)
            result.defense_result = defense_result

            # 追踪 token 使用
            if defense_result.tokens_used:
                total_tokens += defense_result.tokens_used

            self._complete_phase(progress, "defense")

            # 检查超时
            elapsed = time.time() - start_time
            if elapsed > timeout:
                raise TrialTimeoutError(f"审判超时: 已用时 {elapsed:.1f} 秒")

            # 阶段4: 裁决阶段
            progress.status = TrialStatus.JUDGMENT_PHASE
            progress.current_phase = "judgment"
            progress.phase_start_times["judgment"] = datetime.now()
            progress.phases_in_progress = ["judgment"]

            if progress_callback:
                progress_callback(progress)

            judge_result = self._conduct_judgment(
                context, order, patient, prosecution_result, defense_result
            )
            context.integrate_judge(judge_result)
            result.judge_result = judge_result

            # 追踪 token 使用
            if judge_result.tokens_used:
                total_tokens += judge_result.tokens_used

            self._complete_phase(progress, "judgment")

            # 验证上下文
            context.validate()

            # 审判完成
            result.status = TrialStatus.COMPLETED
            progress.status = TrialStatus.COMPLETED
            result.end_time = datetime.now()
            progress.completed_phases = progress.total_phases

            if progress_callback:
                progress_callback(progress)

            result.total_duration_seconds = time.time() - start_time

            logger.info(
                f"审判完成: trial_id={trial_id}, "
                f"decision={judge_result.verdict.decision.value if judge_result.verdict else 'N/A'}, "
                f"duration={result.total_duration_seconds:.1f}s"
            )

        except TrialTimeoutError as e:
            logger.warning(f"审判超时: trial_id={trial_id}, error={e}")
            result.status = TrialStatus.TIMEOUT
            progress.status = TrialStatus.TIMEOUT
            result.error = str(e)
            progress.error_message = str(e)
            result.end_time = datetime.now()
            result.total_duration_seconds = time.time() - start_time

        except Exception as e:
            logger.error(f"审判失败: trial_id={trial_id}, error={e}")
            result.status = TrialStatus.FAILED
            progress.status = TrialStatus.FAILED
            result.error = str(e)
            progress.error_message = str(e)
            result.end_time = datetime.now()
            result.total_duration_seconds = time.time() - start_time

        # 结束性能追踪
        self.performance_monitor.finish_operation(metric_id, total_tokens)

        return result

    def conduct_batch_trial(
        self,
        orders: list[Order],
        patients: list[Patient],
        related_orders_map: dict[str, list[Order]] | None = None,
        timeout_per_order: int | None = None,
        max_workers: int = 4,
        progress_callback: Callable[[int, int, TrialResult], None] | None = None
    ) -> BatchTrialResult:
        """
        执行批量医嘱审判

        Args:
            orders: 医嘱列表
            patients: 患者列表（与 orders 一一对应）
            related_orders_map: 相关医嘱映射 {order_id: related_orders}
            timeout_per_order: 每条医嘱的超时时间（秒）
            max_workers: 最大并行工作数
            progress_callback: 进度回调 (completed_count, total_count, result)

        Returns:
            BatchTrialResult: 批量审判结果
        """
        batch_id = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
        logger.info(f"批量审判开始: batch_id={batch_id}, total_orders={len(orders)}")

        result = BatchTrialResult(
            batch_id=batch_id,
            total_orders=len(orders),
            start_time=datetime.now()
        )

        # 构建患者映射
        patient_map = {p.patient_id: p for p in patients}

        def trial_worker(order: Order) -> TrialResult:
            """单条医嘱审判工作函数"""
            patient = patient_map.get(order.patient_id)
            if not patient:
                # 创建一个最小化的患者对象
                from ..models.patient import Patient
                patient = Patient(patient_id=order.patient_id)

            related_orders = related_orders_map.get(order.order_id) if related_orders_map else None

            return self.conduct_trial(
                order=order,
                patient=patient,
                related_orders=related_orders,
                timeout=timeout_per_order
            )

        # 并行执行审判
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_order = {
                executor.submit(trial_worker, order): order
                for order in orders
            }

            for future in as_completed(future_to_order):
                trial_result = future.result()
                result.results.append(trial_result)

                if trial_result.status == TrialStatus.COMPLETED:
                    result.successful_trials += 1
                elif trial_result.status == TrialStatus.TIMEOUT:
                    result.timed_out_trials += 1
                else:
                    result.failed_trials += 1

                if progress_callback:
                    completed_count = len(result.results)
                    progress_callback(completed_count, result.total_orders, trial_result)

        result.end_time = datetime.now()

        logger.info(
            f"批量审判完成: batch_id={batch_id}, "
            f"success={result.successful_trials}, "
            f"failed={result.failed_trials}, "
            f"timeout={result.timed_out_trials}"
        )

        return result

    async def conduct_batch_trial_async(
        self,
        orders: list[Order],
        patients: list[Patient],
        related_orders_map: dict[str, list[Order]] | None = None,
        timeout_per_order: int | None = None,
        max_concurrent: int = 4,
        progress_callback: Callable[[int, int, TrialResult], None] | None = None
    ) -> BatchTrialResult:
        """
        异步执行批量医嘱审判（asyncio 版本）

        Args:
            orders: 医嘱列表
            patients: 患者列表（与 orders 一一对应）
            related_orders_map: 相关医嘱映射 {order_id: related_orders}
            timeout_per_order: 每条医嘱的超时时间（秒）
            max_concurrent: 最大并发数
            progress_callback: 进度回调 (completed_count, total_count, result)

        Returns:
            BatchTrialResult: 批量审判结果
        """
        batch_id = f"BATCH-ASYNC-{uuid.uuid4().hex[:8].upper()}"
        logger.info(f"异步批量审判开始: batch_id={batch_id}, total_orders={len(orders)}")

        result = BatchTrialResult(
            batch_id=batch_id,
            total_orders=len(orders),
            start_time=datetime.now()
        )

        # 构建患者映射
        patient_map = {p.patient_id: p for p in patients}

        loop = asyncio.get_event_loop()

        async def trial_worker(order: Order) -> TrialResult:
            """异步单条医嘱审判工作函数"""
            patient = patient_map.get(order.patient_id)
            if not patient:
                from ..models.patient import Patient
                patient = Patient(patient_id=order.patient_id)

            related_orders = related_orders_map.get(order.order_id) if related_orders_map else None

            # 在线程池中执行同步的审判操作
            return await loop.run_in_executor(
                None,
                lambda: self.conduct_trial(
                    order=order,
                    patient=patient,
                    related_orders=related_orders,
                    timeout=timeout_per_order
                )
            )

        # 创建信号量控制并发
        semaphore = asyncio.Semaphore(max_concurrent)

        async def bounded_trial_worker(order: Order) -> TrialResult:
            async with semaphore:
                return await trial_worker(order)

        # 并发执行所有审判
        tasks = [bounded_trial_worker(order) for order in orders]

        try:
            # 使用 asyncio.wait_for 添加总超时
            completed_results = []
            for coro in asyncio.as_completed(tasks):
                try:
                    trial_result = await coro
                    completed_results.append(trial_result)
                    result.results.append(trial_result)

                    if trial_result.status == TrialStatus.COMPLETED:
                        result.successful_trials += 1
                    elif trial_result.status == TrialStatus.TIMEOUT:
                        result.timed_out_trials += 1
                    else:
                        result.failed_trials += 1

                    if progress_callback:
                        completed_count = len(result.results)
                        progress_callback(completed_count, result.total_orders, trial_result)

                except Exception as e:
                    logger.error(f"异步审判任务异常: {e}")
                    result.failed_trials += 1

        except Exception as e:
            logger.error(f"异步批量审判异常: {e}")

        result.end_time = datetime.now()

        logger.info(
            f"异步批量审判完成: batch_id={batch_id}, "
            f"success={result.successful_trials}, "
            f"failed={result.failed_trials}, "
            f"timeout={result.timed_out_trials}"
        )

        return result

    def _create_trial_context(
        self,
        trial_id: str,
        order: Order,
        patient: Patient
    ) -> TrialContext:
        """创建审判上下文"""
        context = TrialContext(context_id=trial_id)
        context.build_from_data(order, patient)
        return context

    def _extract_evidences(
        self,
        order: Order,
        patient: Patient,
        related_orders: list[Order] | None
    ) -> tuple[EvidenceBundle, EvidenceBundle]:
        """提取证据

        Returns:
            tuple: (prosecution_bundle, defense_bundle)
        """
        extraction_result = self.evidence_extractor.extract(
            order=order,
            patient=patient,
            related_orders=related_orders
        )

        prosecution_bundle = extraction_result.prosecution_bundle or EvidenceBundle(
            bundle_id=f"PROS-EMPTY-{order.order_id}",
            order_id=order.order_id,
            bundle_type="prosecution",
            evidences=[]
        )

        defense_bundle = extraction_result.defense_bundle or EvidenceBundle(
            bundle_id=f"DEF-EMPTY-{order.order_id}",
            order_id=order.order_id,
            bundle_type="defense",
            evidences=[]
        )

        return prosecution_bundle, defense_bundle

    def _conduct_prosecution(
        self,
        context: TrialContext,
        order: Order,
        patient: Patient,
        evidence_bundle: EvidenceBundle
    ) -> ProsecutionResult:
        """执行起诉阶段"""
        # 获取相关医嘱用于相互作用检查
        related_orders = context.related_orders

        return self.prosecutor_agent.prosecute(
            order=order,
            patient=patient,
            evidence_bundle=evidence_bundle,
            related_orders=related_orders
        )

    def _conduct_defense(
        self,
        context: TrialContext,
        order: Order,
        patient: Patient,
        prosecution_bundle: EvidenceBundle,
        defense_bundle: EvidenceBundle
    ) -> DefenseResult:
        """执行辩护阶段"""
        # 获取起诉方证据用于反驳
        prosecution_evidences = (
            context.prosecution_result.evidence_list
            if context.prosecution_result else None
        )

        return self.defense_agent.defend(
            order=order,
            patient=patient,
            evidence_bundle=defense_bundle,
            related_orders=context.related_orders,
            prosecution_evidence=prosecution_evidences
        )

    def _conduct_judgment(
        self,
        context: TrialContext,
        order: Order,
        patient: Patient,
        prosecution_result: ProsecutionResult,
        defense_result: DefenseResult
    ) -> JudgeResult:
        """执行裁决阶段"""
        return self.judge_agent.judge(
            order=order,
            patient=patient,
            prosecution_result=prosecution_result,
            defense_result=defense_result
        )

    def _complete_phase(self, progress: TrialProgress, phase_name: str) -> None:
        """标记阶段完成"""
        if phase_name in progress.phases_in_progress:
            progress.phases_in_progress.remove(phase_name)
        if phase_name not in progress.phases_completed:
            progress.phases_completed.append(phase_name)
        progress.completed_phases = len(progress.phases_completed)

    def get_trial_summary(self, result: TrialResult) -> dict[str, Any]:
        """获取审判摘要"""
        summary = {
            "trial_id": result.trial_id,
            "order_id": result.order_id,
            "patient_id": result.patient_id,
            "status": result.status.value,
            "duration_seconds": result.total_duration_seconds,
        }

        if result.judge_result and result.judge_result.verdict:
            summary["decision"] = result.judge_result.verdict.decision.value
            summary["risk_level"] = result.judge_result.risk_level
            summary["summary"] = result.judge_result.summary

        if result.context:
            summary["evidence_count"] = len(result.context.evidence_bundle.evidences) if result.context.evidence_bundle else 0

        return summary


def create_trial_engine(
    api_key: str | None = None,
    model: str = "claude-opus-4-5",
    mock_mode: bool = True,
    performance_monitor: PerformanceMonitor | None = None,
    enable_async: bool = True
) -> TrialEngine:
    """
    工厂函数：创建配置好的审判引擎

    Args:
        api_key: Anthropic API 密钥
        model: 使用的模型
        mock_mode: 是否使用模拟模式
        performance_monitor: 性能监控器
        enable_async: 是否启用异步批量处理

    Returns:
        TrialEngine: 配置好的审判引擎实例
    """
    evidence_extractor = EvidenceExtractor()

    prosecutor_agent = ProsecutorAgent(
        api_key=api_key,
        model=model,
        mock_mode=mock_mode
    )

    defense_agent = DefenseAgent(
        api_key=api_key,
        model=model,
        mock_mode=mock_mode
    )

    judge_agent = JudgeAgent(
        api_key=api_key,
        model=model,
        mock_mode=mock_mode
    )

    return TrialEngine(
        evidence_extractor=evidence_extractor,
        prosecutor_agent=prosecutor_agent,
        defense_agent=defense_agent,
        judge_agent=judge_agent,
        performance_monitor=performance_monitor,
        enable_async=enable_async
    )
