from fastapi import FastAPI

app = FastAPI()

from . import routes
from . import register
from . import login
from . import upload_clothes
from . import upload_person
from . import recommendations

# Initialize the application and include the routes
app.include_router(routes.router)