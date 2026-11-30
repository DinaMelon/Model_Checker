import sys
import types

import pytest
from unittest.mock import MagicMock


# ============================================================
# ПОДГОТОВКА ИМИТАЦИИ BLENDER B MESH
# ============================================================

class FakeVertex:
    # Имитируем вершину сетки Blender
    def __init__(self, index):
        self.index = index

        # Список рёбер, соединённых с вершиной
        self.link_edges = []


class FakeEdge:
    # Имитируем ребро между двумя вершинами
    def __init__(self, vertex_a, vertex_b):
        self.verts = (vertex_a, vertex_b)

    def other_vert(self, vertex):
        # Возвращаем соседнюю вершину
        if vertex == self.verts[0]:
            return self.verts[1]

        return self.verts[0]


class FakeBMesh:
    # Имитируем объект BMesh
    def __init__(self):
        self.verts = []
        self.edges = []
        self.freed = False

    def from_mesh(self, mesh):
        # Создаём вершины на основе тестовой сетки
        self.verts = [
            FakeVertex(vertex.index)
            for vertex in mesh.vertices
        ]

        # Создаём рёбра и связываем их с вершинами
        for edge_indices in mesh.edges:
            vertex_a = self.verts[edge_indices[0]]
            vertex_b = self.verts[edge_indices[1]]

            edge = FakeEdge(vertex_a, vertex_b)

            self.edges.append(edge)

            vertex_a.link_edges.append(edge)
            vertex_b.link_edges.append(edge)

    def calc_volume(self, signed=False):
        # Возвращаем заранее заданный тестовый объём
        return self.test_volume

    def free(self):
        # Отмечаем, что BMesh был освобождён
        self.freed = True


class FakeBMeshFactory:
    # Создаём BMesh для конкретной тестовой сетки
    def __init__(self, volume=0.0):
        self.volume = volume
        self.instances = []

    def new(self):
        # Создаём новый тестовый BMesh
        bm = FakeBMesh()
        bm.test_volume = self.volume

        self.instances.append(bm)

        return bm


# Подменяем модуль bmesh до импорта geometry.py
# Это позволяет запускать тесты вне Blender
fake_bmesh = types.ModuleType("bmesh")
fake_bmesh.new = FakeBMeshFactory().new

sys.modules["bmesh"] = fake_bmesh


# Теперь можно импортировать тестируемые функции
from geometry import (
    mesh_objects,
    stats,
    model_signature,
    loose_component_count,
)


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ОБЪЕКТЫ ДЛЯ ТЕСТИРОВАНИЯ
# ============================================================

class FakeMesh:
    # Имитируем сетку объекта Blender
    def __init__(
        self,
        vertex_count=0,
        edges=None,
        polygon_areas=None
    ):
        # Создаём вершины с индексами от 0 до vertex_count - 1
        self.vertices = [
            types.SimpleNamespace(index=i)
            for i in range(vertex_count)
        ]

        # Рёбра задаются парами индексов вершин
        self.edges = edges or []

        # Создаём полигоны с указанными площадями
        self.polygons = [
            types.SimpleNamespace(area=area)
            for area in (polygon_areas or [])
        ]


class FakeObject:
    # Имитируем объект Blender
    def __init__(
        self,
        object_type="MESH",
        hide_render=False,
        dimensions=(1.0, 1.0, 1.0),
        mesh=None
    ):
        self.type = object_type
        self.hide_render = hide_render
        self.dimensions = dimensions

        # Если сетка не задана, создаём пустую
        self.mesh = mesh or FakeMesh()

        # Объект, возвращаемый методом evaluated_get()
        self.evaluated_object = MagicMock()

        self.evaluated_object.to_mesh.return_value = self.mesh

        # Имитируем очистку временной сетки
        self.evaluated_object.to_mesh_clear = MagicMock()

    def evaluated_get(self, depsgraph):
        # Возвращаем имитацию вычисленного объекта
        return self.evaluated_object


@pytest.fixture
def depsgraph():
    # Для тестов достаточно фиктивного объекта
    return object()


# ============================================================
# ТЕСТЫ ФУНКЦИИ mesh_objects()
# ============================================================

