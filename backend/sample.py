from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class User(BaseModel):
    id: int
    name: str
    email: str

@app.post("/users")
def create_user(user: User):
    return user

@app.get("/users/{user_id}")
def get_user(user_id: int):
    return {"user_id": user_id}

@app.put("/users/{user_id}")
def update_user(user_id: int, user: User):
    return {"user_id": user_id, "user": user}

@app.delete("/users/{user_id}")
def delete_user(user_id: int):
    return {"user_id": user_id}
    