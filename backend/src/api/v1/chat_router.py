from fastapi import APIRouter,Depends

chat_router = APIRouter(prefix='/ai',tags=['AI-Chat'])

@chat_router.get('/assistant')
async def chat_assistant(prompt:str):
    return {
        "success":True,
        "message":"response give successfully...",
        "data":"hello"
    }