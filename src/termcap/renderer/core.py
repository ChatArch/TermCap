"""Core rendering logic"""
import copy
import os
from typing import Iterator
from collections import defaultdict, namedtuple

import pyte
from lxml import etree
from wcwidth import iter_graphemes, wcswidth

from termcap.parser.asciicast import AsciiCastV2Event, AsciiCastV2Header
from termcap.renderer import svg, theme

# Default size for a character cell rendered as SVG.
CELL_WIDTH = 8
CELL_HEIGHT = 17
FRAME_CELL_SPACING = 1
_COLORS = ["black", "red", "green", "brown", "blue", "magenta", "cyan", "white"]
_BRIGHT_COLORS = [f"bright{color}" for color in _COLORS]
NAMED_COLORS = _COLORS + _BRIGHT_COLORS
pyte.graphics.FG_BG_256 = NAMED_COLORS + pyte.graphics.FG_BG_256[16:]

TimedFrame = namedtuple('TimedFrame', ['time', 'duration', 'buffer'])


class _TerminalScreen(pyte.Screen):
    """Keep wide characters and multi-codepoint glyphs in their terminal cells."""

    def draw(self, data: str) -> None:
        if data.isascii() and data.isprintable():
            super().draw(data)
            return

        # pyte can stop processing a whole string at a variation selector.
        # Keep each cluster together and let pyte handle ANSI state and scrolling.
        for glyph in iter_graphemes(data):
            width = wcswidth(glyph)
            if (width == 2 and self.columns >= 2 and self.cursor.x == self.columns - 1
                    and pyte.modes.DECAWM in self.mode):
                self.carriage_return()
                self.linefeed()
            if len(glyph) == 1 or width not in (1, 2):
                super().draw(glyph)
                continue
            # Reserve the right number of cells, including pyte's wide-cell stub.
            column = self.cursor.x
            super().draw("\u3000" if width == 2 else " ")
            line = self.buffer[self.cursor.y]
            if column == self.columns:  # pyte resolved a pending wrap.
                column = max(0, self.cursor.x - width)
            line[column] = line[column]._replace(data=glyph)


def _visible_width(line_data):
    """Include both cells of a wide glyph and spaces painted by styles or the cursor."""
    last = max(
        (column for column, cell in line_data.items()
         if cell.text.strip() or cell.background_color != 'background'
         or cell.underscore or cell.strikethrough),
        default=-1,
    )
    return 0 if last < 0 else last + max(1, wcswidth(line_data[last].text))


def render_animation(
    records: Iterator[AsciiCastV2Event],
    header: AsciiCastV2Header,
    output_path: str,
    template_name: str,
    min_frame_dur: int = 1,
    max_frame_dur: int = None,
    loop_delay: int = 1000,
    trim: bool = False,
):
    """Render to SVG, optionally trimming unused right and bottom margins across all frames."""
    
    # Load template
    template_content = theme.load_template(template_name)
    if not template_content:
        raise ValueError(f"Template '{template_name}' not found")
        
    # Generate frames
    geometry, frames_generator = timed_frames(
        records, header, min_frame_dur, max_frame_dur, loop_delay
    )
    
    # Keep the PTY dimensions for wrapping, scrolling and frame offsets. Only
    # the final SVG viewport is reduced, so it stays fixed throughout playback.
    columns, rows = geometry
    view_columns, view_rows = (1, 1) if trim else geometry
    rows_per_frame = rows + FRAME_CELL_SPACING
    frame_height = (rows_per_frame + rows_per_frame % 2) * CELL_HEIGHT
    screen_view = etree.Element('g', attrib={'id': 'screen_view'})
    definitions = {}
    timings = {}
    animation_duration = 0
    
    for frame_count, frame in enumerate(frames_generator):
        offset = frame_count * frame_height
        frame_group = etree.Element('g')

        for row_number, line_data in frame.buffer.items():
            if not line_data:
                continue
            if trim:
                width = _visible_width(line_data)
                if not width:
                    continue
                view_columns = max(view_columns, min(width, columns))
                view_rows = max(view_rows, row_number + 1)
            tags, new_defs = svg.render_line(
                offset, row_number, line_data, CELL_WIDTH, CELL_HEIGHT, definitions
            )
            frame_group.extend(tags)
            definitions.update(new_defs)
        
        screen_view.append(frame_group)
        
        animation_duration = frame.time + frame.duration
        timings[frame.time] = -offset
        
    if trim and template_name in {"window_frame", "window_frame_js", "window_frame_powershell"}:
        # The title bar's rightmost button ends at x=71, including 47px of frame.
        view_columns = max(view_columns, min(3, columns))
    root = svg.resize_template(template_content, view_columns, view_rows, CELL_WIDTH, CELL_HEIGHT)
    screen_tag = root.find(f'.//{{{svg.SVG_NS}}}svg[@id="screen"]')
    for child in screen_tag.getchildren():
        screen_tag.remove(child)
    etree.SubElement(screen_tag, 'rect', {
        'class': 'background',
        'height': '100%',
        'width': '100%',
        'x': '0',
        'y': '0'
    })

    # Add definitions
    defs_tag = etree.SubElement(screen_tag, 'defs')
    for definition in definitions.values():
        defs_tag.append(definition)
        
    screen_tag.append(screen_view)
    
    # Add CSS animation
    svg.embed_css(root, timings, animation_duration)
    
    # Write output
    with open(output_path, 'wb') as f:
        f.write(etree.tostring(root))

