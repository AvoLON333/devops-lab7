import importlib
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Тестовые параметры подключения
os.environ["DB_ADDR"] = "localhost"
os.environ["DB_USER"] = "test"
os.environ["DB_PASSWORD"] = "test"
os.environ["DB_NAME"] = "test"

from user_backend.__main__ import app
from user_backend.models.base import Base
from user_backend.models.user import User

user_module = importlib.import_module("user_backend.routers.user")


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    class TestDatabase:
        def __init__(self):
            self.session = TestingSessionLocal()

        def __enter__(self):
            return self.session

        def __exit__(self, exc_type, exc_value, traceback):
            if exc_type:
                self.session.rollback()
            else:
                self.session.commit()
            self.session.close()
            return False

    monkeypatch.setattr(user_module, "Database", TestDatabase)

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


def create_test_user(client):
    response = client.post(
        "/api/v1/users/",
        json={"name": "Ivan Ivanov", "age": 20, "male": True},
    )
    assert response.status_code == 201
    return response.json()


def test_get_existed_user(client):
    """Получение существующего пользователя."""
    user_id = create_test_user(client)

    response = client.get(f"/api/v1/users/{user_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": user_id,
        "name": "Ivan Ivanov",
        "age": 20,
        "male": True,
    }


def test_get_unexisted_user(client):
    """Получение несуществующего пользователя."""
    response = client.get("/api/v1/users/9999")

    assert response.status_code == 202
    assert response.json() == {"detail": "User not found"}


def test_create_user_with_valid_data(client):
    """Создание пользователя с корректными данными."""
    new_user = {
        "name": "Alex Smith",
        "age": 25,
        "male": True,
    }

    response = client.post("/api/v1/users/", json=new_user)

    assert response.status_code == 201
    assert isinstance(response.json(), int)

    user_id = response.json()
    get_response = client.get(f"/api/v1/users/{user_id}")

    assert get_response.status_code == 200
    assert get_response.json()["name"] == new_user["name"]


def test_create_user_with_invalid_age(client):
    """Проверка отклонения пользователя с некорректным возрастом."""
    new_user = {
        "name": "Alex Smith",
        "age": "not-a-number",
        "male": True,
    }

    response = client.post("/api/v1/users/", json=new_user)

    assert response.status_code == 422


def test_update_user(client):
    """Изменение данных пользователя."""
    user_id = create_test_user(client)

    updated_user = {
        "name": "Petr Petrov",
        "age": 30,
        "male": False,
    }

    response = client.put(
        f"/api/v1/users/{user_id}",
        json=updated_user,
    )

    assert response.status_code == 204

    get_response = client.get(f"/api/v1/users/{user_id}")

    assert get_response.status_code == 200
    assert get_response.json()["name"] == updated_user["name"]
    assert get_response.json()["age"] == updated_user["age"]
    assert get_response.json()["male"] == updated_user["male"]


def test_delete_user(client):
    """Удаление пользователя."""
    user_id = create_test_user(client)

    response = client.delete(
        "/api/v1/users",
        params={"user_id": user_id},
    )

    assert response.status_code == 204

    get_response = client.get(f"/api/v1/users/{user_id}")

    assert get_response.status_code == 404
