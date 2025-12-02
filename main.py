import uvicorn
from analyzer.app.api import app
from config import settings

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        workers=2,
        loop="uvloop",
        http="httptools",
        reload=False,
        access_log=False,
        log_level=settings.LOG_LEVEL.lower(),
    )
