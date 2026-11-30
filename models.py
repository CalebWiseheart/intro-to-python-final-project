import random
import math
from dataclasses import dataclass


# Represents the underlying backend world state containing the games nonvisible objects; through a 2D list of tiles, a
# graph of adjacent cities, the total city population, and the position of the currently selected city; with methods for
# getting tiles within the world, getting a reference to the currently selected city, spawning the initial world state,
# and for updating the world once the button is pressed
class World:
    def __init__(self):
        self.tiles: list[list[City | Resource | None]] = []
        self.city_graph = {}
        self.population = 16
        self.current_pos = None

    # Given a position in the world returns the tile at that position
    def get_tile(self, pos):
        x, y = pos
        return self.tiles[y][x]

    # Returns a reference to the city at current pos
    def get_city(self):
        x, y = self.current_pos
        return self.tiles[y][x]

    # Given a new city, iterates over each city in city graph sorted by closeness, and if the vertex is closer to the
    # new city than any of the cities edges, the vertex is added as an edge to the city, and the city as an edge to the
    # vertex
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

    # Given a city, removes it from the graph
    def remove_city(self, city):
        for edge in self.city_graph[city]:
            self.city_graph[edge].remove(city)

        del self.city_graph[city]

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
        self.get_city().population = self.population
        self.get_city().labor.add_available(self.population)

    # Given a city, pops values from the cities labors construction and replaces the tile at the position with a new
    # tile based of the build type, until the stack is empty
    def construct_tiles(self, city):
        while city.labor.construction:
            (x, y), build_type = city.labor.construction.pop()

            if build_type == "build plain":
                self.tiles[y][x] = None
            elif build_type == "build field":
                self.tiles[y][x] = Field()
            else:
                settlement = City((x, y))
                self.connect_city(settlement)
                self.tiles[y][x] = settlement
                settlement.immigration += 16
                city.immigration -= 16

            city.labor.remove_task((x, y))

    # Iterates over each item in tiles and updates the tile if it is not a city
    def update_resources(self):
        for row in self.tiles:
            for tile in row:
                if type(tile) is not City and tile is not None:
                    tile.update()

    # Iterates over each city and calls cultivate on it, then the cities tiles are constructed; then if the city is
    # abandoned its remaining population is scattered amongst its neighboring cities weighted by distance and the city
    # is removed from the graph
    def cultivate_cities(self):
        for city in list(self.city_graph.keys()):
            city.cultivate()
            self.construct_tiles(city)
            if city.abandoned:
                sum_distance = sum([get_distance(city.location, edge.location) for edge in self.city_graph[city]])
                for edge in self.city_graph[city]:
                    edge.immigration += round(
                        (sum_distance - get_distance(city.location, edge.location)) / sum_distance * city.population
                    )
                city.labor.add_available(-city.population)
                city.population = 0
                city.morale = 0
                city.fullness = 0
                self.remove_city(city)

    # Iterates over each city and its edges in the graph; if a city has a higher morale than its edge then immigration
    # occurs if else then emigration occurs; each city is checked twice
    def migrate(self):
        for city in self.city_graph:
            for edge in self.city_graph[city]:
                if city.morale > edge.morale:
                    immigration = round((city.morale - edge.morale) / city.morale * .1 * edge.population)
                    city.immigration += immigration
                    edge.immigration -= immigration

    # Iterates over each city and its edges in the graph; if a city has a surplus of food then the food is exported to
    # each edge weighted by its fullness
    def trade(self):
        for city in self.city_graph:
            sum_full = sum([edge.fullness if edge.fullness < 1 else 0 for edge in self.city_graph[city]])
            if sum_full != 0:
                for edge in self.city_graph[city]:
                    if edge.food_supply == 0:
                        export = round((sum_full - edge.fullness) / sum_full * city.food_supply)
                        city.food_supply -= export
                        edge.food_supply += export

    # Iterates over each city and calls update and calculates the sum of all city populations
    def update_cities(self):
        self.population = 0
        for city in self.city_graph:
            city.update()
            self.population += city.population

    # Updates all the tiles and cities
    def update(self):
        self.update_resources()
        self.cultivate_cities()
        self.migrate()
        self.trade()
        self.update_cities()


