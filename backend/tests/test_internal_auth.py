def test_users_upsert_requires_internal_token(client) -> None:
    response = client.post("/v1/users/upsert", json={"telegram_id": 1})
    assert response.status_code == 401


def test_uploads_face_requires_internal_token(client) -> None:
    response = client.post("/v1/uploads/face", data={"user_id": 1, "source": "photo"})
    assert response.status_code == 401


def test_generations_create_requires_internal_token(client) -> None:
    response = client.post(
        "/v1/generations",
        json={"user_id": 1, "face_upload_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert response.status_code == 401
