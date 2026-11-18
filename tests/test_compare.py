import pytest

# Импортируем функции, которые будем тестировать
from compare import err, sim, vec_error, compare


# ============================================================
# ТЕСТЫ ФУНКЦИИ err()
# ============================================================

def test_err_equal_values():
    # Если значения одинаковые, ошибка должна быть равна 0%
    assert err(10, 10) == 0


def test_err_difference():
    # Эталон равен 100, а значение ученика — 110
    # Отклонение составляет 10%
    assert err(100, 110) == pytest.approx(10)


def test_err_student_value_smaller():
    # Проверяем отклонение, если значение ученика меньше эталона
    # abs() должен обеспечить положительный результат
    assert err(100, 90) == pytest.approx(10)


def test_err_zero_reference():
    # Проверяем, что деление на ноль не вызывает исключение
    # В функции используется минимальный знаменатель 1e-9
    result = err(0, 5)

    # Результат должен быть конечным числом
    assert result > 0


def test_err_both_values_zero():
    # Если оба значения равны нулю, ошибка должна быть равна 0%
    assert err(0, 0) == 0


# ============================================================
# ТЕСТЫ ФУНКЦИИ sim()
# ============================================================

def test_sim_no_error():
    # При нулевой ошибке оценка должна составлять 100%
    assert sim(0, 10) == 100


def test_sim_half_tolerance():
    # Ошибка составляет половину допустимого отклонения
    # Оценка должна составлять 50%
    assert sim(5, 10) == pytest.approx(50)


def test_sim_error_equals_tolerance():
    # Если ошибка равна допустимому отклонению,
    # оценка должна составлять 0%
    assert sim(10, 10) == pytest.approx(0)


def test_sim_error_exceeds_tolerance():
    # При превышении допустимой ошибки
    # оценка не должна опускаться ниже нуля
    assert sim(20, 10) == 0


def test_sim_negative_error():
    # Отрицательная ошибка математически не имеет смысла,
    # но функция ограничивает итоговую оценку сверху
    assert sim(-5, 10) == 100


def test_sim_zero_tolerance_zero_error():
    # Если допустимое отклонение равно нулю
    # и ошибки нет, оценка должна быть 100%
    assert sim(0, 0) == 100


def test_sim_zero_tolerance_nonzero_error():
    # Если допустимое отклонение равно нулю,
    # а ошибка ненулевая, оценка должна быть 0%
    assert sim(1, 0) == 0


def test_sim_negative_tolerance():
    # Отрицательный допуск обрабатывается так же,
    # как нулевой допуск
    assert sim(0, -5) == 100
    assert sim(1, -5) == 0


# ============================================================
# ТЕСТЫ ФУНКЦИИ vec_error()
# ============================================================

def test_vec_error_equal_dimensions():
    # Если все размеры совпадают, средняя ошибка равна нулю
    reference = [10, 20, 30]
    student = [10, 20, 30]

    assert vec_error(reference, student) == 0


def test_vec_error_calculates_average():
    # Ошибки по осям:
    # X: 10%, Y: 0%, Z: 10%
    # Средняя ошибка: (10 + 0 + 10) / 3
    reference = [100, 100, 100]
    student = [110, 100, 110]

    result = vec_error(reference, student)

    assert result == pytest.approx(20 / 3)


def test_vec_error_different_sizes():
    # Проверяем случай, когда размеры ученика меньше эталона
    reference = [100, 100, 100]
    student = [90, 90, 90]

    assert vec_error(reference, student) == pytest.approx(10)


# ============================================================
# ТЕСТЫ ФУНКЦИИ compare()
# ============================================================

@pytest.fixture
def reference_model():
    # Создаём характеристики эталонной модели
    return {
        "dimensions": [10.0, 20.0, 30.0],
        "volume": 100.0,
        "surface": 200.0,
    }


@pytest.fixture
def identical_student_model():
    # Создаём модель ученика, полностью совпадающую с эталоном
    return {
        "dimensions": [10.0, 20.0, 30.0],
        "volume": 100.0,
        "surface": 200.0,
    }


