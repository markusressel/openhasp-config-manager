import pytest

from tests import TestBase
from tests.gui.helpers import wait_until


@pytest.mark.usefixtures("qapp")
class TestLatestValueThrottle(TestBase):
    """
    The tests wait for the interval to pass by the throttle's timer, not for a fixed time: the garbage collection of the
    tests (`MainThreadGarbageCollector`, in the main thread) can take half a second once the heap is large, and a fixed
    wait that it lands in ends before the timer had its turn.
    """

    def _throttle(self, sent):
        from openhasp_config_manager.gui.qtcore.throttle import LatestValueThrottle

        return LatestValueThrottle(sent.append, interval_ms=20)

    def _wait(self, ms: int):
        from PyQt6.QtTest import QTest

        QTest.qWait(ms)

    @staticmethod
    def _wait_idle(throttle):
        """Until the interval passed and nothing is pending."""
        wait_until(lambda: not throttle._timer.isActive())

    def test_first_value_is_sent_right_away(self):
        # GIVEN
        sent = []
        throttle = self._throttle(sent)

        # WHEN
        throttle.push(1)

        # THEN
        assert sent == [1]

    def test_values_in_between_are_dropped_and_the_last_is_sent(self):
        # GIVEN
        sent = []
        throttle = self._throttle(sent)

        # WHEN
        for value in range(1, 6):
            throttle.push(value)
        self._wait_idle(throttle)

        # THEN
        assert sent == [1, 5]

    def test_nothing_more_is_sent_without_new_values(self):
        # GIVEN
        sent = []
        throttle = self._throttle(sent)
        throttle.push(1)

        # WHEN
        self._wait_idle(throttle)
        self._wait(50)
        throttle.push(2)

        # THEN
        assert sent == [1, 2]

    def test_cancel_drops_the_pending_value(self):
        # GIVEN
        sent = []
        throttle = self._throttle(sent)
        throttle.push(1)
        throttle.push(2)

        # WHEN
        throttle.cancel()
        self._wait(100)

        # THEN
        assert sent == [1]
