import pygame as pg
from visuals import Viewport, Highlighter
from user_interface import CityMenu, WildernessMenu, PlainMenu, FieldMenu, Button, Info
from models import World, City, Wilderness, Field, get_distance

FRAMERATE = 60

def render_button():
    image = pg.Surface((50, 50), pg.SRCALPHA)
    pg.draw.polygon(image, "white", [(0, 0), (30, 25), (0, 50)])
    pg.draw.rect(image, "white", (35, 0, 15, 50))
    return image

def anchor_all(layers, rect):
    for element in layers.sprites():
        element.anchor(rect)

def main():
    pg.init()

    viewport = Viewport()
    world = World()
    world.spawn(32)

    viewport.set_center(world.current_pos)
    viewport.render_background(world.tiles, world.city_graph)

    highlighter = Highlighter()

    city_menu = CityMenu(world.get_city())
    wilderness_menu = WildernessMenu()
    plain_menu = PlainMenu()
    field_menu = FieldMenu()

    def close_menus():
        wilderness_menu.close()
        plain_menu.close()
        field_menu.close()

    def update_and_refresh():
        close_menus()
        world.update()
        viewport.render_background(world.tiles, world.city_graph)

    button = Button(render_button(), update_and_refresh, "topright", (.99, .01))
    population = Info(world, "population", "center", (.5, .05), True)
    ui = pg.sprite.LayeredUpdates(button, population)
    city_menu.spawn(ui, viewport.rect, "topleft", (.01, .01))
    anchor_all(ui, viewport.rect)

    running = True
    clock = pg.Clock()

    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
            elif event.type == pg.WINDOWRESIZED:
                viewport.resize()
                viewport.set_center((16, 16))
                viewport.render_background(world.tiles, world.city_graph)
                anchor_all(ui, viewport.rect)
                highlighter.reselect(viewport)
            elif event.type == pg.MOUSEBUTTONDOWN:
                mouse = pg.mouse.get_pos()
                interaction = ui.get_sprites_at(mouse)
                tile_pos = viewport.screen_to_world(mouse)
                if interaction:
                    for element in interaction:
                        element.click(mouse)
                elif 0 < tile_pos[0] < len(world.tiles) and 0 < tile_pos[1] < len(world.tiles[0]):
                    highlighter.select(tile_pos, viewport)
                    tile = world.get_tile(tile_pos)

                    if mouse[0] < viewport.rect.width // 2:
                        spawn_attr = "topright"
                        spawn_pos = viewport.normalize_point((
                            highlighter.rect.x - 25,
                            highlighter.rect.y - 25
                        ))
                    else:
                        spawn_attr = "topleft"
                        spawn_pos = viewport.normalize_point((
                            highlighter.rect.topright[0] + 25,
                            highlighter.rect.topright[1] - 25
                        ))

                    if type(tile) is Wilderness:
                        close_menus()
                        if get_distance(world.current_pos, tile_pos) > 3:
                            highlighter.deselect()
                        else:
                            wilderness_menu.spawn(ui, viewport.rect, spawn_attr, spawn_pos)
                            wilderness_menu.set_task(world.get_city().labor, tile_pos, tile)
                    elif type(tile) is Field:
                        close_menus()
                        if get_distance(world.current_pos, tile_pos) > 3:
                            highlighter.deselect()
                        else:
                            field_menu.spawn(ui, viewport.rect, spawn_attr, spawn_pos)
                            field_menu.set_task(world.get_city().labor, tile_pos, tile)
                    elif type(tile) is City and tile_pos == world.current_pos:
                        highlighter.deselect()
                        if city_menu in ui.sprites():
                            city_menu.close()
                        elif not tile.abandoned:
                            city_menu.spawn(ui, viewport.rect, "topleft", (.01, .01))
                    elif type(tile) is City:
                        highlighter.deselect()
                        world.current_pos = tile_pos
                        viewport.set_center(world.current_pos)
                        viewport.render_background(world.tiles, world.city_graph)
                        if not tile.abandoned:
                            city_menu.set_city(world.get_city())
                            city_menu.spawn(ui, viewport.rect, "topleft", (.01, .01))
                        close_menus()
                    else:
                        close_menus()
                        plain_menu.spawn(ui, viewport.rect, spawn_attr, spawn_pos)
                        plain_menu.set_task(world.get_city().labor, tile_pos, tile)

        ui.update()
        anchor_all(ui, viewport.rect)
        viewport.clear()
        viewport.surface.blit(highlighter.image, highlighter.rect)
        ui.draw(viewport.surface)
        pg.display.flip()
        clock.tick(FRAMERATE)

    pg.quit()

if __name__ == "__main__":
    main()
