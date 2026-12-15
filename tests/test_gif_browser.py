import os
from xml.etree import ElementTree

import pytest
from PIL import Image, ImageChops

from termcap.gif_converter import convert_svg_to_gif
from termcap.parser.asciicast import AsciiCastV2Event, AsciiCastV2Header, read_records
from termcap.renderer import render_animation


pytestmark = pytest.mark.skipif(
    os.getenv("TERMCAP_BROWSER_TESTS") != "1",
    reason="set TERMCAP_BROWSER_TESTS=1 to run Chrome-backed acceptance tests",
)


def test_discrete_terminal_keyframes_are_captured_in_order(tmp_path):
    svg_path = tmp_path / "three-frames.svg"
    gif_path = tmp_path / "three-frames.gif"
    svg_path.write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" id="terminal"
     width="100" height="50" viewBox="0 0 100 50">
  <defs>
    <style><![CDATA[
      :root { --animation-duration: 300ms; }
      @keyframes roll {
        0% { transform: translateY(0px); }
        33.333% { transform: translateY(-50px); }
        66.667% { transform: translateY(-100px); }
        100% { transform: translateY(-100px); }
      }
      #screen_view {
        animation-duration: 300ms;
        animation-iteration-count: infinite;
        animation-name: roll;
        animation-timing-function: steps(1,end);
        animation-fill-mode: forwards;
      }
    ]]></style>
  </defs>
  <svg id="screen" width="100" height="50" viewBox="0 0 100 50"
       preserveAspectRatio="xMinYMin meet" overflow="hidden">
    <g id="screen_view">
      <rect x="0" y="0" width="100" height="50" fill="#ff0000"/>
      <rect x="0" y="50" width="100" height="50" fill="#00ff00"/>
      <rect x="0" y="100" width="100" height="50" fill="#0000ff"/>
    </g>
  </svg>
</svg>
""",
        encoding="utf-8",
    )

    convert_svg_to_gif(svg_path, gif_path, fps=20)

    image = Image.open(gif_path)
    colors = []
    for index in range(image.n_frames):
        image.seek(index)
        colors.append(image.convert("RGB").getpixel((50, 25)))

    assert colors == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    assert image.size == (100, 50)


def test_responsive_svg_keeps_edges_and_short_final_frame(tmp_path):
    svg_path = tmp_path / "responsive.svg"
    gif_path = tmp_path / "responsive.gif"
    svg_path.write_text(
        """<svg xmlns="http://www.w3.org/2000/svg" id="terminal"
          width="100%" height="100%" viewBox="0 0 640 222">
          <style>
            @keyframes roll {
              0% { transform: translateY(0px); }
              99.75% { transform: translateY(-222px); }
              100% { transform: translateY(-222px); }
            }
            #screen_view {
              animation-name: roll;
              animation-duration: 100ms;
              animation-iteration-count: infinite;
              animation-timing-function: steps(1,end);
            }
          </style>
          <g id="screen_view">
            <rect width="640" height="444" fill="blue"/>
            <rect x="620" y="202" width="20" height="20" fill="red"/>
            <rect x="620" y="424" width="20" height="20" fill="lime"/>
          </g>
        </svg>""",
        encoding="utf-8",
    )

    assert convert_svg_to_gif(svg_path, gif_path) == (2, 100)
    with Image.open(gif_path) as image:
        assert image.size == (640, 222)
        assert image.n_frames == 2
        for index, (marker, delay) in enumerate([((255, 0, 0), 90), ((0, 255, 0), 10)]):
            image.seek(index)
            assert image.info["duration"] == delay
            frame = image.convert("RGB")
            assert frame.getpixel((0, 0)) == (0, 0, 255)
            assert frame.getpixel((639, 221)) == marker


def test_window_frame_keeps_last_line_beyond_default_viewport(tmp_path):
    cast = tmp_path / "tall.cast"
    svg = tmp_path / "tall.svg"
    gif = tmp_path / "tall.gif"
    # Repeat the same eight glyphs at the top and bottom right. The top line
    # is a font-independent reference for detecting even partial clipping.
    records = [AsciiCastV2Header(2, 96, 64)]
    for time, label in [(0, "STARTING"), (0.5, "FINISHED")]:
        output = f"\x1b[?25l\x1b[1;89H{label}\x1b[64;89H{label}"
        records.append(AsciiCastV2Event(time, "o", output))
    cast.write_text("".join(item.to_json_line() + "\n" for item in records), encoding="utf-8")
    events = read_records(str(cast))
    header = next(events)
    render_animation(events, header, str(svg), "window_frame")

    root = ElementTree.parse(svg).getroot()
    screen = root.find(".//{*}svg[@id='screen']")
    width, height = map(int, root.attrib["viewBox"].split()[2:])
    x, y, w, h = (int(screen.attrib[key]) for key in ("x", "y", "width", "height"))
    assert (width, height) == (815, 1169)
    assert (x, y, w, h) == (23, 50, 768, 1088)

    convert_svg_to_gif(svg, gif)
    with Image.open(gif) as image:
        assert image.size == (width, height)
        assert image.n_frames == 2
        labels = []
        for index in range(image.n_frames):
            image.seek(index)
            frame = image.convert("RGBA")
            red, green, _, _ = frame.getpixel((24, 23))
            assert red > green + 120  # red title-bar button
            assert frame.crop((x, y, x + w, y + h)).getchannel("A").getextrema() == (255, 255)
            border = frame.crop((8, y + h, width - 8, height - 1))
            assert border.getchannel("A").getextrema() == (255, 255)
            assert border.convert("L").getextrema()[1] < 60
            ink = frame.convert("L").point(lambda value: 255 if value > 128 else 0)
            top = ink.crop((x + w - 64, y, x + w, y + 17))
            bottom = ink.crop((x + w - 64, y + h - 17, x + w, y + h))
            assert top.histogram()[255] > 50
            assert ImageChops.difference(top, bottom).histogram()[255] < 12
            labels.append(bottom.tobytes())
        assert labels[0] != labels[1]


def test_viewport_relative_footer_is_aligned_with_svg_bottom(tmp_path):
    svg = tmp_path / "responsive.svg"
    gif = tmp_path / "responsive.gif"
    svg.write_text("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 340" width="420">
      <style>#footer { transform: translateY(calc(100vh - 10px)); }</style>
      <rect width="100%" height="100%" fill="#20222b"/>
      <rect id="footer" width="100%" height="10" fill="#83efd8"/>
    </svg>""", encoding="utf-8")
    convert_svg_to_gif(svg, gif, fps=1)
    with Image.open(gif) as image:
        assert image.size == (420, 340)
        rgb = image.convert("RGB")
        assert rgb.getpixel((419, 329)) == (32, 34, 43)
        assert rgb.getpixel((419, 330)) == rgb.getpixel((0, 339)) == (131, 239, 216)
