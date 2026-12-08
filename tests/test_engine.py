
# tests/test_engine.py

import unittest
from unittest.mock import patch

from engine import ShutdownEngine, EngineError
from models import Action


class EngineTests(unittest.TestCase):

    def setUp(self):
        self.commands = []

        self.now = 1_700_000_000.0

        def mock_runner(command):
            self.commands.append(tuple(command))

        self.engine = ShutdownEngine(
            command_runner=mock_runner
        )

    @patch("engine.time.time")
    def test_schedule_shutdown(self, mock_time):

        mock_time.return_value = self.now

        result = self.engine.schedule(
            self.now + 300,
            Action.SHUTDOWN
        )

        expected = (
            "shutdown.exe",
            "/s",
            "/t",
            "300"
        )

        self.assertEqual(result.command, expected)
        self.assertEqual(self.commands, [expected])
        self.assertEqual(result.action, Action.SHUTDOWN)
        self.assertEqual(result.timeout_seconds, 300)

    @patch("engine.time.time")
    def test_schedule_restart(self, mock_time):

        mock_time.return_value = self.now

        result = self.engine.schedule(
            self.now + 600,
            Action.RESTART
        )

        expected = (
            "shutdown.exe",
            "/r",
            "/t",
            "600"
        )

        self.assertEqual(result.command, expected)
        self.assertEqual(result.action, Action.RESTART)

    @patch("engine.time.time")
    def test_fractional_seconds_are_rounded_up(self, mock_time):

        mock_time.return_value = self.now

        result = self.engine.schedule(
            self.now + 300.1,
            Action.SHUTDOWN
        )

        self.assertEqual(result.timeout_seconds, 301)

    @patch("engine.time.time")
    def test_reject_past_timestamp(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                self.now - 10,
                Action.SHUTDOWN
            )

        self.assertEqual(self.commands, [])

    @patch("engine.time.time")
    def test_reject_current_timestamp(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                self.now,
                Action.SHUTDOWN
            )

    @patch("engine.time.time")
    def test_reject_invalid_action(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                self.now + 300,
                "hibernate"
            )

        self.assertEqual(self.commands, [])

    @patch("engine.time.time")
    def test_reject_infinite_timestamp(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                float("inf"),
                Action.SHUTDOWN
            )

    @patch("engine.time.time")
    def test_reject_nan_timestamp(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                float("nan"),
                Action.SHUTDOWN
            )

    @patch("engine.time.time")
    def test_reject_timeout_above_windows_limit(self, mock_time):

        mock_time.return_value = self.now

        with self.assertRaises(ValueError):
            self.engine.schedule(
                self.now + 315_360_001,
                Action.SHUTDOWN
            )

        self.assertEqual(self.commands, [])

    def test_abort(self):

        self.engine.abort()

        self.assertEqual(
            self.commands,
            [("shutdown.exe", "/a")]
        )

    def test_runner_error_propagates(self):

        def failing_runner(command):
            raise EngineError("Simulated Windows error")

        engine = ShutdownEngine(
            command_runner=failing_runner
        )

        with self.assertRaisesRegex(
            EngineError,
            "Simulated Windows error"
        ):
            with patch("engine.time.time", return_value=self.now):
                engine.schedule(
                    self.now + 300,
                    Action.SHUTDOWN
                )


if __name__ == "__main__":
    unittest.main()
