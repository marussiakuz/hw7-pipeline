# HW7 — CI/CD Pipeline для ML-сервиса

Проект реализует полный CI/CD-конвейер для ML-модели (RandomForestClassifier на датасете Iris) с Canary-стратегией развёртывания.

## Статус пайплайнов

| CI/CD | Статус | Ссылка |
|-------|--------|--------|
| GitHub Actions (CI) | ✅ Passed | https://github.com/marussiakuz/hw7-pipeline/actions |
| GitHub Actions (Deploy) | ✅ Passed | https://github.com/marussiakuz/hw7-pipeline/actions |
| GitLab CI | ✅ Passed | https://gitlab.com/phystech-edu/hw7-pipeline/-/pipelines |

## Проверка работы сервиса

![health and predict endpoints](screenshots/health-predict.png))

```
{"status":"ok","version":"v1.0.0"}
{"class":"setosa","prediction":0,"version":"v1.0.0"}
```

## История запуска GitLab CI

**Первый запуск — ошибка `yaml invalid`**

Пайплайн упал с ошибкой:
```
.gitlab-ci.yml: could not find expected ':' while scanning a simple key at line 49 column 1
```
Причина: многострочный Python-код был встроен напрямую в `script:` через `python -c "..."`. YAML-парсер GitLab не может корректно разобрать код с переносами строк и без отступов внутри кавычек.

**Второй запуск — ошибка `stuck / pending`**

YAML исправила, но пайплайн завис в статусе `Pending (stuck)`. Причина: в группе `phystech-edu` были отключены и instance runners (shared runners GitLab.com), и в группе не было своих runners.

**Решение:** в настройках группы `phystech-edu` → Settings → CI/CD → Runners включила **"Allow projects and subgroups to use instance runners"**. После этого GitLab подключил бесплатные shared runners и пайплайн прошёл за 2:46 со статусом **Passed** (все 4 стадии: setup → test → reproducibility → build).

## Ссылка на блокнот

https://colab.research.google.com/drive/1sG3UjFEaDSe1ifWzjN32KJ1JzrJ21qq1?usp=sharing

## Структура проекта

```
.
├── app.py                              # Flask ML-сервис (/health, /predict)
├── ml_pipeline.py                      # Обучение модели с обработкой ошибок
├── requirements.txt                    # Зафиксированные зависимости
├── Dockerfile                          # Параметризованный образ (MODEL_VERSION)
├── docker-compose.blue.yml             # Blue env — stable v1.0.0 (порт 8001)
├── docker-compose.green.yml            # Green env — new v1.1.0 (порт 8002)
├── docker-compose.canary.yml           # Canary: nginx + stable + canary
├── switch_traffic.sh                   # Управление трафиком canary
├── nginx/
│   ├── nginx.conf                      # 90% stable / 10% canary
│   ├── nginx-50-50.conf                # 50% / 50%
│   └── nginx-rollback.conf             # 100% stable (rollback)
├── .gitlab-ci.yml                      # GitLab CI/CD pipeline
├── .github/workflows/
│   ├── ci.yml                          # GitHub Actions CI
│   └── deploy.yml                      # GitHub Actions Deploy
├── doc/architecture/decisions/
│   └── 0001-deployment-strategy.md     # ADR: обоснование Canary
└── ab_test_plan.py                     # Статистический план A/B-теста
```

## Стратегия развёртывания — Canary Deployment

Выбрана **Canary**-стратегия (см. [ADR-0001](doc/architecture/decisions/0001-deployment-strategy.md)).

Преимущества перед Blue-Green и Rolling:
- Ошибка затрагивает только 10% пользователей
- Параллельное сравнение метрик двух версий
- Быстрый rollback без повторной сборки

### Этапы переключения трафика

| Этап | Stable v1.0.0 | Canary v1.1.0 | Условие перехода |
|------|--------------|---------------|-----------------|
| День 1 | 90% | 10% | Error rate < 1% |
| День 3 | 50% | 50% | Error rate < 1%, latency ≤ 200ms |
| День 7 | 0% | 100% | Статзначимое улучшение accuracy |

## Запуск локально

### Требования
- Docker Desktop (включая docker compose)
- curl (для проверки эндпоинтов)

### 1. Canary-деплой (рекомендуется)

```bash
# Собрать и запустить все контейнеры
docker compose -f docker-compose.canary.yml up -d --build

# Проверить health обоих сервисов через балансировщик
curl http://localhost/health

# Отправить предсказание
curl -X POST http://localhost/predict \
  -H "Content-Type: application/json" \
  -d '{"x": [5.1, 3.5, 1.4, 0.2]}'

# Посмотреть распределение трафика (10 запросов → ~1 на canary)
for i in $(seq 1 10); do curl -s http://localhost/health | python3 -c \
  "import sys,json; d=json.load(sys.stdin); print(d['version'])"; done
```

### 2. Управление трафиком

```bash
./switch_traffic.sh canary-10    # 90/10 (начальный)
./switch_traffic.sh canary-50    # 50/50
./switch_traffic.sh promote      # 100% на v1.1.0
./switch_traffic.sh rollback     # откат на v1.0.0
./switch_traffic.sh status       # текущая конфигурация
```

### 3. Blue-Green (альтернатива)

```bash
# Запустить Blue (v1.0.0) на порту 8001
docker compose -f docker-compose.blue.yml up -d --build

# Запустить Green (v1.1.0) на порту 8002
docker compose -f docker-compose.green.yml up -d --build

# Проверить обе версии напрямую
curl http://localhost:8001/health   # {"status":"ok","version":"v1.0.0"}
curl http://localhost:8002/health   # {"status":"ok","version":"v1.1.0"}

# Переключить трафик — просто изменить порт балансировщика
```

### 4. Проверка эндпоинтов

```bash
# Health check
curl http://localhost/health
# Ожидаемый ответ:
# {"status": "ok", "version": "v1.1.0"}

# Предсказание класса ириса
curl -X POST http://localhost/predict \
  -H "Content-Type: application/json" \
  -d '{"x": [5.1, 3.5, 1.4, 0.2]}'
# Ожидаемый ответ:
# {"class": "setosa", "prediction": 0, "version": "v1.0.0"}
```

### 5. A/B-тестирование

```bash
pip install -r requirements.txt
python ab_test_plan.py
```

## CI/CD пайплайны

### GitLab CI (.gitlab-ci.yml)

Стадии: `setup → test → make-pipeline-reproducible → build-docker`

Ключевой шаг **make-pipeline-reproducible**:
- Фиксирует версии всех зависимостей
- Устанавливает и логирует random seed (42)
- Вычисляет хеш requirements.txt
- Проверяет детерминизм модели

### GitHub Actions

- **ci.yml** — запускается при каждом push, проверяет воспроизводимость
- **deploy.yml** — деплоит на main: строит образы v1.0.0 и v1.1.0, пушит в GHCR, запускает canary

### Секреты GitHub (Settings → Secrets)

| Секрет | Описание |
|--------|----------|
| `GITHUB_TOKEN` | Автоматически доступен (для GHCR) |
| `CLOUD_TOKEN` | Токен облачного провайдера для деплоя |
| `MODEL_VERSION` | Версия модели (переменная, не секрет) |

## Версии модели

| Версия | n_estimators | Изменения |
|--------|-------------|-----------|
| v1.0.0 | 100 | Базовая версия |
| v1.1.0 | 200 | Улучшенная версия (+обработка ошибок) |
