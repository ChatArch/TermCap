from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image

from termcap.gif_converter import (
    _capture_svg_element,
    build_keyframe_sampling_plan,
    build_sampling_plan,
    ensure_viewport_fits,
    extract_keyframe_percentages,
    infer_svg_size,
    parse_animation_duration_ms,
    quantize_durations_ms,
)


class FakeDriver:
    def __init__(self, outer_width, outer_height, inner_width, inner_height):
        self.outer_width = outer_width
        self.outer_height = outer_height
        self.inner_width = inner_width
        self.inner_height = inner_height
        self.resize_calls = []

    def execute_script(self, script):
        return {
            "outerWidth": self.outer_width,
            "outerHeight": self.outer_height,
            "innerWidth": self.inner_width,
            "innerHeight": self.inner_height,
        }

    def set_window_size(self, width, height):
        width_delta = width - self.outer_width
        height_delta = height - self.outer_height
        self.outer_width = width
        self.outer_height = height
        self.inner_width += width_delta
        self.inner_height += height_delta
        self.resize_calls.append((width, height))


def test_parse_animation_duration_ms_accepts_integer_and_decimal_values():
    assert parse_animation_duration_ms(":root { --animation-duration: 2750ms; }") == 2750
    assert parse_animation_duration_ms("#screen_view { animation-duration: 12.5ms; }") == 12.5


def test_infer_svg_size_uses_viewbox_when_root_height_is_missing():
    content = '<svg xmlns="http://www.w3.org/2000/svg" width="640" viewBox="0 0 640 325"></svg>'
    assert infer_svg_size(content) == (640, 325)


def test_relative_dimensions_use_viewbox_and_absolute_axis():
    assert infer_svg_size('<svg width="100%" height="100%" viewBox="0 0 640 222"/>') == (640, 222)
    assert infer_svg_size('<svg width="320px" height="100%" viewBox="0 0 640 222"/>') == (320, 111)


def test_hidpi_capture_preserves_bottom_right_and_rejects_partial_frames():
    driver = Mock()
    screenshot = Image.new("RGB", (128, 64), "blue")
    screenshot.paste("red", (96, 32, 128, 64))
    buffer = BytesIO()
    screenshot.save(buffer, format="PNG")
    driver.find_element.return_value.screenshot_as_png = buffer.getvalue()
    frame = _capture_svg_element(driver, 64, 32).convert("RGB")
    assert frame.size == (64, 32)
    assert frame.getpixel((0, 0)) == (0, 0, 255)
    assert frame.getpixel((63, 31)) == (255, 0, 0)
    with pytest.raises(RuntimeError, match="aspect ratio"):
        _capture_svg_element(driver, 64, 64)


def test_extract_keyframe_percentages_handles_normal_css_spacing():
    content = """
    @keyframes roll {
      0% { transform: translateY(0px); }
      25.5%{transform:translateY(-100px)}
      100% { transform: translateY(-200px); }
    }
    """
    assert extract_keyframe_percentages(content) == [0.0, 25.5, 100.0]


def test_keyframe_sampling_plan_preserves_exact_timeline():
    sample_times, durations = build_keyframe_sampling_plan(
        duration_ms=2000,
        percentages=[0.0, 25.0, 100.0],
        speed=1.0,
    )
    assert sample_times == [250, 1250]
    assert durations == [500, 1500]
    assert sum(durations) == 2000


def test_short_last_interval_is_sampled_before_the_loop_restarts():
    times, durations = build_keyframe_sampling_plan(100, [0, 99.75, 100], 1)
    assert 99.75 < times[-1] < 100
    assert durations == [90, 10]


def test_centisecond_rounding_reserves_time_for_multiple_short_frames():
    assert quantize_durations_ms([20, 20, 1, 1]) == [10, 10, 10, 10]
    assert quantize_durations_ms([2, 2]) == [10, 10]


def test_uniform_sampling_plan_rejects_invalid_speed_and_fps():
    with pytest.raises(ValueError, match="speed"):
        build_sampling_plan(duration_ms=1000, fps=20, speed=0)
    with pytest.raises(ValueError, match="fps"):
        build_sampling_plan(duration_ms=1000, fps=0, speed=1)


def test_ensure_viewport_fits_grows_outer_window_to_target_size():
    driver = FakeDriver(
        outer_width=656,
        outer_height=506,
        inner_width=656,
        inner_height=367,
    )

    metrics = ensure_viewport_fits(driver, width=640, height=410)

    assert metrics["innerWidth"] >= 640
    assert metrics["innerHeight"] >= 410
    assert driver.resize_calls
