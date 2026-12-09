import unittest
from datetime import datetime
from unittest.mock import Mock, patch

from ui.app import ShutdownSchedulerApp


class TimePreviewTests(unittest.TestCase):

    def setUp(self):
        self.app = ShutdownSchedulerApp.__new__(ShutdownSchedulerApp)
        self.app._time_input_mode = "duration"
        self.app.duration_hours = Mock()
        self.app.duration_hours.get.return_value = "01"
        self.app.duration_minutes = Mock()
        self.app.duration_minutes.get.return_value = "00"
        self.app.duration_seconds = Mock()
        self.app.duration_seconds.get.return_value = "00"
        self.app._set_exact_fields = Mock()
        self.app._set_duration_fields = Mock()
        self.app.current_time_var = Mock()

    @patch("ui.app.time.time", return_value=1000.25)
    def test_duration_preview_advances_target_from_current_time(self, _):
        self.app._update_time_preview()

        self.app._set_exact_fields.assert_called_once_with(
            datetime.fromtimestamp(4601)
        )

    def test_zero_duration_preview_tracks_current_clock(self):
        self.app.duration_hours.get.return_value = "00"
        self.app.duration_minutes.get.return_value = "00"
        self.app.duration_seconds.get.return_value = "00"

        with patch(
            "ui.app.time.time",
            side_effect=[1000.75, 1001.25]
        ):
            self.app._update_time_preview()
            self.app._update_time_preview()

        self.assertEqual(
            [call.args[0] for call in self.app._set_exact_fields.call_args_list],
            [
                datetime.fromtimestamp(1000),
                datetime.fromtimestamp(1001)
            ]
        )

    def test_exact_target_remaining_time_ticks_before_scheduling(self):
        self.app._time_input_mode = "exact"
        target = datetime(2030, 1, 1)
        target_timestamp = target.timestamp()
        self.app._read_exact_datetime = Mock(return_value=target)

        with patch(
            "ui.app.time.time",
            side_effect=[
                target_timestamp - 59.9,
                target_timestamp - 58.9
            ]
        ):
            self.app._update_time_preview()
            self.app._update_time_preview()

        self.assertEqual(
            [
                call.args[0]
                for call in self.app._set_duration_fields.call_args_list
            ],
            [60, 59]
        )
        self.app._set_exact_fields.assert_not_called()

    @patch("ui.app.time.time", side_effect=[1000.25, 1000.25])
    def test_schedule_timestamp_uses_current_duration(self, _):
        self.app._time_input_mode = "duration"

        target = self.app._get_target_timestamp()

        self.assertEqual(target, 4601)
        self.app._set_exact_fields.assert_called_once_with(
            datetime.fromtimestamp(4601)
        )

    def test_zero_duration_remains_invalid_for_scheduling(self):
        self.app.duration_hours.get.return_value = "00"
        self.app.duration_minutes.get.return_value = "00"
        self.app.duration_seconds.get.return_value = "00"

        with self.assertRaisesRegex(ValueError, "greater than zero"):
            self.app._get_target_timestamp()

    @patch("ui.app.time.time", return_value=1000.25)
    def test_duration_status_uses_currently_edited_fields(self, _):
        self.app._locked = False
        self.app._is_syncing = False
        self.app.status_var = Mock()
        self.app.duration_hours.get.return_value = "01"
        self.app.duration_minutes.get.return_value = "30"
        self.app.duration_seconds.get.return_value = "00"

        self.app._duration_changed()

        self.app.status_var.set.assert_called_once_with(
            "Target set for 1 hour and 30 minutes from now."
        )

    def test_idle_countdown_repeats_time_preview(self):
        self.app._active_schedule = None
        self.app._locked = False
        self.app.root = Mock()
        self.app._update_time_preview = Mock()

        self.app._update_countdown()

        self.app._update_time_preview.assert_called_once_with()
        self.app.current_time_var.set.assert_called_once()
        self.assertTrue(
            self.app.current_time_var.set.call_args.args[0].startswith(
                "Current time: "
            )
        )
        self.app.root.after.assert_called_once()
        self.assertEqual(self.app.root.after.call_args.args[0], 1000)
        callback = self.app.root.after.call_args.args[1]
        self.assertIs(callback.__self__, self.app)
        self.assertIs(callback.__func__, ShutdownSchedulerApp._update_countdown)

    @patch("ui.app.time.time", return_value=1940)
    def test_scheduled_countdown_ticks_after_schedule(self, _):
        self.app._active_schedule = Mock(target_timestamp=2000)
        self.app.scheduler = Mock()
        self.app.root = Mock()

        self.app._update_countdown()

        self.app._set_duration_fields.assert_called_once_with(60)
        self.app.root.after.assert_called_once()


if __name__ == "__main__":
    unittest.main()
