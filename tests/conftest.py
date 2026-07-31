import pytest
from app.processing.spark_pipeline import get_spark


@pytest.fixture(scope="session")
def spark():
    session = get_spark(app_name="SignalWatch-tests")
    yield session
    session.stop()
