# Турагентство — заявка на тур (вариант 21)

[![CI/CD](https://github.com/anastasiaceluh/tour-agency/actions/workflows/pipeline.yml/badge.svg)](https://github.com/anastasiaceluh/tour-agency/actions/workflows/pipeline.yml)

## Запуск приложения

```bash
read -rsp "Пароль базы данных: " POSTGRES_PASSWORD
export POSTGRES_PASSWORD
docker compose up -d --build
```

## Документация API

http://localhost:8000/docs

## Проверка работоспособности

http://localhost:8000/health

## Остановка приложения

```bash
docker compose down
```