from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, computed_field
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException
from pathlib import Path as FilePath
from authentication import UserInDB, get_current_user, limiter, router as auth_router
from fastapi.exceptions import RequestValidationError
import time

app = FastAPI()
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.include_router(auth_router)


# ------------------------------------- Middleware ---------------------------------
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    print(f"{request.method} {request.url.path} - {process_time:.4f}s")
    return response

@app.exception_handler (StarletteHTTPException)
def custom_http_exception_handeler (request: Request , exc: StarletteHTTPException):
    return JSONResponse(
        status_code = exc.status_code , 
        content = {
            "success"     : False            , 
            "status_code" : exc.status_code  ,
            "error"       : exc.detail       ,
            "path"        : request.url.path ,
        },
    )

@app.exception_handler (RequestValidationError)
def validation_exception_handler (request: Request , exc: RequestValidationError) :
    clean_errors = [
        {
         "field"   : str(err["loc"][-1]), 
         "message" : err["msg"]
        }
        for err in exc.errors()
    ]
    return JSONResponse (
        status_code = 422 ,
        content = {
            "success"     : False              , 
            "status_code" : 422                ,
            "error"      : "Validation Error"  ,
            "details"     : clean_errors       ,
            "path"        : request.url.path
        },
    )

# 1. Task Models & In-Memory Storage
class TaskIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    priority: int = Field(default=1, ge=1, le=4)
    completed: bool = False


class TaskOut(TaskIn):
    id: int
    owner: str

    @computed_field
    @property
    def priority_label(self) -> str:
        labels = {1: "Low", 2: "Medium", 3: "High", 4: "Urgent"}
        return labels.get(self.priority, "Unknown")


class TaskListOut(BaseModel):
    owner: str
    total: int
    tasks: list[TaskOut]


class TaskUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=100)
    priority: int | None = Field(default=None, ge=1, le=4)
    completed: bool | None = None


tasks_db: dict[int, TaskOut] = {}
next_id = 1


# 2. Chained Dependency Guard (Auth + Existence + Ownership)
def task_exists(
    task_id: int = Path(ge=1),
    current_user: UserInDB = Depends(get_current_user),
) -> TaskOut:
    task = tasks_db.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task does not exist")
    if task.owner != current_user.username:
        raise HTTPException(status_code=403, detail="Not your task")
    return task


# 3. Home Route (Serves program.html)
@app.get("/")
def home():
    target = (FilePath(__file__).parent / "program.html").resolve()
    if not target.exists():
        raise HTTPException(status_code=404, detail="program.html not found")
    return FileResponse(target)


# 4. Protected Task Routes
@app.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(task: TaskIn, current_user: UserInDB = Depends(get_current_user)):
    global next_id
    new_task = TaskOut(id=next_id, owner=current_user.username, **task.model_dump())
    tasks_db[next_id] = new_task
    next_id += 1
    return new_task


@app.get("/tasks", response_model=TaskListOut)
def list_my_tasks(
    completed: bool | None = None,
    priority: int | None = Query(default=None, ge=1, le=4),
    q: str | None = None,
    sort_by_priority: bool = False,
    current_user: UserInDB = Depends(get_current_user),
):
    my_tasks = [t for t in tasks_db.values() if t.owner == current_user.username]

    if completed is not None:
        my_tasks = [t for t in my_tasks if t.completed == completed]
    if priority is not None:
        my_tasks = [t for t in my_tasks if t.priority == priority]
    if q:
        my_tasks = [t for t in my_tasks if q.lower() in t.name.lower()]
    if sort_by_priority:
        my_tasks.sort(key=lambda t: t.priority, reverse=True)

    return TaskListOut(owner=current_user.username, total=len(my_tasks), tasks=my_tasks)


@app.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task: TaskOut = Depends(task_exists)):
    return task


@app.put("/tasks/{task_id}", response_model=TaskOut)
def update_task(task: TaskIn, existing: TaskOut = Depends(task_exists)):
    updated_task = TaskOut(id=existing.id, owner=existing.owner, **task.model_dump())
    tasks_db[existing.id] = updated_task
    return updated_task


@app.patch("/tasks/{task_id}", response_model=TaskOut)
def patch_task(updates: TaskUpdate, existing: TaskOut = Depends(task_exists)):
    updated_data = existing.model_dump() | updates.model_dump(exclude_unset=True)
    updated_task = TaskOut(**updated_data)
    tasks_db[existing.id] = updated_task
    return updated_task


@app.delete("/tasks/{task_id}")
def delete_task(existing: TaskOut = Depends(task_exists)):
    tasks_db.pop(existing.id)
    return {"message": "Successfully deleted", "task": existing}
