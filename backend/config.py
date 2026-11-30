"""Chemins de données partagés. TURBOCHAT_DATA_DIR permet de les déplacer (tests, Docker)."""
import os

DATA_DIR = os.path.abspath(
    os.environ.get(
        "TURBOCHAT_DATA_DIR",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"),
    )
)
