import importlib
import sys
import types

import pytest

from types import SimpleNamespace
from unittest.mock import MagicMock


# ============================================================
# ПОДГОТОВКА К ИМПОРТУ МОДУЛЯ
# ============================================================

# В обычном Python Blender может быть недоступен.
# Создаём минимальную имитацию модуля bpy.
fake_bpy = types.ModuleType("bpy")

fake_bpy.context = SimpleNamespace(
    evaluated_depsgraph_get=MagicMock(
        return_value=object()
    )
)

# Регистрируем имитацию до импорта check.py.
# Если тесты запускаются внутри Blender, настоящий bpy сохраняется.
sys.modules.setdefault("bpy", fake_bpy)

# Импортируем тестируемый модуль как часть пакета.
# Замените model_checker на имя папки вашего аддона.
check_module = importlib.import_module(
    "model_checker.check"
)


# ============================================================
# ВСПОМОГАТЕЛЬНЫЕ ДАННЫЕ
# ============================================================

@pytest.fixture
def settings():
    # Создаём настройки с известными допусками.
    return SimpleNamespace(
        dimension_tolerance=5,
        geometry_tolerance=12,
        component_tolerance=0,
    )


@pytest.fixture
def reference_object():
    # Описываем один объект эталонной модели.
    return {
        "name": "Cube",
        "dimensions": [2.0, 2.0, 2.0],
        "volume": 8.0,
        "surface": 24.0,
        "vertices": 8,
        "polygons": 6,
        "loose_components": 1,
    }


@pytest.fixture
def reference_model():
    # Описываем общие характеристики эталонной модели.
    return {
        "dimensions": [2.0, 2.0, 2.0],
        "volume": 8.0,
        "surface": 24.0,
        "vertices": 8,
        "polygons": 6,
        "object_count": 1,
    }


@pytest.fixture
def assignment(reference_object, reference_model):
    # Формируем задание в формате, который ожидает check().
    return {
        "reference": {
            "model": reference_model,
            "objects": [reference_object],
        },
        "criteria": {
            "dimension_tolerance": 5,
            "geometry_tolerance": 12,
            "component_tolerance": 0,
        },
    }


@pytest.fixture
def student_object():
    # Создаём имитацию объекта Blender.
    return SimpleNamespace(
        name="Cube",
        type="MESH",
        hide_render=False,
        dimensions=(2.0, 2.0, 2.0),
    )


@pytest.fixture
def student_stats():
    # Характеристики объекта ученика совпадают с эталоном.
    return {
        "dimensions": [2.0, 2.0, 2.0],
        "volume": 8.0,
        "surface": 24.0,
        "vertices": 8,
        "polygons": 6,
    }


# ============================================================
# ТЕСТЫ ФУНКЦИИ best_object()
# ============================================================

def test_best_object_selects_matching_object(
    monkeypatch,
    reference_object,
    student_object,
):
    # Подготавливаем второй объект с худшими характеристиками.
    other_object = SimpleNamespace(
        name="Other",
        type="MESH",
        hide_render=False,
        dimensions=(10.0, 10.0, 10.0),
    )

    # Первый объект имеет характеристики эталона.
    # Второй объект значительно отличается от эталона.
    def fake_stats(obj, depsgraph):
        if obj is student_object:
            return {
                "dimensions": [2.0, 2.0, 2.0],
                "volume": 8.0,
                "surface": 24.0,
            }

        return {
            "dimensions": [10.0, 10.0, 10.0],
            "volume": 1000.0,
            "surface": 600.0,
        }

    # Подменяем функцию вычисления характеристик.
    monkeypatch.setattr(
        check_module,
        "stats",
        fake_stats,
    )

    # Ищем лучший объект среди двух кандидатов.
    result = check_module.best_object(
        reference_object,
        [student_object, other_object],
        set(),
        object(),
    )

    # Лучшим должен оказаться первый объект.
    assert result == 0


