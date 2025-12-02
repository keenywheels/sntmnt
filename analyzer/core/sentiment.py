import asyncio
import logging
import threading
from typing import List, Tuple

from transformers import AutoTokenizer, pipeline
from optimum.onnxruntime import ORTModelForSequenceClassification
from config import settings

logger = logging.getLogger(__name__)

class SentimentAnalyzer:
    def __init__(self, model_name: str = settings.MODEL_NAME_OR_PATH, batch_size: int = 16, batch_delay_ms: int = 3):
        """
        Инициализация пайплайна для анализа тональности
        """
        logger.info(f"Инициализация модели: {model_name}")
        try:
            model = ORTModelForSequenceClassification.from_pretrained("./onnx_model/")
            tokenizer = AutoTokenizer.from_pretrained("./rubert-tiny2-russian-sentiment")
            self.pipe = pipeline(
                task="sentiment-analysis",
                model=model,
                tokenizer=tokenizer,
                top_k=None
            )
            logger.info("Модель успешно загружена")
        except Exception as e:
            logger.error(f"Ошибка загрузки модели: {e}")
            raise

        self.batch_size = batch_size
        self.batch_delay = batch_delay_ms / 1000
        # Очередь батчирования
        self.queue: List[Tuple[str, asyncio.Future]] = []
        self.queue_lock = threading.Lock()
        self.batch_thread = threading.Thread(target=self._batch_worker, daemon=True)
        self.batch_thread.start()


    async def get_sentiment(self, text: str) -> int:
        if not text or not text.strip():
            return 0

        loop = asyncio.get_event_loop()
        fut = loop.create_future()

        with self.queue_lock:
            self.queue.append((text, fut))

        return await fut


    def _batch_worker(self):
        import time

        while True:
            time.sleep(self.batch_delay)

            with self.queue_lock:
                if not self.queue:
                    continue

                batch = self.queue[: self.batch_size]
                self.queue = self.queue[self.batch_size:]

            texts, futures = zip(*batch)

            try:
                results = self._infer_batch([*texts])
                for fut, score in zip(futures, results):
                    fut.get_loop().call_soon_threadsafe(fut.set_result, score)
            except Exception as e:
                logger.error(f"Batch infer error: {e}")
                for fut in futures:
                    fut.get_loop().call_soon_threadsafe(fut.set_result, 0)


    def _infer_batch(self, texts: List[str]) -> List[int]:
        try:
            pipe_result = self.pipe(texts, batch_size=8)
            logger.debug(f"Проанализирован текст: '{texts[:50]}...'")
            scores = []
            for i in range(len(texts)):
                score = self._convert_to_score(pipe_result[i])
                scores.append(score)
            return scores
        except Exception as e:
            logger.error(f"Ошибка анализа текста: {e}")
            return 0

    
    def _convert_to_score(self, result: list) -> int:
        """
        Конвертация результата в число по формуле:
        negative_score * (-100) + positive_score * 100
        """
        try:
            scores_dict = {item['label']: item['score'] for item in result}
            
            negative_score = scores_dict.get('negative', 0)
            positive_score = scores_dict.get('positive', 0)
            
            final_score = negative_score * (-100) + positive_score * 100
            
            return round(final_score)
        except Exception as e:
            logger.error(f"Ошибка конвертации результата: {e}")
            return 0