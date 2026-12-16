from hatchet_sdk import Context
from hatchet_sdk.utils.typing import LogLevel
from hatchet_sdk.worker.runner.utils.capture_logs import LogRecord


def log_to_server(
    context: Context,
    message: str,
    level: LogLevel = LogLevel.INFO,
) -> None:
    context._log_sender.publish(
        record=LogRecord(
            message=message,
            task_run_external_id=context._task_run_external_id,
            level=level,
            task_retry_count=context.retry_count,
        )
    )
