import random
import math
from dataclasses import dataclass


# Represents the underlying backend world state containing the games nonvisible objects; through a 2D list of tiles, a
# graph of adjacent cities, the total city population, and the position of the currently selected city; with methods for
# getting tiles within the world, getting a reference to the currently selected city, spawning the initial world state,
# and for updating the world once the button is pressed
class World:
    def __init__(self):
        self.tiles = []
        self.city_graph = {}
        self.population = 0
        self.current_pos = None

    # Given a position in the world returns the tile at that position
    def get_tile(self, pos) -> City | Wilderness | Field | None:
        x, y = pos
        return self.tiles[y][x]

    # Returns a reference to the city at current pos
    def get_city(self) -> City:
        x, y = self.current_pos
        return self.tiles[y][x]


    def connect_city(self, city):
        edges = []
        vertices = list(self.city_graph.keys())
        vertices.sort(key=lambda v: get_distance(city.location, v.location))

        for vertex in vertices:
            distance = get_distance(city.location, vertex.location)

            if True not in [get_distance(edge.location, vertex.location) < distance for edge in edges]:
                self.city_graph[vertex].append(city)
                edges.append(vertex)
        self.city_graph[city] = edges


    # Given the side length of the world, fills its tiles list randomly with wilderness and plains tiles up to the side
    # length with one city tile in the center, then sets the current pos to the starting city, adds the starting city to
    # the city graph, and sets the total population to the starting cities population
    def spawn(self, side_len):
        self.tiles = [[
            City((x, y)) if (x, y) == (side_len // 2, side_len // 2) else
            Wilderness() if random.random() > .2 else
            None for x in range(side_len)
        ] for y in range(side_len)]

        self.current_pos = (side_len // 2, side_len // 2)
        self.city_graph = {self.get_city(): []}
        self.population = self.get_city().population

    def construct_tiles(self, labor):
        while labor.construction:
            (x, y), build_type = labor.construction.pop()

            if build_type == "build plain":
                self.tiles[y][x] = None
            elif build_type == "build field":
                self.tiles[y][x] = Field()
            else:  # TODO: remove population of new city from old city
                settlement = City((x, y))
                self.connect_city(settlement)
                self.tiles[y][x] = settlement

            labor.remove_task((x, y))

    def update(self):
        for row in self.tiles:
            for tile in row:
                if type(tile) is not City and tile is not None:
                    tile.update()

        self.population = 0
        for city in list(self.city_graph.keys()):
            city.update()
            self.construct_tiles(city.labor)
            self.population += city.population


class Labor:
    def __init__(self, workers, loc):
        self.location = loc
        self.tasks = {}
        self.construction = []

        self.available = workers
        self.hunters = 0
        self.farmers = 0

    def get_task(self, pos):
        if pos in self.tasks:
            return self.tasks[pos]
        else:
            return None

    def get_hunger(self):
        return self.hunters * 4 + self.farmers * 3 + self.available * 2

    def take_workers(self, workers):
        if workers <= self.available:
            self.available -= workers
            return workers
        else:
            return 0

    # Given a change in population, adds the change to the available workers, and if there are no longer enough workers
    # to complete all the tasks, then workers are removed from each task until the total number of workers is equal to
    # the population, starting from the task with the lowest last yield to the highest
    def add_available(self, delta):
        self.available += delta
        if self.available < 0:
            for task in sorted(self.tasks.values(), key=lambda value: value.tile.produced):
                if task.workers >= -self.available:
                    task.workers += self.available
                    self.hunters += self.available if type(task.tile) is Wilderness else 0
                    self.farmers += self.available if type(task.tile) is Field else 0
                    self.available = 0
                    break
                else:
                    self.available += task.workers
                    self.hunters -= task.workers if type(task.tile) is Wilderness else 0
                    self.farmers -= task.workers if type(task.tile) is Field else 0
                    task.workers = 0

    def add_task(self, pos, task):
        is_collect = task.type == "collect"
        if is_collect and type(task.tile) is Wilderness:
            self.hunters += task.workers
        elif is_collect:
            self.farmers += task.workers

        self.tasks[pos] = task

    def remove_task(self, pos):
        if pos in self.tasks:
            task = self.tasks[pos]
            self.available += task.workers

            is_collect = task.type == "collect"
            if is_collect and type(task.tile) is Wilderness:
                self.hunters -= task.workers
            elif is_collect:
                self.farmers -= task.workers

            del self.tasks[pos]

    def complete_tasks(self, morale):
        resources = 0

        for pos in self.tasks.keys():
            task = self.tasks[pos]
            if task.type == "collect":
                resources += task.tile.collect(task.workers, get_distance(self.location, pos), morale)
            else:
                self.construction.append((pos, task.type))
        return resources


class City:
    def __init__(self, loc):
        self.location = loc

        self.population = 128
        self.morale = .1
        self.fullness = 0
        self.food_supply = 0

        self.labor = Labor(self.population, loc)

        self.abandoned = False

    def update(self):
        self.food_supply += self.labor.complete_tasks(self.morale)

        starvation = max(self.population - self.food_supply, 0)
        disease = 0
        natural = 0
        decrease = starvation + disease + natural

        hunger = self.labor.get_hunger()
        fullness = min(self.food_supply / hunger if not starvation else 0, 1)
        self.food_supply -= min(hunger, self.food_supply)

        self.morale += delta_morale(fullness - self.fullness, decrease / self.population)
        self.morale = round(self.morale, 2)

        increase = round(self.population * fullness * self.morale)
        delta = increase - decrease
        self.fullness = round(fullness, 2)
        self.population += delta
        self.labor.add_available(delta)

        if self.morale == 0 or self.population == 0:
            self.abandoned = True
            self.update = lambda: None


def delta_morale(delta_full, mortal):
    # delta_full: [-1, 1] mortal: [0, 1]
    return delta_full if delta_full >=0 else delta_full / 4 - mortal  # [-1.25, 1]


@dataclass
class Task:
    workers: int
    tile: object
    type: str

    @staticmethod
    def collect(tile, workers=0):
        return Task(workers, tile, "collect")

    @staticmethod
    def build_plain(tile):
        return Task(128, tile, "build plain")

    @staticmethod
    def build_field(tile):
        return Task(64, tile, "build field")

    @staticmethod
    def build_city(tile):
        return Task(128, tile, "build city")


class Resource:
    def __init__(self, cap):
        self.carry_cap = cap
        self.resources = cap
        self.produced = 0

    def marginal_gain(self, groups):
        return 1

    def density(self):
        return self.resources / self.carry_cap

    def worker_output(self, groups):
        return max(sum([self.marginal_gain(i) for i in range(1, groups + 1)]), 1)

    def collect(self, workers, distance, morale):
        groups = workers // 16
        distance_factor = (-.5 * (distance - 1) + 1)
        density_factor = self.density() ** .25
        morale_factor = morale ** .25

        self.produced = round(min(
            self.worker_output(groups) * workers * density_factor * distance_factor * morale_factor,
            self.resources - .001
        ))
        self.resources -= self.produced
        return self.produced

    def update(self):
        self.resources += self.resources * (1 - self.density())


class Wilderness(Resource):
    def __init__(self):
        super().__init__(10000)

    def marginal_gain(self, groups):
        return max(3 + -.5 * groups, -1)

class Field(Resource):
    def __init__(self):
        super().__init__(100000)

    def marginal_gain(self, groups):
        return max(2 + -.2 * groups, -1)


def get_distance(at, to):
    a1, b1 = at
    a2, b2 = to
    return math.sqrt((a2 - a1) ** 2 + (b2 - b1) ** 2)
