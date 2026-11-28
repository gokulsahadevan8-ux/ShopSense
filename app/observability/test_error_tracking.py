
from langfuse import observe

from app.observability.langfuse_client import flush_langfuse


@observe(name="shopsense_error_tracking_test")
def test_error_tracking():
    try:
        raise ValueError(
            "ShopSense controlled error-tracking test"
        )
    except ValueError as error:
        raise error


if __name__ == "__main__":
    try:
        test_error_tracking()
    except ValueError as error:
        print("Expected test error captured:", error)
    finally:
        flush_langfuse()

    print("Error-tracking test completed.")