def test_best_object_skips_used_objects(
    monkeypatch,
    reference_object,
    student_object,
):
    # Второй объект также подходит по характеристикам.
    second_object = SimpleNamespace(
        name="Cube.001",
        type="MESH",
        hide_render=False,
        dimensions=(2.0, 2.0, 2.0),
    )

    # Возвращаем одинаковые характеристики обоих объектов.
    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: {
            "dimensions": [2.0, 2.0, 2.0],
            "volume": 8.0,
            "surface": 24.0,
        },
    )

    # Первый кандидат уже используется.
    result = check_module.best_object(
        reference_object,
        [student_object, second_object],
        {0},
        object(),
    )

    # Повторно выбирать первый объект нельзя.
    assert result == 1


def test_best_object_returns_none_when_all_used(
    monkeypatch,
    reference_object,
    student_object,
):
    # Настраиваем функцию характеристик.
    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: {
            "dimensions": [2.0, 2.0, 2.0],
            "volume": 8.0,
            "surface": 24.0,
        },
    )

    # Единственный кандидат уже использован.
    result = check_module.best_object(
        reference_object,
        [student_object],
        {0},
        object(),
    )

    # Подходящего свободного объекта нет.
    assert result is None


def test_best_object_returns_none_for_empty_candidates(
    reference_object,
):
    # Если кандидатов нет, функция не должна выбирать объект.
    result = check_module.best_object(
        reference_object,
        [],
        set(),
        object(),
    )

    assert result is None


def test_best_object_considers_object_name(
    monkeypatch,
    reference_object,
):
    # Оба объекта имеют одинаковую геометрию.
    # Имя первого совпадает с именем эталона.
    matching_name = SimpleNamespace(name="Cube")

    # Имя второго объекта не совпадает с эталоном.
    different_name = SimpleNamespace(name="Unknown")

    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: {
            "dimensions": [2.0, 2.0, 2.0],
            "volume": 8.0,
            "surface": 24.0,
        },
    )

    # Оба объекта имеют одинаковые геометрические характеристики.
    # Поэтому результат должен зависеть от бонуса за совпадение имени.
    result = check_module.best_object(
        reference_object,
        [matching_name, different_name],
        set(),
        object(),
    )

    assert result == 0


# ============================================================
# ТЕСТЫ ФУНКЦИИ check()
# ============================================================

def test_check_raises_error_for_empty_objects(settings):
    # Передаём пустой список объектов.
    # Проверяем, что функция сообщает об ошибке.
    with pytest.raises(
        ValueError,
        match="Select student's mesh objects.",
    ):
        check_module.check(
            [],
            {},
            settings,
        )


def test_check_returns_perfect_score(
    monkeypatch,
    assignment,
    settings,
    student_object,
    student_stats,
    reference_model,
):
    # Имитируем фильтрацию объектов.
    monkeypatch.setattr(
        check_module,
        "mesh_objects",
        lambda objects: list(objects),
    )

    # Имитируем получение общей сигнатуры модели.
    monkeypatch.setattr(
        check_module,
        "model_signature",
        lambda objects, depsgraph: reference_model.copy(),
    )

    # Имитируем вычисление характеристик объекта.
    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: student_stats.copy(),
    )

    # Имитируем вычисление оценок сравнения.
    # Все показатели равны 100%.
    monkeypatch.setattr(
        check_module,
        "compare",
        lambda *args: {
            "dimensions_score": 100.0,
            "volume_score": 100.0,
            "surface_score": 100.0,
            "shape_score": 100.0,
            "dimensions_error": 0.0,
            "volume_error": 0.0,
            "surface_error": 0.0,
            "shape_error": 0.0,
            "reference_dimensions": [2.0, 2.0, 2.0],
            "student_dimensions": [2.0, 2.0, 2.0],
            "dimensions_difference": [0.0, 0.0, 0.0],
            "dimensions_correction": [0.0, 0.0, 0.0],
        },
    )

    # Запускаем полную проверку модели.
    result = check_module.check(
        [student_object],
        assignment,
        settings,
    )

    # Все объекты эталона найдены.
    assert result["parts"] == 100.0

    # Все размеры совпадают.
    assert result["dimensions"] == 100.0

    # Все геометрические показатели совпадают.
    assert result["geometry"] == 100.0

    # Итоговая оценка также равна 100%.
    assert result["overall"] == 100.0

    # Отсутствующих и лишних объектов нет.
    assert result["missing"] == []
    assert result["extras"] == []


