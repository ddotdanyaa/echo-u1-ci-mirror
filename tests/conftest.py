# поломка 2: временный сбой инфраструктуры (код 137) только при первой попытке запуска
import os
if os.path.exists(os.path.join(os.path.dirname(__file__), "..", "DRILL_137")) and os.environ.get("GITHUB_RUN_ATTEMPT") == "1":
    os._exit(137)
