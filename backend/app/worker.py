from app.jobs import run_one, log
import logging
import time

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    while True:
        try:
            if not run_one():
                time.sleep(2)
        except Exception as exc:
            log.error("worker failure=%s", type(exc).__name__)
            time.sleep(5)
