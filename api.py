# -*- coding: utf-8 -*-
"""FastAPI 接口层。"""
import sys
sys.stdout.reconfigure(encoding="utf-8")

from fastapi import FastAPI
from pydantic import BaseModel

from orchestrator import analyze
from mock_db import SCHEMA_DOC

app = FastAPI(title="Multi-Agent 数据分析助手")


class QuestionReq(BaseModel):
    question: str


@app.post("/analyze")
def analyze_q(req: QuestionReq):
    return analyze(req.question)


@app.get("/schema")
def schema():
    return {"schema": SCHEMA_DOC}


@app.get("/health")
def health():
    return {"status": "ok"}
