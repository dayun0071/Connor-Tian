import logging

from ..storage.transactions import configure_storage
from .app import create_app
from ..errors import DatabaseError
from ..storage.database import (
    build_engine,
    close_engine,
    create_tables,
)

logger = logging.getLogger(__name__)


def main():
    logging.basicConfig(
        filename="portfolio_tracker.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        encoding="utf-8",
    )

    logger.info("Application started")

    engine = None
    exit_code = 0

    try:
        engine = build_engine()
        create_tables(engine)
        configure_storage(engine)
        logger.info("Database initialized")

        app = create_app()
        app.run(debug=False, use_reloader=False)

    except DatabaseError as error:
        logger.exception("Database operation failed")
        print(f"Database problem: {error}")
        print("Details are in portfolio_tracker.log.")
        exit_code = 1

    except (EOFError, KeyboardInterrupt):
        logger.info(
            "Application closed by end of input "
            "or keyboard interruption"
        )
        print("\nGoodbye!")

    except Exception:
        logger.exception("Unexpected application failure")
        print(
            "An unexpected problem occurred. "
            "Details are in portfolio_tracker.log."
        )
        exit_code = 1

    finally:
        configure_storage(None)
        if engine is not None:
            try:
                close_engine(engine)
            except Exception:
                logger.exception("Database cleanup failed")
                print(
                    "Could not finish database cleanup. "
                    "Details are in portfolio_tracker.log."
                )
                exit_code = 1

        logger.info("Application stopped")

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())