"""Простой тест сервера"""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import uvicorn

app = FastAPI()

@app.get("/")
async def index():
    return HTMLResponse("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>KvadroView</title>
    <style>
        body { font-family: Arial; background: #1a1a2e; color: #ecf0f1; padding: 40px; }
        .container { max-width: 800px; margin: 0 auto; background: #16213e; padding: 30px; border-radius: 15px; }
        h1 { color: #667eea; }
        .btn { display: inline-block; padding: 15px 30px; background: #667eea; color: white; text-decoration: none; border-radius: 10px; margin: 10px 5px; }
        .btn:hover { background: #764ba2; }
    </style>
</head>
<body>
    <div class="container">
        <h1>KvadroView - Thermal Analysis</h1>
        <p>Сервер работает!</p>
        <a href="http://localhost:8001" class="btn">Go to Upload Page</a>
    </div>
</body>
</html>
    """)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)









