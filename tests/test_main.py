import unittest
from unittest.mock import Mock

from main import center_window


class MainTests(unittest.TestCase):

    def test_center_window_offsets_upward_from_screen_center(self):
        root = Mock()
        root.winfo_width.return_value = 570
        root.winfo_height.return_value = 610
        root.winfo_screenwidth.return_value = 1920
        root.winfo_screenheight.return_value = 1080

        center_window(root)

        root.update_idletasks.assert_called_once_with()
        root.geometry.assert_called_once_with("570x610+675+211")

    def test_center_window_keeps_position_on_screen(self):
        root = Mock()
        root.winfo_width.return_value = 1200
        root.winfo_height.return_value = 800
        root.winfo_screenwidth.return_value = 1000
        root.winfo_screenheight.return_value = 600

        center_window(root)

        root.geometry.assert_called_once_with("1200x800+0+0")


if __name__ == "__main__":
    unittest.main()
