FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install torch==2.9.1+cpu --index-url https://download.pytorch.org/whl/cpu
RUN pip install -r requirements.txt

COPY . .

RUN apt-get update && apt-get install -y git git-lfs
RUN git lfs install && git clone https://huggingface.co/seara/rubert-tiny2-russian-sentiment

RUN optimum-cli export onnx -m seara/rubert-tiny2-russian-sentiment --library transformers onnx_model/

CMD ["python", "main.py"]
