import pytest

from cards import report


@pytest.fixture(scope="session")
def result():
    return report.run(draw=False)
