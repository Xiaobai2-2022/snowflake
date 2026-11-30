from datetime import datetime

_quiet = False

def set_quiet(enabled: bool) -> None:
    global _quiet
    _quiet = enabled

def _log(text: str, color: str, prefix: str = "") -> None:
    if _quiet and prefix not in {"SUCCESS", "FAIL"}:
        return

    time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    reset = "\033[0m"
    print(f"{color}[{time}] [{prefix:^7}] {text}{reset}")

def log_success(text: str) -> None:
    _log(text, "\033[32m", "SUCCESS")

def log_fail(text: str) -> None:
    _log(text, "\033[31m", "FAIL")

def log_warning(text: str) -> None:
    _log(text, "\033[33m", "WARNING")

def log_info(text: str) -> None:
    _log(text, "\033[36m", "INFO")
