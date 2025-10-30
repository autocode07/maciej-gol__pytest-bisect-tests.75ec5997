import os
import subprocess
import sys
from typing import Generator, List, Optional, Union, cast
from pluggy import Result

import pytest

from pytest_bisect_tests.bisect import NoResultFound, run_bisect
from pytest_bisect_tests.pytest_runner import run_pytest_with_test_names


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--bisect-tests-ids-from-fd", default=-1, type=int)
    parser.addoption("--bisect-tests-ids-to-fd", default=-1, type=int)
    parser.addoption("--bisect-first-failure", action="store_true")


@pytest.hookimpl(hookwrapper=True)
def pytest_collection_modifyitems(
    config: pytest.Config,
    items: List[pytest.Item],
) -> Generator[None, Result[List[None]], None]:
    result = yield

    read_fd = cast(int, config.getoption("--bisect-tests-ids-from-fd"))
    if read_fd >= 0:
        items_by_id = {item.nodeid: item for item in items}
        with os.fdopen(read_fd, mode="r") as f:
            tests = [l.strip() for l in f.readlines()]
            items[:] = [
                items_by_id[test_id] for test_id in tests if test_id in items_by_id
            ]

    write_fd = cast(int, config.getoption("--bisect-tests-ids-to-fd"))
    if write_fd >= 0:
        os.write(write_fd, "\n".join([item.nodeid for item in items]).encode())
        os.close(write_fd)


def pytest_cmdline_main(
    config: pytest.Config,
) -> Optional[Union[pytest.ExitCode, int]]:
    if config.option.bisect_first_failure:
        from _pytest.main import wrap_session

        def doit(config: pytest.Config, session: pytest.Session) -> Union[pytest.ExitCode, int]:
            """TODO: Implement this function"""
            # Perform test collection
            session.perform_collect()
    
            # Get all test node IDs
            test_ids = [item.nodeid for item in session.items]
    
            if not test_ids:
                return pytest.ExitCode.NO_TESTS_RAN
    
            # Create a test runner function that runs pytest with specific test names
            def test_runner(tests):
                return run_pytest_with_test_names(tests)
    
            try:
                # Run bisection to find the first failure
                result = run_bisect(test_ids, test_runner)
                print(f"First failing test: {result}")
                return pytest.ExitCode.OK
            except NoResultFound:
                print("No failing test found during bisection")
                return pytest.ExitCode.NO_TESTS_RAN

        return wrap_session(config, doit)

    return None