def render_still_frames(
    records: Iterator[AsciiCastV2Event],
    header: AsciiCastV2Header,
    output_dir: str,
    template_name: str,
    min_frame_dur: int = 1,
    max_frame_dur: int = None,
    loop_delay: int = 1000
):
    """Render asciicast records to still SVG frames"""
    template_content = theme.load_template(template_name)
    if not template_content:
        raise ValueError(f"Template '{template_name}' not found")
        
    geometry, frames_generator = timed_frames(
        records, header, min_frame_dur, max_frame_dur, loop_delay
    )
    columns, rows = geometry
    root = svg.resize_template(template_content, columns, rows, CELL_WIDTH, CELL_HEIGHT)
    
    os.makedirs(output_dir, exist_ok=True)
    
    for i, frame in enumerate(frames_generator):
        frame_root = copy.deepcopy(root)
        screen_tag = frame_root.find(f'.//{{{svg.SVG_NS}}}svg[@id="screen"]')
        for child in screen_tag.getchildren():
            screen_tag.remove(child)
            
        bg_rect = etree.Element('rect', {
            'class': 'background',
            'height': '100%',
            'width': '100%',
            'x': '0',
            'y': '0'
        })
        screen_tag.append(bg_rect)
        
        definitions = {}
        frame_group = etree.Element('g')
        
        for row_number, line_data in frame.buffer.items():
            if line_data:
                tags, new_defs = svg.render_line(
                    0, row_number, line_data, CELL_WIDTH, CELL_HEIGHT, definitions
                )
                for tag in tags:
                    frame_group.append(tag)
                definitions.update(new_defs)
                
        defs_tag = etree.SubElement(screen_tag, 'defs')
        for definition in definitions.values():
            defs_tag.append(definition)
            
        screen_tag.append(frame_group)
        svg.embed_css(frame_root, None, None)
        
        with open(os.path.join(output_dir, f'frame_{i:05d}.svg'), 'wb') as f:
            f.write(etree.tostring(frame_root))

def timed_frames(records, header, min_frame_dur, max_frame_dur, last_frame_dur):
    """Generate TimedFrame objects from records"""
    
    if not max_frame_dur and header.idle_time_limit:
        max_frame_dur = int(header.idle_time_limit * 1000)
        
    def generator():
        screen = _TerminalScreen(header.width, header.height)
        stream = pyte.Stream(screen)
        
        # Group records by time
        grouped_records = _group_by_time(records, min_frame_dur, max_frame_dur, last_frame_dur)
        
        for record in grouped_records:
            stream.feed(record.event_data)
            yield TimedFrame(
                round(1000 * record.time),
                round(1000 * record.duration),
                _screen_buffer(screen)
            )
            
    return (header.width, header.height), generator()


def _group_by_time(records, min_rec_duration, max_rec_duration, last_rec_duration):
    """Group events on the same millisecond timeline used by SVG keyframes."""
    if any(value is not None and value < 0
           for value in (min_rec_duration, max_rec_duration, last_rec_duration)):
        raise ValueError("Frame durations and loop delay must be non-negative")
    current_string = ''
    current_time = 0
    source_time = 0
    min_interval = max(1, min_rec_duration)

    for event in records:
        if event.event_type != 'o':
            continue

        event_time = round(event.time * 1000)
        interval = event_time - source_time
        if interval >= min_interval:
            source_time = event_time
            if max_rec_duration:
                interval = min(interval, max_rec_duration)

            yield AsciiCastV2Event(
                time=current_time / 1000,
                event_type='o',
                event_data=current_string,
                duration=interval / 1000
            )

            current_string = ''
            current_time += interval

        current_string += event.event_data

    # A keyframe at exactly 100% never appears in a looping SVG or GIF.
    yield AsciiCastV2Event(
        time=current_time / 1000,
        event_type='o',
        event_data=current_string,
        duration=(last_rec_duration or min_interval) / 1000
    )


def _screen_buffer(screen):
    buffer = defaultdict(dict)
    for row in range(screen.lines):
        buffer[row] = {
            column: _char_to_cell(screen.buffer[row][column])
            for column in screen.buffer[row]
        }
    
    # Cursor
    if not screen.cursor.hidden:
        row, column = screen.cursor.y, screen.cursor.x
        if 0 <= row < screen.lines and 0 <= column < screen.columns:
            try:
                data = screen.buffer[row][column].data
            except KeyError:
                data = ' '
            
            cursor_char = pyte.screens.Char(
                data=data,
                fg=screen.cursor.attrs.fg,
                bg=screen.cursor.attrs.bg,
                reverse=True
            )
            buffer[row][column] = _char_to_cell(cursor_char)
            
    return buffer

def _char_to_cell(char):
    if char.fg == "default":
        text_color = "foreground"
    else:
        if char.bold and not str(char.fg).startswith("bright"):
            named_color = f"bright{char.fg}"
        else:
            named_color = char.fg

        if named_color in NAMED_COLORS:
            text_color = f"color{NAMED_COLORS.index(named_color)}"
        elif len(str(char.fg)) == 6:
            int(str(char.fg), 16)
            text_color = f"#{char.fg}"
        else:
            raise ValueError(f"Invalid foreground color: {char.fg}")

    if char.bg == "default":
        background_color = "background"
    elif char.bg == "bfightmagenta":  # pyte 0.8.2's spelling for SGR 105.
        background_color = "color13"
    elif char.bg in NAMED_COLORS:
        background_color = f"color{NAMED_COLORS.index(char.bg)}"
    elif len(str(char.bg)) == 6:
        int(str(char.bg), 16)
        background_color = f"#{char.bg}"
    else:
        raise ValueError(f"Invalid background color: {char.bg}")

    if char.reverse:
        text_color, background_color = background_color, text_color

    return svg.CharacterCell(
        text=char.data,
        color=text_color,
        background_color=background_color,
        bold=char.bold,
        italics=char.italics,
        underscore=char.underscore,
        strikethrough=char.strikethrough
    )
