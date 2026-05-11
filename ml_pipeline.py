import numpy as np
import pandas as pd
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
import logging
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_data():
    try:
        iris = load_iris()
        X, y = iris.data, iris.target
        logger.info(f"Данные загружены: {X.shape[0]} образцов, {X.shape[1]} признаков")
        return X, y
    except Exception as e:
        logger.error(f"Ошибка загрузки данных: {e}")
        raise


def train_model(X_train, y_train, hyperparameters):
    try:
        model = RandomForestClassifier(**hyperparameters)
        model.fit(X_train, y_train)
        logger.info(f"Модель обучена с параметрами: {hyperparameters}")
        return model
    except Exception as e:
        logger.error(f"Ошибка обучения модели: {e}")
        raise


def evaluate_model(model, X_test, y_test):
    try:
        y_pred = model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        logger.info(f"Точность модели: {accuracy:.2f}")
        return accuracy
    except Exception as e:
        logger.error(f"Ошибка оценки модели: {e}")
        raise


def run_pipeline():
    try:
        X, y = load_data()
        hyperparameters = {"n_estimators": 100, "random_state": 42}
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        model = train_model(X_train, y_train, hyperparameters)
        accuracy = evaluate_model(model, X_test, y_test)
        print(f"Точность accuracy: {accuracy:.2f}")
        return model, accuracy
    except Exception as e:
        logger.error(f"Критическая ошибка пайплайна: {e}")
        sys.exit(1)


if __name__ == "__main__":
    run_pipeline()
