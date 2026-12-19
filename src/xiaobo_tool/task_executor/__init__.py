"""通用任务执行框架，支持同步多线程与异步并发，提供重试、代理池、回调等能力。"""
from .exceptions import TaskFailed
from .executor import AsyncTaskExecutor, TaskExecutor
from .manager import AsyncTaskManager, TaskManager
from .models import Target

__all__ = [
    'AsyncTaskExecutor',
    'AsyncTaskManager',
    'Target',
    'TaskExecutor',
    'TaskFailed',
    'TaskManager',
]
