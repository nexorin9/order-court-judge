"""性能优化模块 - 提供缓存、异步处理和性能监控"""
import asyncio
import hashlib
import logging
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar('T')


@dataclass
class PerformanceMetrics:
    """性能指标"""
    operation_name: str
    start_time: float
    end_time: float | None = None
    duration_seconds: float | None = None
    memory_before: int | None = None
    memory_after: int | None = None
    tokens_used: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    thread_id: int | None = None

    def finish(self) -> None:
        """标记操作完成并计算耗时"""
        self.end_time = time.time()
        self.duration_seconds = self.end_time - self.start_time

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation": self.operation_name,
            "duration_seconds": self.duration_seconds,
            "tokens_used": self.tokens_used,
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "timestamp": datetime.fromtimestamp(self.start_time).isoformat()
        }


class PerformanceMonitor:
    """性能监控器"""

    def __init__(self, max_history: int = 1000):
        """
        初始化性能监控器

        Args:
            max_history: 最大保存历史记录数
        """
        self._metrics: list[PerformanceMetrics] = []
        self._max_history = max_history
        self._lock = threading.Lock()
        self._active_metrics: dict[str, PerformanceMetrics] = {}

    def start_operation(self, operation_name: str) -> str:
        """
        开始一个操作并返回操作ID

        Args:
            operation_name: 操作名称

        Returns:
            操作ID
        """
        metric_id = f"{operation_name}_{time.time()}_{id(threading.current_thread())}"
        metric = PerformanceMetrics(
            operation_name=operation_name,
            start_time=time.time(),
            thread_id=threading.get_ident()
        )
        with self._lock:
            self._active_metrics[metric_id] = metric
        return metric_id

    def finish_operation(
        self,
        metric_id: str,
        tokens_used: int = 0,
        cache_hits: int = 0,
        cache_misses: int = 0
    ) -> PerformanceMetrics | None:
        """
        标记操作完成

        Args:
            metric_id: 操作ID
            tokens_used: 使用的 token 数
            cache_hits: 缓存命中数
            cache_misses: 缓存未命中数

        Returns:
            性能指标对象
        """
        with self._lock:
            if metric_id not in self._active_metrics:
                return None

            metric = self._active_metrics.pop(metric_id)
            metric.finish()
            metric.tokens_used = tokens_used
            metric.cache_hits = cache_hits
            metric.cache_misses = cache_misses

            self._metrics.append(metric)

            # 保持历史记录在限制内
            if len(self._metrics) > self._max_history:
                self._metrics = self._metrics[-self._max_history:]

            return metric

    def get_summary(self) -> dict[str, Any]:
        """获取性能汇总"""
        with self._lock:
            if not self._metrics:
                return {"total_operations": 0}

            total_duration = sum(m.duration_seconds or 0 for m in self._metrics)
            total_tokens = sum(m.tokens_used for m in self._metrics)
            total_cache_hits = sum(m.cache_hits for m in self._metrics)
            total_cache_misses = sum(m.cache_misses for m in self._metrics)

            # 按操作类型分组
            by_operation: dict[str, dict[str, Any]] = {}
            for m in self._metrics:
                if m.operation_name not in by_operation:
                    by_operation[m.operation_name] = {
                        "count": 0,
                        "total_duration": 0.0,
                        "avg_duration": 0.0,
                        "min_duration": float('inf'),
                        "max_duration": 0.0
                    }
                op_stats = by_operation[m.operation_name]
                op_stats["count"] += 1
                duration = m.duration_seconds or 0
                op_stats["total_duration"] += duration
                op_stats["min_duration"] = min(op_stats["min_duration"], duration)
                op_stats["max_duration"] = max(op_stats["max_duration"], duration)

            # 计算平均值
            for op_stats in by_operation.values():
                if op_stats["count"] > 0:
                    op_stats["avg_duration"] = op_stats["total_duration"] / op_stats["count"]
                if op_stats["min_duration"] == float('inf'):
                    op_stats["min_duration"] = 0

            return {
                "total_operations": len(self._metrics),
                "total_duration_seconds": total_duration,
                "total_tokens": total_tokens,
                "cache_hit_rate": (
                    total_cache_hits / (total_cache_hits + total_cache_misses)
                    if (total_cache_hits + total_cache_misses) > 0 else 0
                ),
                "by_operation": by_operation
            }

    def reset(self) -> None:
        """重置监控数据"""
        with self._lock:
            self._metrics.clear()
            self._active_metrics.clear()


