from datetime import datetime, time, timezone as dt_timezone, timedelta

def beijing_day_start() -> datetime:
    """北京时间今天 00:00 的 UTC naive 时间。"""
    now_beijing = datetime.now(dt_timezone(timedelta(hours=8)))
    start_beijing = datetime.combine(now_beijing.date(), time.min)
    return start_beijing - timedelta(hours=8)