# Component class representing the tasks to be carried out by a city; through its location, a dictionary with tasks as
# values and the position of each task as its key, a list containing the tasks involving creating new tiles, and the
# division of workers; with methods for getting, adding, and removing tasks, completing tasks, and keeping tally of the
# division of workers
class Labor:
    def __init__(self, workers, loc):
        self.location = loc
        self.tasks = {}
        self.construction = []

        self.available = workers
        self.hunters = 0
        self.farmers = 0

    # Given the position of a tile, returns the task corresponding to that position if else returns None
    def get_task(self, pos):
        if pos in self.tasks:
            return self.tasks[pos]
        else:
            return None

    # Given a position and a task, adds the position and task to the dictionary and ups the tally of workers
    def add_task(self, pos, task):
        is_collect = task.type == "collect"
        if is_collect and type(task.tile) is Wilderness:
            self.hunters += task.workers
        elif is_collect:
            self.farmers += task.workers

        self.tasks[pos] = task

    # Given the position of a task, removes the task and decreases the tally of workers if it exists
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

    # Given the cities morale, iterates over each task and if the task is to collect then collect is called on the tasks
    # tile and added to the sum of collected resources, if else the position and type is added to the construction array
    # to be carried out by the world; returns the sum of collected resources
    def complete_tasks(self, morale):
        resources = 0

        for pos in self.tasks.keys():
            task = self.tasks[pos]
            if task.type == "collect":
                resources += task.tile.collect(task.workers, get_distance(self.location, pos), max(morale, 0))
            else:
                self.construction.append((pos, task.type))
        return resources

    # Returns the max amount of food a city will eat with hunters eating the most and free loaders eating the least
    def get_hunger(self):
        return self.hunters * 4 + self.farmers * 3 + self.available * 2

    # Returns a number [0, 1] that represents how hard the population is being worked with farmers being the least
    # content and available workers are the most content; the result is calculated like a weighted average so that 1 is
    # returned if the entire population is available, .5 is returned if the entire population are hunters, and 0 is
    # returned if the entire population are farmers; used for calculating morale
    def get_conditions(self):
        return (self.available + self.hunters * .5) / (self.available + self.hunters + self.farmers)

    # Given a number of workers requested, if there are enough workers available then the workers are subtracted from
    # available and returns the requested workers, if else returns 0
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
            for task in sorted(self.tasks.values(), key=lambda value: value.tile.produced if value.tile else 0):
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


# Represents a city in the world through the location in the world list, the cities population, morale, fullness, and
# food supply, a labor component, and a bool indicating if the city is still active; with methods for collecting
# resources and moving the state forward
class City:
    def __init__(self, loc):
        self.location = loc

        self.population = 0
        self.morale = .1
        self.fullness = 0
        self.food_supply = 0

        self.labor = Labor(self.population, loc)

        self.abandoned = False
        self.immigration = 0
        self.delta = 0

    # Collects resources from the labor component, updates morale and fullness, then calculates the population change
    # before factoring for migration; called before migration and trade is calculated in World.update because morale and
    # fullness must be up to date, and new cities must be built before migration and trade can be calculated
    def cultivate(self):
        self.food_supply += self.labor.complete_tasks(self.morale)

        decrease = max(self.population - self.food_supply, 0)

        hunger = self.labor.get_hunger()
        fullness = min(self.food_supply / hunger if not decrease else 0, 1)
        self.food_supply -= min(hunger, self.food_supply)

        self.morale += delta_morale(
            fullness - self.fullness,
            decrease / self.population,
            (self.labor.get_conditions() - self.morale) / 10
        )
        self.morale = min(round(self.morale, 2), 1)
        self.fullness = round(fullness, 2)

        self.abandoned = self.morale <= 0 or self.population <= 0

        increase = round(self.population * fullness * self.morale)
        self.delta = increase - decrease

    # Factors immigration into the final population change and updates the population and available workers
    def update(self):
        self.delta += self.immigration
        self.population += self.delta
        self.labor.add_available(self.delta)


# Helper function for city.cultivate that given the change in fullness [-1, 1], the percentage of population decrease
# [0, 1], and a factor representing the labor conditions relative to the current morale divided by a step [-1, 1];
# returns the change in morale
def delta_morale(delta_full, mortality, labor_factor):
    return delta_full if delta_full >=0 else delta_full / 2 - math.sqrt(mortality) + labor_factor


# Data class representing a task to be completed by a city through the number of workers, the resource tile where the
# task will be carried out, and the type of task to do; with factory methods for creating tasks of each type
@dataclass
class Task:
    workers: int
    tile: Resource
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


# Base class representing a tile containing food in the world through the carrying capacity of food, the total amount of
# food that can be taken, the rate at which the food regenerates, and the last amount of food produced; with methods for
# extracting and regenerating food
class Resource:
    def __init__(self, cap, rate):
        self.carry_cap = cap
        self.resources = cap
        self.regrowth = rate
        self.produced = 0

    # Virtual method that given an amount of size 16 worker groups, can be overridden to return the additional food per
    # worker gained by adding the last worker group
    def marginal_gain(self, groups):
        return 1

    # Returns the available resources as a percentage of the carrying capacity
    def density(self):
        return self.resources / self.carry_cap

    # Given the amount of size 16 worker groups sent, returns the amount of food produced by each worker based off the
    # marginal gain
    def worker_output(self, groups):
        return max(sum([self.marginal_gain(i) for i in range(1, groups + 1)]), 1)

    # Given the number of workers sent, the distance the workers travel, and the morale of the workers; returns the
    # amount of food produced by these workers and subtracts that number from its total resources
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

    # Regrows resources based on the regrowth rate and density
    def update(self):
        self.resources += self.resources * self.regrowth * (1 - self.density())


class Wilderness(Resource):
    def __init__(self):
        super().__init__(10000, .1)

    def marginal_gain(self, groups):
        return max(3 + -.5 * groups, -1)


class Field(Resource):
    def __init__(self):
        super().__init__(100000, .01)

    def marginal_gain(self, groups):
        return max(2 + -.2 * groups, -1)


# Helper function that given two points in the world returns the distance between them using the pythagorean theorem
def get_distance(at, to):
    a1, b1 = at
    a2, b2 = to
    return math.sqrt((a2 - a1) ** 2 + (b2 - b1) ** 2)
