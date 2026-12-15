import base64
from io import BytesIO
from unittest.mock import Mock

import pytest
from PIL import Image

from termcap.gif_converter import (
    _capture_svg_frame,
    _open_svg,
    _write_gif,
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


def _driver_with_png(image):
    driver = Mock()
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    driver.execute_cdp_cmd.return_value = {"data": base64.b64encode(buffer.getvalue()).decode()}
    driver.get_screenshot_as_png.return_value = buffer.getvalue()
    return driver


def test_capture_rejects_partial_images_even_when_padded_to_full_size():
    partial = Image.new("RGBA", (128, 32), "white")
    with pytest.raises(RuntimeError, match="captured 128x32"):
        _capture_svg_frame(_driver_with_png(partial), 128, 64)

    padded = Image.new("RGBA", (128, 64), (255, 255, 255, 0))
    padded.paste(partial)
    with pytest.raises(RuntimeError, match="unexpected transparency"):
        _capture_svg_frame(_driver_with_png(padded), 128, 64, [0, 0, 128, 64])
    frame = _capture_svg_frame(_driver_with_png(padded), 128, 64, [0, 0, 128, 32])
    assert frame.convert("RGBA").getpixel((1, 1)) == (255, 255, 255, 255)
    assert frame.convert("RGBA").getpixel((1, 63))[3] == 0


@pytest.mark.parametrize("field,value", [
    ("viewport", [640, 360]), ("root", [0, 6, 640, 320]), ("scale", 2),
])
def test_mismatched_viewport_origin_or_density_fails_before_capture(field, value):
    driver = Mock()
    layout = {"viewport": [640, 320], "root": [0, 0, 640, 320], "scale": 1, "opaque": None}
    layout[field] = value
    driver.execute_async_script.return_value = layout
    with pytest.raises(RuntimeError, match="SVG layout mismatch"):
        _open_svg(driver, "scene.svg", 640, 320)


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

def test_low_colour_frames_can_gain_and_lose_transparent_corners(tmp_path):
    frames = []
    for corner in ("white", "transparent", "white"):
        image = Image.new("RGBA", (48, 32), "navy")
        image.paste((0, 0, 0, 0) if corner == "transparent" else "white", (0, 0, 4, 4))
        frames.append(_capture_svg_frame(_driver_with_png(image), 48, 32))
    path = tmp_path / "transparency.gif"
    _write_gif(frames, path, [100, 100, 100], 0)
    with Image.open(path) as result:
        assert result.n_frames == 3
        for index, alpha in enumerate((255, 0, 255)):
            result.seek(index)
            rgba = result.convert("RGBA")
            assert rgba.getpixel((0, 0))[3] == alpha
            assert rgba.getpixel((47, 31)) == (0, 0, 128, 255)

@pytest.mark.parametrize("padding", ["white", (255, 255, 255, 0)])
def test_recover_missing_lower_half_from_frozen_viewport(padding):
    intact = Image.new("RGBA", (160, 100), "#20222b")
    intact.paste("yellow", (110, 91, 160, 100))
    padded = intact.copy()
    padded.paste(padding, (0, 50, 160, 100))
    driver = _driver_with_png(padded)
    driver.get_screenshot_as_png.return_value = _driver_with_png(intact).get_screenshot_as_png.return_value
    result = _capture_svg_frame(driver, 160, 100, [0, 0, 160, 100])
    assert result.convert("RGBA").tobytes() == intact.tobytes()
    driver.get_screenshot_as_png.assert_called_once()


def test_changing_palette_keeps_black_terminal_background_opaque(tmp_path):
    frames = []
    for color in ("red", "yellow", "green"):
        image = Image.new("RGBA", (48, 32), "black")
        image.paste((0, 0, 0, 0), (0, 0, 2, 2))
        image.paste(color, (20, 10, 25, 12))
        frames.append(_capture_svg_frame(_driver_with_png(image), 48, 32))
    path = tmp_path / "black.gif"
    _write_gif(frames, path, [100] * len(frames), 0)
    with Image.open(path) as result:
        assert result.n_frames == 3
        for index in range(result.n_frames):
            result.seek(index)
            rgba = result.convert("RGBA")
            assert rgba.getpixel((0, 0))[3] == 0
            assert rgba.getpixel((47, 31)) == (0, 0, 0, 255)
            assert rgba.getpixel((20, 10)) == frames[index].convert("RGBA").getpixel((20, 10))
