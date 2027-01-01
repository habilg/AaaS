import uvicorn

from service.app import create_app

if __name__ == "__main__":
    # 127.0.0.1 means: only this computer can connect. There are no access keys yet.
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