def test_mesh_objects_returns_only_visible_meshes():
    # Создаём видимый меш
    visible_mesh = FakeObject(
        object_type="MESH",
        hide_render=False
    )

    # Создаём меш, скрытый при рендеринге
    hidden_mesh = FakeObject(
        object_type="MESH",
        hide_render=True
    )

    # Создаём объект другого типа
    camera = FakeObject(
        object_type="CAMERA",
        hide_render=False
    )

    # Передаём все три объекта
    result = mesh_objects([
        visible_mesh,
        hidden_mesh,
        camera
    ])

    # Должен остаться только видимый меш
    assert result == [visible_mesh]


def test_mesh_objects_returns_empty_list():
    # Если все объекты скрыты или не являются мешами,
    # результат должен быть пустым
    objects = [
        FakeObject("CAMERA"),
        FakeObject("MESH", hide_render=True),
    ]

    assert mesh_objects(objects) == []


def test_mesh_objects_keeps_multiple_visible_meshes():
    # Создаём несколько видимых мешей
    first = FakeObject("MESH")
    second = FakeObject("MESH")
    third = FakeObject("MESH")

    result = mesh_objects([first, second, third])

    # Все три объекта должны остаться
    assert result == [first, second, third]


# ============================================================
# ТЕСТЫ ФУНКЦИИ stats()
# ============================================================

def test_stats_returns_object_characteristics(depsgraph):
    # Создаём сетку с четырьмя вершинами и двумя полигонами
    mesh = FakeMesh(
        vertex_count=4,
        polygon_areas=[2.0, 3.0]
    )

    # Создаём объект с известными размерами
    obj = FakeObject(
        dimensions=(2.0, 3.0, 4.0),
        mesh=mesh
    )

    # Заменяем фабрику BMesh для этого теста
    factory = FakeBMeshFactory(volume=12.0)
    fake_bmesh.new = factory.new

    # Вычисляем характеристики объекта
    result = stats(obj, depsgraph)

    # Проверяем размеры объекта
    assert result["dimensions"] == [2.0, 3.0, 4.0]

    # Проверяем объём
    assert result["volume"] == pytest.approx(12.0)

    # Площадь поверхности равна сумме площадей полигонов
    assert result["surface"] == pytest.approx(5.0)

    # Проверяем количество вершин
    assert result["vertices"] == 4

    # Проверяем количество полигонов
    assert result["polygons"] == 2


def test_stats_clears_evaluated_mesh(depsgraph):
    # Создаём тестовый объект
    obj = FakeObject(
        mesh=FakeMesh(vertex_count=3)
    )

    # Подготавливаем BMesh с нулевым объёмом
    fake_bmesh.new = FakeBMeshFactory(volume=0.0).new

    # Вызываем функцию
    stats(obj, depsgraph)

    # Проверяем, что временная сетка была очищена
    obj.evaluated_object.to_mesh_clear.assert_called_once()


def test_stats_empty_mesh(depsgraph):
    # Создаём объект без вершин и полигонов
    obj = FakeObject(
        dimensions=(0.0, 0.0, 0.0),
        mesh=FakeMesh()
    )

    # Для пустой сетки объём равен нулю
    fake_bmesh.new = FakeBMeshFactory(volume=0.0).new

    result = stats(obj, depsgraph)

    # Проверяем все характеристики пустой сетки
    assert result["dimensions"] == [0.0, 0.0, 0.0]
    assert result["volume"] == 0.0
    assert result["surface"] == 0.0
    assert result["vertices"] == 0
    assert result["polygons"] == 0


# ============================================================
# ТЕСТЫ ФУНКЦИИ model_signature()
# ============================================================

def test_model_signature_combines_multiple_objects(depsgraph):
    # Создаём первую модель
    first = FakeObject(
        dimensions=(2.0, 3.0, 4.0),
        mesh=FakeMesh(
            vertex_count=4,
            polygon_areas=[2.0]
        )
    )

    # Создаём вторую модель
    second = FakeObject(
        dimensions=(5.0, 1.0, 2.0),
        mesh=FakeMesh(
            vertex_count=8,
            polygon_areas=[3.0, 4.0]
        )
    )

    # Объём каждого объекта будет равен 10
    fake_bmesh.new = FakeBMeshFactory(volume=10.0).new

    # Вычисляем общую сигнатуру
    result = model_signature(
        [first, second],
        depsgraph
    )

    # Максимальный размер по каждой оси:
    # X = max(2, 5) = 5
    # Y = max(3, 1) = 3
    # Z = max(4, 2) = 4
    assert result["dimensions"] == [5.0, 3.0, 4.0]

    # Суммарный объём: 10 + 10 = 20
    assert result["volume"] == pytest.approx(20.0)

    # Суммарная площадь: 2 + 3 + 4 = 9
    assert result["surface"] == pytest.approx(9.0)

    # Суммарное количество вершин: 4 + 8 = 12
    assert result["vertices"] == 12

    # Всего три полигона
    assert result["polygons"] == 3

    # В модели два объекта
    assert result["object_count"] == 2


