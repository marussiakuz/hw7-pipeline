"""
A/B-тестирование ML-модели: RandomForestClassifier v1.0.0 vs v1.1.0

Цель: определить, улучшает ли увеличение n_estimators (100 → 200)
качество предсказаний на реальном трафике.
"""

import numpy as np
from scipy import stats
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score

# ─── Параметры эксперимента ───────────────────────────────────────────────────

EXPERIMENT_NAME = "rf-n-estimators-100-vs-200"
VERSION_A = "v1.0.0"   # Контрольная группа (stable): n_estimators=100
VERSION_B = "v1.1.0"   # Экспериментальная группа (canary): n_estimators=200

# Статистические параметры
ALPHA = 0.05          # Уровень значимости (вероятность ошибки I рода)
POWER = 0.80          # Мощность теста (1 - вероятность ошибки II рода)
MIN_EFFECT = 0.02     # Минимальный детектируемый эффект (2% улучшение accuracy)
TRAFFIC_SPLIT = 0.10  # Доля трафика на canary-версию (10%)


# ─── Расчёт минимального размера выборки ─────────────────────────────────────

def calculate_sample_size(baseline_rate: float, min_effect: float,
                           alpha: float, power: float) -> int:
    """
    Формула Эвана Миллера для двухвыборочного z-теста пропорций.
    Возвращает размер каждой из двух групп.
    """
    z_alpha = stats.norm.ppf(1 - alpha / 2)   # двусторонний тест
    z_beta = stats.norm.ppf(power)

    p1 = baseline_rate
    p2 = baseline_rate + min_effect
    p_avg = (p1 + p2) / 2

    n = (z_alpha * np.sqrt(2 * p_avg * (1 - p_avg)) +
         z_beta * np.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return int(np.ceil(n))


# ─── Симуляция эксперимента ───────────────────────────────────────────────────

def simulate_ab_test(n_samples: int = 1000, seed: int = 42):
    """Симулирует результаты A/B-теста на синтетических данных."""
    np.random.seed(seed)

    iris = load_iris()
    X, y = iris.data, iris.target

    # Обучение двух версий модели
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.3, random_state=seed
    )
    model_a = RandomForestClassifier(n_estimators=100, random_state=seed)
    model_b = RandomForestClassifier(n_estimators=200, random_state=seed)
    model_a.fit(X_train, y_train)
    model_b.fit(X_train, y_train)

    # Генерация трафика: случайные образцы из тестовой выборки
    indices = np.random.choice(len(X_test), size=n_samples, replace=True)

    results_a, results_b = [], []
    for i, idx in enumerate(indices):
        x = X_test[idx].reshape(1, -1)
        true_label = y_test[idx]

        # 90% запросов → версия A, 10% → версия B
        if np.random.random() > TRAFFIC_SPLIT:
            pred = model_a.predict(x)[0]
            results_a.append(int(pred == true_label))
        else:
            pred = model_b.predict(x)[0]
            results_b.append(int(pred == true_label))

    return np.array(results_a), np.array(results_b)


# ─── Статистический анализ результатов ───────────────────────────────────────

def analyze_results(results_a: np.ndarray, results_b: np.ndarray):
    """Проверяет гипотезу о различии accuracy двух версий."""
    acc_a = results_a.mean()
    acc_b = results_b.mean()

    # Двусторонний тест для разницы двух пропорций
    n_a, n_b = len(results_a), len(results_b)
    p_pool = (results_a.sum() + results_b.sum()) / (n_a + n_b)
    se = np.sqrt(p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b))

    if se == 0:
        z_stat, p_value = 0.0, 1.0
    else:
        z_stat = (acc_b - acc_a) / se
        p_value = 2 * (1 - stats.norm.cdf(abs(z_stat)))

    return {
        "version_a": VERSION_A,
        "version_b": VERSION_B,
        "n_a": n_a,
        "n_b": n_b,
        "accuracy_a": round(acc_a, 4),
        "accuracy_b": round(acc_b, 4),
        "delta": round(acc_b - acc_a, 4),
        "z_statistic": round(z_stat, 4),
        "p_value": round(p_value, 4),
        "alpha": ALPHA,
        "significant": p_value < ALPHA,
        "decision": "Promote v1.1.0" if (p_value < ALPHA and acc_b > acc_a)
                    else ("Rollback to v1.0.0" if (p_value < ALPHA and acc_b < acc_a)
                          else "No significant difference — keep canary"),
    }


# ─── Точки принятия решения ───────────────────────────────────────────────────

DECISION_GATES = [
    {
        "day": 1,
        "canary_share": 0.10,
        "min_requests_per_version": 100,
        "description": "Начальный запуск canary",
    },
    {
        "day": 3,
        "canary_share": 0.50,
        "min_requests_per_version": 500,
        "description": "Расширение canary до 50%",
    },
    {
        "day": 7,
        "canary_share": 1.00,
        "min_requests_per_version": 1000,
        "description": "Полное переключение на v1.1.0",
    },
]


# ─── Запуск ───────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    baseline_accuracy = 0.95
    n_required = calculate_sample_size(baseline_accuracy, MIN_EFFECT, ALPHA, POWER)
    print("=" * 60)
    print(f"Эксперимент: {EXPERIMENT_NAME}")
    print(f"Контрольная группа: {VERSION_A} (n_estimators=100)")
    print(f"Тестовая группа:    {VERSION_B} (n_estimators=200)")
    print("=" * 60)
    print(f"\nПараметры теста:")
    print(f"  Уровень значимости α    = {ALPHA}")
    print(f"  Мощность теста          = {POWER}")
    print(f"  Минимальный эффект      = {MIN_EFFECT} (+2% accuracy)")
    print(f"  Базовая точность        = {baseline_accuracy}")
    print(f"  Необходимая выборка     = {n_required} запросов на версию")
    print(f"  Доля canary-трафика     = {int(TRAFFIC_SPLIT * 100)}%")
    print(f"  Минимум общих запросов  = {n_required // TRAFFIC_SPLIT:.0f}")

    print("\nПлан этапов:")
    for gate in DECISION_GATES:
        print(f"  День {gate['day']:>2}: {int(gate['canary_share']*100):>3}% canary — "
              f"{gate['description']} "
              f"(мин. {gate['min_requests_per_version']} запросов/версию)")

    print("\nСимуляция A/B-теста...")
    results_a, results_b = simulate_ab_test(n_samples=2000)
    analysis = analyze_results(results_a, results_b)

    print("\nРезультаты:")
    for key, val in analysis.items():
        print(f"  {key:<30} = {val}")

    print("\nВывод:")
    if analysis["significant"]:
        print(f"  Разница статистически значима (p={analysis['p_value']} < α={ALPHA})")
        print(f"  Рекомендация: {analysis['decision']}")
    else:
        print(f"  Разница НЕ значима (p={analysis['p_value']} >= α={ALPHA})")
        print("  Рекомендация: продолжить сбор данных или оставить v1.0.0")