class TokenOptimizer:
    """LLM Token 优化器"""

    # 模板缓存，避免重复构建
    _template_cache: dict[str, str] = {}
    _cache_lock = threading.Lock()

    @classmethod
    def get_cached_template(cls, key: str, factory: Callable[[], str]) -> str:
        """
        获取或创建缓存的模板

        Args:
            key: 模板键
            factory: 模板工厂函数

        Returns:
            模板字符串
        """
        with cls._cache_lock:
            if key not in cls._template_cache:
                cls._template_cache[key] = factory()
            return cls._template_cache[key]

    @classmethod
    def estimate_tokens(cls, text: str) -> int:
        """
        估算文本的 token 数（中文约 2 字符/token，英文约 4 字符/token）

        Args:
            text: 输入文本

        Returns:
            估算的 token 数
        """
        if not text:
            return 0

        # 简单的估算：中文按字符数/2，英文按空格分隔的词数*1.3
        chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        other_chars = len(text) - chinese_chars
        english_words = len(text.split())

        return int(chinese_chars / 2 + english_words * 1.3 + other_chars * 0.25)

    @classmethod
    def compress_prompt(cls, prompt: str, max_tokens: int | None = None) -> str:
        """
        压缩 prompt 以减少 token 消耗

        Args:
            prompt: 原始 prompt
            max_tokens: 最大 token 数限制

        Returns:
            压缩后的 prompt
        """
        if max_tokens is None:
            return prompt

        current_tokens = cls.estimate_tokens(prompt)
        if current_tokens <= max_tokens:
            return prompt

        # 逐步压缩
        compressed = prompt
        compression_targets = [
            ("\n\n\n", "\n\n"),  # 减少多余空行
            ("    ", "  "),  # 减少缩进
            ("\n  ", "\n"),
        ]

        for old, new in compression_targets:
            while old in compressed and cls.estimate_tokens(compressed) > max_tokens:
                compressed = compressed.replace(old, new)

        return compressed

    @classmethod
    def build_efficient_prompt(
        cls,
        template: str,
        context: dict[str, Any],
        max_tokens: int | None = None
    ) -> str:
        """
        构建高效的 prompt，使用缓存模板

        Args:
            template: 模板键
            context: 上下文数据
            max_tokens: 最大 token 数

        Returns:
            处理后的 prompt
        """
        prompt = cls.get_cached_template(
            template,
            lambda: template
        )

        # 格式化
        try:
            formatted = prompt.format(**context)
        except KeyError:
            # 如果格式化失败，返回原始模板
            return prompt

        # 压缩
        return cls.compress_prompt(formatted, max_tokens)


class AsyncBatchProcessor:
    """异步批量处理器"""

    def __init__(
        self,
        max_concurrent: int = 4,
        executor: ThreadPoolExecutor | None = None
    ):
        """
        初始化异步批量处理器

        Args:
            max_concurrent: 最大并发数
            executor: 线程池执行器
        """
        self.max_concurrent = max_concurrent
        self._executor = executor or ThreadPoolExecutor(max_workers=max_concurrent)
        self._semaphore: asyncio.Semaphore | None = None

    async def process_async(
        self,
        items: list[Any],
        processor: Callable[[Any], Any],
        timeout: float | None = None
    ) -> list[Any]:
        """
        异步处理批量任务

        Args:
            items: 待处理项目列表
            processor: 处理函数（同步）
            timeout: 超时时间（秒）

        Returns:
            处理结果列表
        """
        loop = asyncio.get_event_loop()

        async def process_with_semaphore(item):
            async with self._semaphore:
                return await loop.run_in_executor(self._executor, processor, item)

        self._semaphore = asyncio.Semaphore(self.max_concurrent)

        tasks = [process_with_semaphore(item) for item in items]

        try:
            if timeout:
                results = await asyncio.wait_for(asyncio.gather(*tasks), timeout=timeout)
            else:
                results = await asyncio.gather(*tasks)
            return list(results)
        except asyncio.TimeoutError:
            logger.warning(f"异步批量处理超时: timeout={timeout}s")
            # 返回已完成的结果
            done, pending = await asyncio.wait(tasks, timeout=0)
            return [t.result() for t in done]

    def process_batch_sync(
        self,
        items: list[Any],
        processor: Callable[[Any], Any],
        max_workers: int | None = None
    ) -> list[Any]:
        """
        同步批量处理（使用线程池）

        Args:
            items: 待处理项目列表
            processor: 处理函数
            max_workers: 最大工作线程数

        Returns:
            处理结果列表
        """
        executor = ThreadPoolExecutor(max_workers=max_workers) if max_workers else self._executor

        results = []
        with executor:
            futures = [executor.submit(processor, item) for item in items]
            for future in futures:
                try:
                    results.append(future.result())
                except Exception as e:
                    logger.error(f"批量处理任务失败: {e}")
                    results.append(None)

        return results


