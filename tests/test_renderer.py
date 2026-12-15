from importlib.resources import files
from unittest.mock import patch, MagicMock

import pytest
from lxml import etree

from termcap.renderer import core, svg, theme
from termcap.parser.asciicast import AsciiCastV2Event, AsciiCastV2Header


@pytest.fixture
def builtin_template(monkeypatch):
    templates = files("termcap").joinpath("data/templates")
    monkeypatch.setattr(theme, "load_template", lambda name: templates.joinpath(f"{name}.svg").read_bytes())


@pytest.fixture
def mock_template():
    return b"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:termcap="https://github.com/rexwzh/termcap" viewBox="0 0 100 100">
    <defs>
        <termcap:template_settings>
            <termcap:screen_geometry columns="80" rows="24"/>
        </termcap:template_settings>
        <style id="generated-style"/>
    </defs>
    <svg id="screen"/>
</svg>
"""

def test_resize_template(mock_template):
    root = svg.resize_template(mock_template, 100, 30, 8, 17)
    assert root is not None
    
    settings = root.find(f'.//{{{svg.SVG_NS}}}defs/{{{svg.TERMCAP_NS}}}template_settings')
    geom = settings.find(f'{{{svg.TERMCAP_NS}}}screen_geometry')
    assert geom.attrib['columns'] == '100'
    assert geom.attrib['rows'] == '30'

def test_char_to_cell():
    mock_char = MagicMock()
    mock_char.data = 'a'
    mock_char.fg = 'red'
    mock_char.bg = 'default'
    mock_char.bold = True
    mock_char.italics = False
    mock_char.underscore = False
    mock_char.strikethrough = False
    mock_char.reverse = False
    
    cell = core._char_to_cell(mock_char)
    assert cell.text == 'a'
    assert cell.color == 'color9'
    assert cell.background_color == 'background'
    assert cell.bold is True

def test_group_by_time():
    records = [
        AsciiCastV2Event(0.1, 'o', 'a'),
        AsciiCastV2Event(0.2, 'o', 'b'),
        AsciiCastV2Event(2.0, 'o', 'c')
    ]
    
    # min_dur = 1ms, max_dur = 1000ms
    grouped = list(core._group_by_time(records, 1, 1000, 500))
    
    assert [(event.time, event.duration, event.event_data) for event in grouped] == [
        (0, 0.1, ''), (0.1, 0.1, 'a'), (0.2, 1, 'b'), (1.2, 0.5, 'c')
    ]


def test_exact_frame_intervals_and_zero_loop_delay():
    # 0.3 - 0.2 in floating point is slightly less than 100ms.
    events = [AsciiCastV2Event(t, 'o', 'x') for t in (0, 0.1, 0.2, 0.3)]
    _, frames = core.timed_frames(events, AsciiCastV2Header(2, 8, 2), 100, None, 0)
    assert [(frame.time, frame.duration) for frame in frames] == [
        (0, 100), (100, 100), (200, 100), (300, 100)
    ]


def test_zero_loop_delay_single_frame(tmp_path, builtin_template):
    output = tmp_path / 'instant.svg'
    core.render_animation([AsciiCastV2Event(0, 'o', 'done')], AsciiCastV2Header(2, 5, 1),
                          output, 'gjm8', min_frame_dur=0, loop_delay=0)
    document = etree.parse(str(output))
    assert 'done' in document.xpath('//*[local-name()="text"]/text()')
    assert '--animation-duration: 1ms' in document.find('.//{*}style[@id="generated-style"]').text


def test_long_animation_keeps_millisecond_keyframes(mock_template):
    root = svg.resize_template(mock_template, 80, 24, 8, 17)
    svg.embed_css(root, {0: 0, 1: -1}, 400000)
    assert '0.000250%{transform:translateY(-1px)}' in root.find('.//{*}style').text


@pytest.mark.parametrize('glyph', ['中', '❤️', '👩‍💻'])
def test_wide_glyph_wraps_before_right_edge(tmp_path, builtin_template, glyph):
    event = AsciiCastV2Event(0, 'o', f'\x1b[?25labc\x1b[41m{glyph}\x1b[0mX')
    core.render_still_frames([event], AsciiCastV2Header(2, 4, 2), tmp_path, 'gjm8')
    document = etree.parse(str(tmp_path / 'frame_00000.svg'))
    screen = document.find('.//{*}svg[@id="screen"]')
    assert screen.get('viewBox') == '0 0 32 34'
    assert [node.get('y') for node in screen.findall('.//{*}use')] == ['0', '17']
    assert [node.text for node in screen.findall('.//{*}text')] == ['abc', glyph + 'X']
    assert all(node.get('lengthAdjust') == 'spacingAndGlyphs' for node in screen.findall('.//{*}text'))
    rect = screen.find('.//{*}rect[@class="color1"]')
    assert (rect.get('x'), rect.get('y'), rect.get('width')) == ('0', '17', '16')


def test_wide_glyph_fits_exactly_and_zero_width_does_not_swallow_suffix():
    events = [AsciiCastV2Event(0, 'o', 'a\u200bb中X')]
    _, frames = core.timed_frames(events, AsciiCastV2Header(2, 4, 2), 17, None, 100)
    screen = next(frames).buffer
    assert [screen[0][i].text for i in range(4)] == ['a', 'b', '中', '']
    assert screen[1][0].text == 'X'


def test_bright_magenta_background():
    events = [AsciiCastV2Event(0, 'o', '\x1b[105mA\x1b[0m')]
    _, frames = core.timed_frames(events, AsciiCastV2Header(2, 4, 2), 17, None, 100)
    assert next(frames).buffer[0][0].background_color == 'color13'


@pytest.mark.parametrize(('data', 'columns', 'rows'), [
    ('abc', 4, 1),  # visible cursor
    ('abc\r\n', 3, 2),
    ('\x1b[?25l    ', 1, 1),  # entirely blank
    ('\x1b[?25lab中   ', 4, 1),
    ('\x1b[?25l\x1b[3;4H\x1b[41m  ', 5, 3),  # background only
    ('\x1b[?25l\x1b[4m  ', 2, 1),
    ('\x1b[?25labcdefg中', 7, 2),  # wide glyph wraps at the original 8-column edge
])
def test_trim_preserves_painted_cells(tmp_path, builtin_template, data, columns, rows):
    output = tmp_path / 'trim.svg'
    event = AsciiCastV2Event(0, 'o', data)
    core.render_animation([event], AsciiCastV2Header(2, 8, 6), output, 'gjm8', trim=True)
    screen = etree.parse(str(output)).find('.//{*}svg[@id="screen"]')
    assert screen.get('viewBox') == f'0 0 {columns * 8} {rows * 17}'


def test_trim_uses_all_frames_and_keeps_window_border(tmp_path, builtin_template):
    header = AsciiCastV2Header(2, 80, 24)
    events = [
        AsciiCastV2Event(0, 'o', '\x1b[?25l  ab中'),
        AsciiCastV2Event(1, 'o', '\x1b[2J\x1b[5;2Hx'),
        AsciiCastV2Event(2, 'o', '\x1b[2J\x1b[Hok'),
    ]
    output = tmp_path / 'window.svg'
    core.render_animation(iter(events), header, output, 'window_frame', trim=True)
    root = etree.parse(str(output)).getroot()
    screen = root.find('.//{*}svg[@id="screen"]')
    assert screen.get('viewBox') == '0 0 48 85'
    assert root.get('viewBox') == '0 0 95 166'
    assert (screen.get('x'), screen.get('y')) == ('23', '50')
    assert len(screen.find('.//{*}g[@id="screen_view"]')) == 3

    core.render_animation(iter(events), header, output, 'window_frame')
    screen = etree.parse(str(output)).find('.//{*}svg[@id="screen"]')
    assert screen.get('viewBox') == '0 0 640 408'

    core.render_animation([], header, output, 'window_frame', trim=True)
    root = etree.parse(str(output)).getroot()
    for button in root.findall('./{*}circle'):
        assert int(button.get('cx')) + int(button.get('r')) <= int(root.get('width'))


@patch('termcap.renderer.theme.load_template')
@patch('builtins.open', new_callable=MagicMock)
def test_render_animation(mock_open, mock_load, mock_template):
    mock_load.return_value = mock_template
    
    header = AsciiCastV2Header(2, 80, 24)
    records = [AsciiCastV2Event(0.1, 'o', 'hello')]
    
    core.render_animation(records, header, "out.svg", "gjm8")
    
    mock_load.assert_called_with("gjm8")
    mock_open.assert_called_with("out.svg", "wb")
    mock_open.return_value.__enter__.return_value.write.assert_called()

def test_make_tags():
    rect = svg.make_rect_tag(0, 5, 10, 8, 17, "#ffffff")
    assert rect.attrib['x'] == "0"
    assert rect.attrib['y'] == "10"
    assert rect.attrib['width'] == "40" # 5 * 8
    assert rect.attrib['fill'] == "#ffffff"
    
    text = svg.make_text_tag(0, {'bold': True, 'italics': False, 'underscore': False, 'strikethrough': False, 'color': 'red'}, "hello", 8)
    assert text.text == "hello"
    assert text.attrib['font-weight'] == "bold"
    assert text.attrib['class'] == "red"


def test_player_template_uses_current_timeline(tmp_path, builtin_template):
    output = tmp_path / 'player.svg'
    core.render_animation([AsciiCastV2Event(0, 'o', 'hello')], AsciiCastV2Header(2, 80, 12),
                          output, 'window_frame_js', loop_delay=1400)
    root = etree.parse(str(output))
    script = root.find('.//{*}script').text
    assert 'getAnimations()' in script
    assert '27349' not in output.read_text()
    assert '--animation-duration: 1400ms' in output.read_text()
