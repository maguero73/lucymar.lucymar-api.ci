#!/bin/bash

# Iniciar FastAPI en modo local, accesible desde la red Wi-Fi
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
