import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Import PGN games and print basic stats.")
    parser.add_argument("pgn_path", type=Path)
    parser.add_argument(
        "--style",
        action="store_true",
        help="Print a rule-based style profile instead of import stats.",
    )
    args = parser.parse_args()

    try:
        from app.services.pgn_importer import import_pgn
        from app.services.style_analyzer import analyze_style
    except ModuleNotFoundError as exc:
        if exc.name == "chess":
            parser.exit(
                1,
                "Missing dependency: python-chess.\n"
                "Run this command with the project virtual environment:\n"
                r".\.venv\Scripts\python.exe -m app.cli.import_pgn path\to\games.pgn"
                "\n",
            )
        raise

    result = import_pgn(args.pgn_path)
    output = analyze_style(result).to_dict() if args.style else result.stats.to_dict()
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
