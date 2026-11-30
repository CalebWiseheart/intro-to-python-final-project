import pygame as pg
from models import City, Wilderness, Field

TILE_SIDE_LEN = 50


# Represents the game window through a surface containing the visible portion, a rectangle, a rendering offset, and a
# background; with methods for rendering the background from the world, setting the offset to a center, resizing the
# screen, clearing the screen with the background, converting coordinates, and normalizing a point within the rectangle
class Viewport:
    def __init__(self):
        self.surface = pg.display.set_mode((900, 600), pg.RESIZABLE)
        pg.display.set_caption("Hide from Hunger")
        self.rect = self.surface.get_rect()
        self.offset = pg.Vector2()
        self.background = self.surface.copy()

    # Given the world's 2D tile list, and the graph of connected cities, draws all the tiles onto the background as well
    # as the roads between cities
    def render_background(self, tiles, graph):
        self.background = pg.Surface((self.rect.width, self.rect.height))
        self.background.fill("blue")

        for y in range(len(tiles)):
            for x in range(len(tiles[y])):
                pg.draw.rect(
                    self.background,
                    get_color(tiles[y][x]),
                    (
                        x * TILE_SIDE_LEN - self.offset.x,
                        y * TILE_SIDE_LEN - self.offset.y,
                        TILE_SIDE_LEN,
                        TILE_SIDE_LEN
                    )
                )

        for vertex in graph:
            to_center = pg.Vector2(TILE_SIDE_LEN // 2, TILE_SIDE_LEN // 2)
            for edge in graph[vertex]:
                pg.draw.line(
                    self.background,
                    "yellow",
                    self.world_to_screen(vertex.location) + to_center,
                    self.world_to_screen(edge.location) + to_center,
                    10
                )

    # Given a position on the screen, sets the rendering offset so that when the background is drawn, the given position
    # will appear in the center of the screen
    def set_center(self, pos):
        self.offset = (pg.Vector2(pos) * TILE_SIDE_LEN +
            pg.Vector2(TILE_SIDE_LEN, TILE_SIDE_LEN) / 2 -
            pg.Vector2(self.rect.width, self.rect.height) / 2)

    # Resizes the surface and rect
    def resize(self):
        self.surface = pg.display.get_surface()
        self.rect = self.surface.get_rect()

    # Draws the background onto the surface
    def clear(self):
        self.surface.blit(self.background)

    # Converts world coordinates to screen coordinates as a vector
    def world_to_screen(self, pos):
        return pg.Vector2(pos) * TILE_SIDE_LEN - self.offset

    # Converts screen coordinates to world coordinates as a tuple
    def screen_to_world(self, point):
        vec = (pg.Vector2(point) + self.offset) // TILE_SIDE_LEN
        return int(vec.x), int(vec.y)

    # Given a point on the screen, returns that point normalized between 0 and 1 so that (0, 0) is the topleft corner of
    # the screen and (1, 1) is the bottom right corner of the screen
    def normalize_point(self, point):
        x, y = point
        return x / self.rect.width, y / self.rect.height


# Represents a hollow white box that can be placed over a tile to indicate it is selected
class Highlighter(pg.sprite.Sprite):
    def __init__(self):
        super().__init__()

        self.image = pg.Surface([TILE_SIDE_LEN, TILE_SIDE_LEN], pg.SRCALPHA)
        self.rect = self.image.get_rect()
        self.pos = 0, 0
        pg.draw.rect(self.image, "white", self.rect, TILE_SIDE_LEN // 20)
        self.deselect()

    def select(self, pos, viewport):
        self.pos = pos
        self.rect.topleft = viewport.world_to_screen(self.pos)

    def reselect(self, viewport):
        self.rect.topleft = viewport.world_to_screen(self.pos)

    def deselect(self):
        self.rect.bottomright = 0, 0


# Helper function for Viewport.renderbackground
# Given a tile, returns the color of that tile
def get_color(tile):
    return "darkgreen" if type(tile) is Wilderness else \
        "goldenrod" if type(tile) is Field else \
            ("brown" if not tile.abandoned else "grey") if type(tile) is City else "green"