def test_compare_identical_models(
    reference_model,
    identical_student_model
):
    # Сравниваем две одинаковые модели
    result = compare(
        reference_model,
        identical_student_model,
        tol_dim=5,
        tol_geo=12
    )

    # Проверяем, что ошибки равны нулю
    assert result["dimensions_error"] == 0
    assert result["volume_error"] == 0
    assert result["surface_error"] == 0
    assert result["shape_error"] == 0

    # Совпадающие модели должны получить максимальные оценки
    assert result["dimensions_score"] == 100
    assert result["volume_score"] == 100
    assert result["surface_score"] == 100
    assert result["shape_score"] == 100


def test_compare_dimensions_difference(reference_model):
    # Модель ученика отличается по всем трём размерам
    student = {
        "dimensions": [11.0, 22.0, 33.0],
        "volume": 100.0,
        "surface": 200.0,
    }

    result = compare(
        reference_model,
        student,
        tol_dim=10,
        tol_geo=12
    )

    # Каждый размер увеличен на 10%
    assert result["dimensions_error"] == pytest.approx(10)

    # Допуск равен 10%, поэтому оценка составляет 0
    assert result["dimensions_score"] == pytest.approx(0)


def test_compare_volume_difference(reference_model):
    # Размеры и площадь совпадают, но объём отличается
    student = {
        "dimensions": [10.0, 20.0, 30.0],
        "volume": 110.0,
        "surface": 200.0,
    }

    result = compare(
        reference_model,
        student,
        tol_dim=5,
        tol_geo=20
    )

    # Объём увеличился на 10%
    assert result["volume_error"] == pytest.approx(10)

    # Ошибка составляет половину геометрического допуска
    assert result["volume_score"] == pytest.approx(50)


def test_compare_surface_difference(reference_model):
    # Проверяем отклонение площади поверхности
    student = {
        "dimensions": [10.0, 20.0, 30.0],
        "volume": 100.0,
        "surface": 220.0,
    }

    result = compare(
        reference_model,
        student,
        tol_dim=5,
        tol_geo=20
    )

    # Площадь поверхности увеличилась на 10%
    assert result["surface_error"] == pytest.approx(10)
    assert result["surface_score"] == pytest.approx(50)


def test_compare_shape_score(reference_model):
    # Ошибка объёма составляет 10%,
    # а ошибка площади поверхности — 20%
    student = {
        "dimensions": [10.0, 20.0, 30.0],
        "volume": 110.0,
        "surface": 240.0,
    }

    result = compare(
        reference_model,
        student,
        tol_dim=5,
        tol_geo=20
    )

    # Оценка объёма: 50 баллов
    # Оценка поверхности: 0 баллов
    # Итоговая оценка геометрии: (50 + 0) / 2 = 25
    assert result["volume_score"] == pytest.approx(50)
    assert result["surface_score"] == pytest.approx(0)
    assert result["shape_score"] == pytest.approx(25)

    # Средняя процентная ошибка геометрии:
    # (10 + 20) / 2 = 15%
    assert result["shape_error"] == pytest.approx(15)


def test_compare_dimensions_difference_and_correction(
    reference_model
):
    # Проверяем разницу между размерами и необходимые поправки
    student = {
        "dimensions": [12.0, 18.0, 35.0],
        "volume": 100.0,
        "surface": 200.0,
    }

    result = compare(
        reference_model,
        student,
        tol_dim=10,
        tol_geo=12
    )

    # Разница = размер ученика - размер эталона
    assert result["dimensions_difference"] == [
        2.0, -2.0, 5.0
    ]

    # Поправка = размер эталона - размер ученика
    assert result["dimensions_correction"] == [
        -2.0, 2.0, -5.0
    ]


def test_compare_returns_all_expected_keys(
    reference_model,
    identical_student_model
):
    # Проверяем наличие всех полей, необходимых остальной программе
    result = compare(
        reference_model,
        identical_student_model,
        tol_dim=5,
        tol_geo=12
    )

    expected_keys = {
        "dimensions_error",
        "dimensions_score",
        "volume_error",
        "volume_score",
        "surface_error",
        "surface_score",
        "shape_error",
        "shape_score",
        "reference_dimensions",
        "student_dimensions",
        "dimensions_difference",
        "dimensions_correction",
    }

    assert set(result.keys()) == expected_keys