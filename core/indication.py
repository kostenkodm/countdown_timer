"""One percentage-based phase for timer text, bar, and control panel."""
def phase(remaining, duration, warning_percent=25, critical_percent=10, enabled=True):
    if remaining <= 0:
        return "overtime"
    if not enabled or duration <= 0:
        return "normal"
    percentage = 100 * remaining / duration
    if percentage <= critical_percent:
        return "critical"
    if percentage <= warning_percent:
        return "warning"
    return "normal"
