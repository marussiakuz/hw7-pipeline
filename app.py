from flask import Flask, jsonify, request
import os
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__)
VERSION = os.environ.get("MODEL_VERSION", "v1.0.0")
N_ESTIMATORS = 200 if VERSION == "v1.1.0" else 100


def train_model():
    try:
        iris = load_iris()
        X, y = iris.data, iris.target
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        model = RandomForestClassifier(n_estimators=N_ESTIMATORS, random_state=42)
        model.fit(X_train, y_train)
        accuracy = accuracy_score(y_test, model.predict(X_test))
        logger.info(f"Модель версии {VERSION} обучена. Точность: {accuracy:.2f}")
        return model
    except Exception as e:
        logger.error(f"Ошибка обучения модели: {e}")
        raise


model = train_model()
iris_data = load_iris()


@app.route("/health")
def health():
    return jsonify({"status": "ok", "version": VERSION})


@app.route("/predict", methods=["POST"])
def predict():
    try:
        data = request.get_json()
        if not data or "x" not in data:
            return jsonify({"error": "Отсутствует поле 'x' в теле запроса"}), 400

        x = np.array(data["x"])
        if x.shape[-1] != 4:
            return jsonify({"error": "Входные данные должны содержать 4 признака"}), 400
        if x.ndim == 1:
            x = x.reshape(1, -1)

        prediction = model.predict(x)
        class_name = iris_data.target_names[int(prediction[0])]
        return jsonify({
            "prediction": int(prediction[0]),
            "class": class_name,
            "version": VERSION,
        })
    except ValueError as e:
        return jsonify({"error": f"Неверный формат данных: {str(e)}"}), 400
    except Exception as e:
        logger.error(f"Ошибка предсказания: {e}")
        return jsonify({"error": "Внутренняя ошибка сервера"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