class DrugDatabaseCache:
    """药品知识库缓存"""

    def __init__(self, drug_database, max_size: int = 1000):
        """
        初始化缓存

        Args:
            drug_database: 药品知识库实例
            max_size: 最大缓存条目数
        """
        self._db = drug_database
        self._max_size = max_size
        self._cache: dict[str, Any] = {}
        self._access_order: list[str] = []
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def _make_key(self, drug_name: str, **kwargs) -> str:
        """生成缓存键"""
        key_parts = [drug_name]
        for k, v in sorted(kwargs.items()):
            key_parts.append(f"{k}={v}")
        key_str = "|".join(key_parts)
        return hashlib.md5(key_str.encode()).hexdigest()

    def _get_cached(self, key: str) -> Any | None:
        """获取缓存（LRU）"""
        with self._lock:
            if key in self._cache:
                # 更新访问顺序
                if key in self._access_order:
                    self._access_order.remove(key)
                self._access_order.append(key)
                self._hits += 1
                return self._cache[key]
            self._misses += 1
            return None

    def _set_cached(self, key: str, value: Any) -> None:
        """设置缓存（LRU）"""
        with self._lock:
            if key in self._cache:
                self._cache[key] = value
            else:
                # LRU 淘汰
                while len(self._cache) >= self._max_size and self._access_order:
                    oldest_key = self._access_order.pop(0)
                    del self._cache[oldest_key]

                self._cache[key] = value
                self._access_order.append(key)

    def get_drug(self, drug_name: str) -> Any | None:
        """获取药品信息（带缓存）"""
        key = self._make_key(drug_name)
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        result = self._db.get_drug(drug_name)
        self._set_cached(key, result)
        return result

    def check_interactions(self, drug_names: list[str]) -> list[Any]:
        """检查药物相互作用（带缓存）"""
        key = self._make_key("interactions", drugs=",".join(sorted(drug_names)))
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        result = self._db.check_interactions(drug_names)
        self._set_cached(key, result)
        return result

    def check_contraindications(self, drug_name: str, **kwargs) -> list[Any]:
        """检查禁忌症（带缓存）"""
        key = self._make_key(f"contraf_{drug_name}", **kwargs)
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        result = self._db.check_contraindications(drug_name, **kwargs)
        self._set_cached(key, result)
        return result

    def check_dosage(self, drug_name: str, single_dose: float, **kwargs) -> dict[str, Any]:
        """检查剂量（带缓存）"""
        key = self._make_key(f"dosage_{drug_name}", dose=single_dose, **kwargs)
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        result = self._db.check_dosage(drug_name, single_dose, **kwargs)
        self._set_cached(key, result)
        return result

    def get_stats(self) -> dict[str, Any]:
        """获取缓存统计"""
        with self._lock:
            total = self._hits + self._misses
            return {
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": self._hits / total if total > 0 else 0,
                "size": len(self._cache),
                "max_size": self._max_size
            }

    def clear(self) -> None:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            self._access_order.clear()
            self._hits = 0
            self._misses = 0


# 全局性能监控器实例
_global_monitor = PerformanceMonitor()


def get_global_monitor() -> PerformanceMonitor:
    """获取全局性能监控器"""
    return _global_monitor