def test_model_signature_ignores_hidden_objects(depsgraph):
    # Создаём видимый меш
    visible = FakeObject(
        dimensions=(1.0, 2.0, 3.0),
        mesh=FakeMesh(vertex_count=4)
    )

    # Создаём скрытый при рендеринге меш
    hidden = FakeObject(
        hide_render=True,
        dimensions=(100.0, 100.0, 100.0),
        mesh=FakeMesh(vertex_count=100)
    )

    fake_bmesh.new = FakeBMeshFactory(volume=5.0).new

    result = model_signature(
        [visible, hidden],
        depsgraph
    )

    # Характеристики скрытого объекта не должны учитываться
    assert result["dimensions"] == [1.0, 2.0, 3.0]
    assert result["vertices"] == 4
    assert result["object_count"] == 1
    assert result["volume"] == pytest.approx(5.0)


def test_model_signature_empty_list(depsgraph):
    # Если объектов нет, все характеристики должны быть нулевыми
    result = model_signature([], depsgraph)

    assert result["dimensions"] == [0.0, 0.0, 0.0]
    assert result["volume"] == 0.0
    assert result["surface"] == 0.0
    assert result["vertices"] == 0
    assert result["polygons"] == 0
    assert result["object_count"] == 0


# ============================================================
# ТЕСТЫ ФУНКЦИИ loose_component_count()
# ============================================================

def test_loose_component_count_two_components(depsgraph):
    # Создаём две отдельные группы по четыре вершины
    # Первая группа: 0-1-2-3
    # Вторая группа: 4-5-6-7
    mesh = FakeMesh(
        vertex_count=8,
        edges=[
            (0, 1),
            (1, 2),
            (2, 3),
            (4, 5),
            (5, 6),
            (6, 7),
        ]
    )

    obj = FakeObject(mesh=mesh)

    # Подменяем BMesh фабрикой для текущей сетки
    factory = FakeBMeshFactory()
    fake_bmesh.new = factory.new

    # Подсчитываем компоненты
    result = loose_component_count(
        obj,
        depsgraph,
        min_vertices=4
    )

    # Две группы, в каждой по четыре вершины
    assert result == 2


def test_loose_component_count_ignores_small_components(depsgraph):
    # Первая группа содержит четыре вершины
    # Вторая группа содержит только две вершины
    mesh = FakeMesh(
        vertex_count=6,
        edges=[
            (0, 1),
            (1, 2),
            (2, 3),
            (4, 5),
        ]
    )

    obj = FakeObject(mesh=mesh)

    fake_bmesh.new = FakeBMeshFactory().new

    # Учитываем только компоненты минимум из четырёх вершин
    result = loose_component_count(
        obj,
        depsgraph,
        min_vertices=4
    )

    # Маленькая группа должна быть проигнорирована
    assert result == 1


def test_loose_component_count_empty_mesh(depsgraph):
    # Пустая сетка не содержит связанных компонентов
    obj = FakeObject(mesh=FakeMesh())

    fake_bmesh.new = FakeBMeshFactory().new

    result = loose_component_count(
        obj,
        depsgraph,
        min_vertices=4
    )

    assert result == 0


def test_loose_component_count_cleans_resources(depsgraph):
    # Создаём сетку с одной группой из четырёх вершин
    mesh = FakeMesh(
        vertex_count=4,
        edges=[
            (0, 1),
            (1, 2),
            (2, 3),
        ]
    )

    obj = FakeObject(mesh=mesh)

    # Сохраняем фабрику, чтобы проверить освобождение BMesh
    factory = FakeBMeshFactory()
    fake_bmesh.new = factory.new

    # Выполняем подсчёт
    loose_component_count(
        obj,
        depsgraph,
        min_vertices=4
    )

    # BMesh должен быть освобождён
    assert factory.instances[0].freed is True

    # Временная сетка должна быть очищена
    obj.evaluated_object.to_mesh_clear.assert_called_once()