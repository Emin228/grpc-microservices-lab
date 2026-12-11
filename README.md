# gRPC Microservices — лабораторная №3

Учебный проект: Protocol Buffers, gRPC, FastAPI, локальное развёртывание и Docker Compose.

Подробный отчёт с результатами проверок и инструкциями: [3.md](3.md).

## Быстрый запуск в Docker

```powershell
cd microservices
docker compose up --build -d
```

- Главная страница: http://127.0.0.1:8000/
- Swagger: http://127.0.0.1:8000/docs
- API: http://127.0.0.1:8000/api/v1/recommendations?user_id=1

Остановка: `docker compose down`.

## Локально без Docker (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe generate.py
.\.venv\Scripts\python.exe -X utf8 protobuf_demo.py
.\.venv\Scripts\python.exe -m pytest -q test_grpc.py
.\.venv\Scripts\python.exe -X utf8 verify_local.py
```

`verify_local.py` запускает оба сервиса на свободных портах, выполняет проверки и останавливает их. Для длительного запуска следуйте командам в отчёте.

Основа: учебный [Colab-ноутбук](https://drive.google.com/file/d/1Jm3R78LdC6KRbwZVnBy9fzYP8_r6RchC/view?usp=sharing). Код адаптирован для Windows.
