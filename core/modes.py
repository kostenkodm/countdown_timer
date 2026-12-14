from datetime import datetime, timedelta


def seconds_until(value, now=None):
    now = datetime.now() if now is None else now
    parts = value.strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError("Введите время ЧЧ:ММ или ЧЧ:ММ:СС")
    h, m, s = [int(x) for x in parts] + ([0] if len(parts) == 2 else [])
    target = now.replace(hour=h, minute=m, second=s, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


def parse_sequence(value):
    stages = []
    for raw in value.replace(";", "\n").splitlines():
        line = raw.strip()
        if not line:
            continue
        name, separator, duration = line.rpartition("|")
        if not separator:
            name, duration = f"Этап {len(stages)+1}", line
        parts = [int(p) for p in duration.strip().split(":")]
        if len(parts) == 1:
            seconds = parts[0] * 60
        elif len(parts) == 2 and 0 <= parts[1] < 60:
            seconds = parts[0] * 60 + parts[1]
        else:
            raise ValueError("Длительность: минуты или ММ:СС")
        if not 0 < seconds <= 86400:
            raise ValueError("Этап должен длиться от 1 секунды до 24 часов")
        stages.append((name.strip() or f"Этап {len(stages)+1}", seconds))
    if not stages:
        raise ValueError("Добавьте хотя бы один этап")
    return stages
