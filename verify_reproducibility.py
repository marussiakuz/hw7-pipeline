import numpy as np
import random
import hashlib
import json
from sklearn.datasets import load_iris
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score

SEED = 42
np.random.seed(SEED)
random.seed(SEED)

hyperparameters = {"n_estimators": 100, "random_state": SEED}
params_hash = hashlib.md5(
    json.dumps(hyperparameters, sort_keys=True).encode()
).hexdigest()
print(f"Seed: {SEED}")
print(f"Hyperparameters hash: {params_hash}")

iris = load_iris()
X_train, X_test, y_train, y_test = train_test_split(
    iris.data, iris.target, test_size=0.2, random_state=SEED
)
model = RandomForestClassifier(**hyperparameters)
model.fit(X_train, y_train)
accuracy = accuracy_score(y_test, model.predict(X_test))
print(f"Accuracy: {accuracy:.4f}")
assert accuracy >= 0.95, f"Accuracy degraded: {accuracy:.4f} < 0.95"
print("Pipeline is reproducible.")
