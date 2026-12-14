import pytest

import animations as an


class FakeCanvas:
    """Mimics the rgbmatrix canvas surface the animations use."""

    width, height = 64, 32

    def __init__(self):
        self.px = {}

    def SetPixel(self, x, y, r, g, b):  # noqa: N802 - rgbmatrix API name
        assert isinstance(x, int) and isinstance(y, int)
        assert 0 <= x < self.width and 0 <= y < self.height, (x, y)
        for v in (r, g, b):
            assert isinstance(v, int) and 0 <= v <= 255, (r, g, b)
        self.px[(x, y)] = (r, g, b)

    def Fill(self, r, g, b):  # noqa: N802
        for x in range(self.width):
            for y in range(self.height):
                self.SetPixel(x, y, r, g, b)

    def Clear(self):  # noqa: N802
        self.px = {}

    def lit(self):
        return [p for p, c in self.px.items() if any(c)]


TIMES = [0.0, 0.5, 3.3, 7.0, 9.9, 13.1, 16.5, 19.99]


@pytest.mark.parametrize("name,draw", an.ANIMATIONS, ids=[n for n, _ in an.ANIMATIONS])
@pytest.mark.parametrize("t", TIMES)
def test_every_animation_draws_in_bounds_with_valid_colors(name, draw, t):
    c = FakeCanvas()
    draw(c, t)
    assert c.lit(), f"{name} drew nothing at t={t}"


@pytest.mark.parametrize("name,draw", an.ANIMATIONS, ids=[n for n, _ in an.ANIMATIONS])
def test_animations_actually_move(name, draw):
    a, b = FakeCanvas(), FakeCanvas()
    draw(a, 4.0)
    draw(b, 4.5)
    assert a.px != b.px


@pytest.mark.parametrize("name,draw", an.ANIMATIONS, ids=[n for n, _ in an.ANIMATIONS])
def test_animations_are_deterministic(name, draw):
    a, b = FakeCanvas(), FakeCanvas()
    draw(a, 5.5)
    draw(b, 5.5)
    assert a.px == b.px


def train_pixels(t):
    c = FakeCanvas()
    an.draw_train(c, t)
    return {p for p, col in c.px.items() if col == an.TRAIN_BODY}


def test_train_enters_stops_in_view_and_leaves():
    assert not train_pixels(0.0)  # off screen left
    stopped = train_pixels(9.0)
    xs = [x for x, _ in stopped]
    assert min(xs) <= 6 and max(xs) >= 57  # all three cars spanning the panel
    assert train_pixels(9.0) == train_pixels(11.0)  # standing still at the platform
    assert not train_pixels(19.5)  # gone off the right


def test_train_doors_open_while_stopped():
    c = FakeCanvas()
    an.draw_train(c, 9.5)
    assert an.DOOR_OPEN in c.px.values()
    c = FakeCanvas()
    an.draw_train(c, 3.0)
    assert an.DOOR_OPEN not in c.px.values()