def test_check_reports_missing_objects(
    monkeypatch,
    assignment,
    settings,
    reference_model,
):
    # Ученик не предоставил ни одного объекта.
    # Используем непустой список на входе check(),
    # но фильтрация удаляет все объекты.
    fake_object = SimpleNamespace(
        name="Camera",
        type="CAMERA",
        hide_render=False,
    )

    monkeypatch.setattr(
        check_module,
        "mesh_objects",
        lambda objects: [],
    )

    # Поскольку check() отклоняет пустую модель,
    # отсутствие частей нельзя проверить таким способом.
    # Для проверки missing нужен хотя бы один объект ученика.
    student_object = SimpleNamespace(
        name="Extra",
        type="MESH",
        hide_render=False,
        dimensions=(1.0, 1.0, 1.0),
    )

    monkeypatch.setattr(
        check_module,
        "mesh_objects",
        lambda objects: list(objects),
    )

    monkeypatch.setattr(
        check_module,
        "model_signature",
        lambda objects, depsgraph: {
            "dimensions": [1.0, 1.0, 1.0],
            "volume": 1.0,
            "surface": 6.0,
            "vertices": 8,
            "polygons": 6,
            "object_count": 1,
        },
    )

    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: {
            "dimensions": [1.0, 1.0, 1.0],
            "volume": 1.0,
            "surface": 6.0,
            "vertices": 8,
            "polygons": 6,
        },
    )

    # Заставляем best_object сообщить, что эталонная часть не найдена.
    monkeypatch.setattr(
        check_module,
        "best_object",
        lambda *args: None,
    )

    # Проверяем модель, в которой нет совпадающих частей.
    result = check_module.check(
        [student_object],
        assignment,
        settings,
    )

    # Эталонный объект Cube должен попасть в список отсутствующих.
    assert result["missing"] == ["Cube"]

    # Объект ученика не был использован при сопоставлении,
    # поэтому он считается лишним.
    assert result["extras"] == ["Extra"]

    # Ни одна эталонная часть не найдена.
    assert result["parts"] == 0.0


def test_check_returns_expected_keys(
    monkeypatch,
    assignment,
    settings,
    student_object,
    student_stats,
    reference_model,
):
    # Подменяем функции, не относящиеся к проверяемой структуре результата.
    monkeypatch.setattr(
        check_module,
        "mesh_objects",
        lambda objects: list(objects),
    )

    monkeypatch.setattr(
        check_module,
        "model_signature",
        lambda objects, depsgraph: reference_model.copy(),
    )

    monkeypatch.setattr(
        check_module,
        "stats",
        lambda obj, depsgraph: student_stats.copy(),
    )

    monkeypatch.setattr(
        check_module,
        "compare",
        lambda *args: {
            "dimensions_score": 100.0,
            "volume_score": 100.0,
            "surface_score": 100.0,
            "shape_score": 100.0,
            "dimensions_error": 0.0,
            "volume_error": 0.0,
            "surface_error": 0.0,
            "shape_error": 0.0,
            "reference_dimensions": [2.0, 2.0, 2.0],
            "student_dimensions": [2.0, 2.0, 2.0],
            "dimensions_difference": [0.0, 0.0, 0.0],
            "dimensions_correction": [0.0, 0.0, 0.0],
        },
    )

    # Выполняем проверку.
    result = check_module.check(
        [student_object],
        assignment,
        settings,
    )

    # Проверяем, что результат содержит все ожидаемые поля.
    expected_keys = {
        "overall",
        "parts",
        "dimensions",
        "geometry",
        "missing",
        "extras",
        "details",
        "student_model",
        "reference_model",
    }

    assert set(result.keys()) == expected_keys