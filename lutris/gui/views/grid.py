"""Grid view for the main window."""

# pylint: disable=no-member
from gi.repository import Gdk, GLib, Gtk, Pango

from lutris import settings
from lutris.gui.views import COL_ID, COL_INSTALLED, COL_MEDIA_PATHS, COL_NAME, COL_PLATFORM
from lutris.gui.views.base import GameView
from lutris.gui.widgets.cellrenderers import GridViewCellRendererImage
from lutris.util.log import logger


class PosterFlowBox(Gtk.FlowBox):
    """Keep the selection area full-width and align the tiles within it."""

    def __init__(self):
        super().__init__(column_spacing=6, row_spacing=6, valign=Gtk.Align.START)
        self.centered = False
        padding = Gtk.CssProvider()
        padding.load_from_data(b"flowbox { padding: 6px; }")
        self.get_style_context().add_provider(padding, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        self.set_activate_on_single_click(False)
        self.set_max_children_per_line(65535)

    def do_size_allocate(self, allocation):
        Gtk.FlowBox.do_size_allocate(self, allocation)

        # FlowBox stretches its columns to fill the allocation. Use the tile
        # width and spacing to place the children inside that same input window.
        children = self.get_children()
        if not children:
            return

        spacing = self.get_column_spacing()
        first_row_y = children[0].get_allocation().y
        columns = 0
        for child in children:
            if child.get_allocation().y != first_row_y:
                break
            columns += 1
        tile_width = max(child.get_preferred_width().minimum_width for child in children)
        grid_width = columns * (tile_width + spacing) - spacing
        rtl = self.get_direction() == Gtk.TextDirection.RTL
        first_tile = children[0].get_allocation()
        start = allocation.width - first_tile.x - first_tile.width if rtl else first_tile.x
        if self.centered:
            start = max(start, (allocation.width - grid_width) // 2)

        for index, child in enumerate(children):
            tile = child.get_allocation()
            tile.width = tile_width
            tile.x = start + index % columns * (tile_width + spacing)
            if rtl:
                tile.x = allocation.width - tile.x - tile.width
            child.size_allocate(tile)


class GameGridView(Gtk.Viewport, GameView):  # type:ignore[misc]
    __gsignals__ = GameView.__gsignals__

    min_width = 70

    def __init__(self, store, hide_text=False):
        Gtk.Viewport.__init__(self, shadow_type=Gtk.ShadowType.NONE)
        GameView.__init__(self)

        self.flow = PosterFlowBox()
        self.add(self.flow)
        self.flow.show()
        self._on_adjustment_changed()
        self.connect("notify::hadjustment", self._on_adjustment_changed)
        self.connect("notify::vadjustment", self._on_adjustment_changed)
        self.connect_after("size-allocate", self._scroll_to_selection)
        self.hide_text = hide_text
        self.image_renderer = GridViewCellRendererImage() if settings.SHOW_MEDIA else None
        self._show_badges = True
        self.model = None
        self._model_signals = []
        self._pending_scroll = None
        self._drag_start = None
        self._drag_position = None
        self._drag_selected = set()
        self._rubberband = None
        self._drag_scroll = 0

        self._drag = Gtk.GestureDrag.new(self)
        self._drag.set_button(Gdk.BUTTON_PRIMARY)
        self._drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        self._drag.connect("drag-begin", self._on_drag_begin)
        self._drag.connect("drag-update", self._on_drag_update)
        self._drag.connect("drag-end", self._on_drag_end)
        self._drag.connect("cancel", self._clear_rubberband)
        self.flow.connect_after("draw", self._draw_rubberband)

        self.set_game_store(store)
        self.connect_signals()
        self.flow.connect("child-activated", self.on_item_activated)
        self._selection_signal = self.flow.connect("selected-children-changed", self.on_selection_changed)

    def _on_adjustment_changed(self, *_args):
        horizontal = self.get_hadjustment()
        vertical = self.get_vadjustment()
        self.flow.set_hadjustment(horizontal)
        self.flow.set_vadjustment(vertical)
        self.flow.set_focus_hadjustment(horizontal)
        self.flow.set_focus_vadjustment(vertical)

    def set_centered(self, centered):
        if self.flow.centered != centered:
            self.flow.centered = centered
            self.flow.set_valign(Gtk.Align.CENTER if centered else Gtk.Align.START)
            self.flow.queue_resize()

    def set_game_store(self, game_store):
        super().set_game_store(game_store)
        self._clear_rubberband()
        self._pending_scroll = None
        if self.model is not None:
            for signal in self._model_signals:
                self.model.disconnect(signal)

        for child in self.flow.get_children():
            child.destroy()

        self.model = game_store.store
        width, height = game_store.service_media.size
        if self.image_renderer:
            self.image_renderer.set_expected_size(width, height)

        for row in self.model:
            self._insert_tile(self.model, row.path, row.iter)

        self._model_signals = [
            self.model.connect("row-inserted", self._insert_tile),
            self.model.connect("row-changed", self._update_tile),
            self.model.connect("row-deleted", self._remove_tile),
        ]

    def _insert_tile(self, model, path, iterator):
        tile = Gtk.FlowBoxChild()
        width, height = self.service_media.size
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=1)
        content.set_size_request(max(width, self.min_width), -1)
        tile.add(content)
        if self.image_renderer:
            image = Gtk.DrawingArea()
            image.set_size_request(width, height)
            image.connect("draw", self._draw_poster, tile)
            content.pack_start(image, False, False, 0)
        if not self.hide_text:
            title = Gtk.Label(
                wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR,
                justify=Gtk.Justification.CENTER, max_width_chars=1,
            )
            content.pack_start(title, False, False, 0)
            title.set_markup(model.get_value(iterator, COL_NAME) or "")

        self.flow.insert(tile, path.get_indices()[0])
        tile.show_all()

    def _update_tile(self, model, path, iterator):
        tile = self.flow.get_child_at_index(path.get_indices()[0])
        if not self.hide_text:
            tile.get_child().get_children()[-1].set_markup(model.get_value(iterator, COL_NAME) or "")
        tile.queue_draw()

    def _remove_tile(self, _model, path):
        tile = self.flow.get_child_at_index(path.get_indices()[0])
        self._drag_selected.discard(tile)
        tile.destroy()

    def _draw_poster(self, widget, cr, tile):
        row = self.model[tile.get_index()]
        renderer = self.image_renderer
        renderer.game_id = row[COL_ID]
        renderer.media_paths = row[COL_MEDIA_PATHS]
        renderer.platform = row[COL_PLATFORM]
        renderer.is_installed = row[COL_INSTALLED]
        area = Gdk.Rectangle()
        area.width = widget.get_allocated_width()
        area.height = widget.get_allocated_height()
        # Share cached artwork across tiles while drawing into each tile's area.
        renderer.render(cr, self.flow, area, area, Gtk.CellRendererState(0))

    def _on_drag_begin(self, gesture, x, y):
        point = self.translate_coordinates(self.flow, int(x), int(y))
        if point is None or self.flow.get_child_at_pos(*point) is not None:
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            return

        self._drag_start = point
        _, state = Gtk.get_current_event_state()
        modify = self.flow.get_modifier_mask(Gdk.ModifierIntent.MODIFY_SELECTION)
        if not state & modify:
            self.flow.unselect_all()
        self._drag_selected = set(self.flow.get_selected_children())
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)

    def _on_drag_update(self, gesture, offset_x, offset_y):
        if self._drag_start is None:
            return

        _, start_x, start_y = gesture.get_start_point()
        x, y = int(start_x + offset_x), int(start_y + offset_y)
        if self._rubberband is None and not self.drag_check_threshold(int(start_x), int(start_y), x, y):
            return
        self._drag_position = (x, y)
        self._update_rubberband()
        if not self._drag_scroll:
            self._drag_scroll = GLib.timeout_add(40, self._scroll_during_drag)

    def _update_rubberband(self):
        end = self.translate_coordinates(self.flow, *self._drag_position)
        if end is None:
            return

        left, right = sorted((self._drag_start[0], end[0]))
        top, bottom = sorted((self._drag_start[1], end[1]))
        rectangle = Gdk.Rectangle()
        rectangle.x, rectangle.y = left, top
        rectangle.width, rectangle.height = max(1, right - left), max(1, bottom - top)
        self._rubberband = rectangle
        self.flow.queue_draw()

    def _scroll_during_drag(self):
        _, y = self._drag_position
        height = self.get_allocated_height()
        overshoot = min(y, 0) + max(y - height, 0)
        if overshoot:
            adjustment = self.get_vadjustment()
            position = adjustment.get_value()
            adjustment.set_value(position + max(-40, min(40, overshoot)))
            if position != adjustment.get_value():
                self._update_rubberband()
        return GLib.SOURCE_CONTINUE

    def _on_drag_end(self, _gesture, _offset_x, _offset_y):
        if self._rubberband is not None:
            hits = {
                child
                for child in self.flow.get_children()
                if self._rubberband.intersect(child.get_allocation())[0]
            }
            selected = set(self.flow.get_selected_children())
            new_selection = hits ^ self._drag_selected
            with self.flow.handler_block(self._selection_signal):
                for child in new_selection - selected:
                    self.flow.select_child(child)
                for child in selected - new_selection:
                    self.flow.unselect_child(child)
            if selected != new_selection:
                self.on_selection_changed(self.flow)
        self._clear_rubberband()

    def _clear_rubberband(self, *_args):
        if self._drag_scroll:
            GLib.source_remove(self._drag_scroll)
            self._drag_scroll = 0
        if self._rubberband is not None:
            self.flow.queue_draw()
        self._drag_start = None
        self._drag_position = None
        self._drag_selected.clear()
        self._rubberband = None

    def _draw_rubberband(self, widget, cr):
        if self._rubberband is not None:
            rectangle = self._rubberband
            context = widget.get_style_context()
            context.save()
            context.add_class(Gtk.STYLE_CLASS_RUBBERBAND)
            Gtk.render_background(context, cr, rectangle.x, rectangle.y, rectangle.width, rectangle.height)
            Gtk.render_frame(context, cr, rectangle.x, rectangle.y, rectangle.width, rectangle.height)
            context.restore()

    def on_destroy(self, widget):
        self._clear_rubberband()
        for signal in self._model_signals:
            self.model.disconnect(signal)
        super().on_destroy(widget)

    @property
    def show_badges(self):
        return self._show_badges

    @show_badges.setter
    def show_badges(self, value):
        if self._show_badges != value:
            self._show_badges = value
            if self.image_renderer:
                self.image_renderer.show_badges = value
            self.queue_draw()

    def get_path_at(self, x, y):
        child = self.flow.get_child_at_pos(int(x), int(y))
        if child is not None:
            return Gtk.TreePath.new_from_indices([child.get_index()])
        return None

    def select_path(self, path):
        child = self.flow.get_child_at_index(path.get_indices()[0])
        if child is not None:
            self.flow.select_child(child)

    def set_cursor(self, path, _cell, _start_editing):
        child = self.flow.get_child_at_index(path.get_indices()[0])
        if child is not None:
            child.grab_focus()

    def do_grab_focus(self):
        target = self.flow.get_focus_child() or self.flow
        target.grab_focus()

    def set_selected(self, paths, scroll_into_view=False):
        self.flow.unselect_all()
        for index, path in enumerate(paths):
            self.select_path(path)
            if scroll_into_view and index == 0:
                self._pending_scroll = self.flow.get_child_at_index(path.get_indices()[0])
                self.queue_allocate()

    def _scroll_to_selection(self, _view, _allocation):
        child = self._pending_scroll
        self._pending_scroll = None
        if child is not None and child.get_parent() == self.flow:
            area = child.get_allocation()
            self.get_vadjustment().clamp_page(area.y, area.y + area.height)

    def get_selected(self):
        return [Gtk.TreePath.new_from_indices([child.get_index()]) for child in self.flow.get_selected_children()]

    def get_game_id_for_path(self, path):
        return self.model[path][COL_ID]

    def get_path_for_game_id(self, game_id):
        return self.game_store.get_path_by_id(game_id)

    def on_item_activated(self, _flow, _child):
        selected_id = self.get_selected_game_id()
        if selected_id:
            logger.debug("Item activated: %s", selected_id)
            self.emit("game-activated", selected_id)

    def on_selection_changed(self, _flow):
        self.emit("game-selected", self.get_selected())
