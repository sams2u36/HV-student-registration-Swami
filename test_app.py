import pytest
from app import app, mongo
from bson.objectid import ObjectId
from unittest.mock import patch, MagicMock

@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["MONGO_URI"] = "mongodb+srv://sams2u36_db_user:xmbvNOwoYZGEAtrU@swamitravelmemory.r2tgrmi.mongodb.net/student_test_db?retryWrites=true&w=majority"  # test DB
    client = app.test_client()

    # Setup: clear and create test data
    with app.app_context():
        mongo.db.students.delete_many({})
        mongo.db.students.insert_one({
            "_id": ObjectId("66fddff25f4b5f6a0a123456"),
            "name": "Test Student",
            "email": "test@student.com",
            "course": "Flask"
        })
    yield client

    # Teardown: drop DB after test
    with app.app_context():
        mongo.cx.drop_database("test_student_db")


def test_home_page(client):
    """Test if home page loads correctly"""
    response = client.get('/')
    assert response.status_code == 200
    assert b"Test Student" in response.data


def test_add_student(client):
    """Test adding a new student"""
    data = {"name": "New User", "email": "new@user.com", "course": "Python"}
    response = client.post('/add', data=data, follow_redirects=True)
    assert response.status_code == 200
    assert b"New User" in response.data


def test_update_student(client):
    """Test updating a student"""
    student_id = "66fddff25f4b5f6a0a123456"
    data = {"name": "Updated Name", "email": "updated@student.com", "course": "Updated Course"}
    response = client.post(f'/update/{student_id}', data=data, follow_redirects=True)
    assert response.status_code == 200
    assert b"Updated Name" in response.data


def test_delete_student(client):
    """Test deleting a student"""
    # Add a temporary student
    with app.app_context():
        student_id = mongo.db.students.insert_one({
            "name": "Temp User",
            "email": "temp@user.com",
            "course": "Temp Course"
        }).inserted_id

    response = client.get(f'/delete/{student_id}', follow_redirects=True)
    assert response.status_code == 200
    assert b"Temp User" not in response.data

def test_health_ok(client):
    """Health returns 200 when MongoDB responds"""
    response = client.get('/health')
    assert response.status_code == 200
    assert response.get_json()["status"] == "healthy"


def test_health_db_down(client):
    """Health returns 503 when MongoDB is unreachable"""
    broken = MagicMock()
    broken.admin.command.side_effect = Exception("db down")
    with patch.object(mongo, "cx", broken):
        response = client.get('/health')
    assert response.status_code == 503
    assert response.get_json()["status"] == "unhealthy"


def test_unknown_route_returns_404(client):
    """Failure case: nonexistent route"""
    assert client.get('/does-not-exist').status_code == 404
