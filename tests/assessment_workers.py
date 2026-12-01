"""Non-evaluating process targets for hard-timeout and crash cleanup tests."""

import time


def slow_worker(*args):
    time.sleep(30)


def crashing_worker(pipe, *args):
    pipe.close()
