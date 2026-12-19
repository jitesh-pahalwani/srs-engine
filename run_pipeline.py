from pathlib import Path
import yaml
from dotenv import load_dotenv
from core.pipeline import run_pipeline


def main() -> None:
    root = Path(__file__).parent
    load_dotenv(root / ".env")
    config_path = root / "config.yaml"
    if not config_path.exists():
        raise FileNotFoundError(
            "config.yaml not found. Copy config.yaml.example to config.yaml and fill in your values."
        )
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    run_pipeline(config)


if __name__ == "__main__":
    main()
