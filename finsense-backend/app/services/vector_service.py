"""
Local vector generation service using BGE (BAAI General Embedding) models.
Optimized for Chinese with English support, completely free and runs locally.
"""

import hashlib
import logging
import os
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

# Try to import FlagEmbedding, fall back to error if not available
try:
    from FlagEmbedding import FlagModel
    BGE_AVAILABLE = True
except ImportError:
    BGE_AVAILABLE = False
    logger.warning("FlagEmbedding not installed. Please run: pip install FlagEmbedding")


class VectorService:
    """
    Service for generating text embeddings using local BGE models.
    Optimized for Chinese text with excellent English support.
    """

    def __init__(
        self,
        model_name: str = "BAAI/bge-base-zh-v1.5",
        device: Optional[str] = None,
        use_fp16: bool = True,
        normalize_embeddings: bool = True,
    ):
        """
        Initialize the local vector service with BGE model.

        Args:
            model_name: BGE model name. Options:
                - "BAAI/bge-base-zh-v1.5" (推荐): 768维，平衡性能和效率
                - "BAAI/bge-large-zh-v1.5": 1024维，效果最好但较慢
                - "BAAI/bge-small-zh-v1.5": 512维，速度最快
            device: Device to run on ('cuda', 'cpu', or None for auto)
            use_fp16: Use half precision (faster, less memory)
            normalize_embeddings: Normalize embeddings for better similarity computation
        """
        if not BGE_AVAILABLE:
            raise VectorServiceError(
                "FlagEmbedding not installed. Run: pip install FlagEmbedding"
            )

        try:
            logger.info(f"Initializing local VectorService with model: {model_name}")
            
            # 初始化 BGE 模型
            self.model = FlagModel(
                model_name,
                query_instruction_for_retrieval="为这个句子生成表示以用于检索相关文章：",
                use_fp16=use_fp16,  # 使用半精度加速
            )
            
            self.model_name = model_name
            self.normalize_embeddings = normalize_embeddings
            self.use_fp16 = use_fp16
            
            # 确定embedding维度
            if "large" in model_name:
                self.embedding_dimension = 1024
            elif "small" in model_name:
                self.embedding_dimension = 512
            else:  # base
                self.embedding_dimension = 768
            
            # 缓存
            self._embedding_cache: Dict[str, List[float]] = {}
            
            logger.info(
                f"✓ Local VectorService initialized successfully\n"
                f"  Model: {model_name}\n"
                f"  Dimension: {self.embedding_dimension}\n"
                f"  FP16: {use_fp16}\n"
                f"  Device: {getattr(self.model, 'device', 'auto')}\n"
                f"  🆓 Running locally - NO API costs!"
            )
            
        except Exception as e:
            logger.error(f"Failed to initialize local vector service: {e}")
            raise VectorServiceError(f"Failed to initialize vector service: {e}")

    def _get_cache_key(self, text: str) -> str:
        """Generate a cache key for the given text."""
        return hashlib.md5(text.encode("utf-8")).hexdigest()

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text locally.

        Args:
            text: Text to generate embedding for

        Returns:
            List of floats representing the embedding vector

        Raises:
            VectorServiceError: If embedding generation fails
        """
        if not text or not text.strip():
            logger.warning("Empty text provided, returning zero vector")
            return [0.0] * self.embedding_dimension

        # Check cache first
        cache_key = self._get_cache_key(text)
        if cache_key in self._embedding_cache:
            logger.debug("Using cached embedding")
            return self._embedding_cache[cache_key]

        try:
            # Clean text
            cleaned_text = self._clean_text(text)
            
            # Generate embedding locally (no API calls!)
            embedding = self.model.encode(cleaned_text)
            
            # Normalize if required
            if self.normalize_embeddings:
                embedding = embedding / np.linalg.norm(embedding)
            
            # Convert to list
            embedding_list = embedding.tolist()

            # Cache the result
            self._embedding_cache[cache_key] = embedding_list

            logger.debug(f"Generated local embedding for text of length {len(text)}")
            return embedding_list

        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise VectorServiceError(f"Failed to generate embedding: {e}")

    def generate_embeddings_batch(
        self, texts: List[str], batch_size: int = 256
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.
        Optimized for high throughput with local processing.

        Args:
            texts: List of texts to generate embeddings for
            batch_size: Number of texts to process in each batch (优化：从128增加到256)

        Returns:
            List of embedding vectors

        Raises:
            VectorServiceError: If batch embedding generation fails
        """
        if not texts:
            return []

        try:
            embeddings = []
            
            # 分批处理以提高效率
            for i in range(0, len(texts), batch_size):
                batch = texts[i : i + batch_size]
                
                # 检查缓存
                batch_embeddings = []
                uncached_texts = []
                uncached_indices = []
                
                for j, text in enumerate(batch):
                    if not text or not text.strip():
                        batch_embeddings.append([0.0] * self.embedding_dimension)
                        continue
                    
                    cache_key = self._get_cache_key(text)
                    if cache_key in self._embedding_cache:
                        batch_embeddings.append(self._embedding_cache[cache_key])
                    else:
                        cleaned_text = self._clean_text(text)
                        if len(cleaned_text) > 0:
                            uncached_texts.append(cleaned_text)
                            uncached_indices.append(j)
                            batch_embeddings.append(None)  # Placeholder
                        else:
                            batch_embeddings.append([0.0] * self.embedding_dimension)
                
                # 批量生成未缓存的embedding（本地处理，非常快！）
                if uncached_texts:
                    batch_vectors = self.model.encode(
                        uncached_texts,
                        batch_size=len(uncached_texts)  # 一次性处理
                    )
                    
                    # Normalize if required
                    if self.normalize_embeddings:
                        norms = np.linalg.norm(batch_vectors, axis=1, keepdims=True)
                        batch_vectors = batch_vectors / norms
                    
                    # 填充结果并缓存
                    for idx, vector in enumerate(batch_vectors):
                        original_idx = uncached_indices[idx]
                        embedding_list = vector.tolist()
                        batch_embeddings[original_idx] = embedding_list
                        
                        # Cache
                        cache_key = self._get_cache_key(batch[original_idx])
                        self._embedding_cache[cache_key] = embedding_list
                
                embeddings.extend(batch_embeddings)
                
                if len(texts) > 100:  # 只在大批量时显示进度
                    logger.info(
                        f"Local embedding progress: {min(i + batch_size, len(texts))}/{len(texts)}"
                    )
            
            logger.info(f"✓ Generated {len(embeddings)} embeddings locally (no API costs)")
            return embeddings

        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            raise VectorServiceError(f"Failed to generate batch embeddings: {e}")

    def _clean_text(self, text: str) -> str:
        """
        Clean and prepare text for embedding generation.

        Args:
            text: Raw text to clean

        Returns:
            Cleaned text
        """
        if not text:
            return ""

        # Remove excessive whitespace
        cleaned = " ".join(text.split())

        # 本地模型可以处理更长的文本，但为了效率设定合理上限
        max_chars = 5000  # BGE可以处理更长文本
        if len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars]
            logger.debug(f"Text truncated to {max_chars} characters")

        return cleaned

    def calculate_similarity(
        self, embedding1: List[float], embedding2: List[float]
    ) -> float:
        """
        Calculate cosine similarity between two embeddings.

        Args:
            embedding1: First embedding vector
            embedding2: Second embedding vector

        Returns:
            Cosine similarity score between -1 and 1
        """
        try:
            vec1 = np.array(embedding1)
            vec2 = np.array(embedding2)

            dot_product = np.dot(vec1, vec2)
            norm1 = np.linalg.norm(vec1)
            norm2 = np.linalg.norm(vec2)

            if norm1 == 0 or norm2 == 0:
                return 0.0

            similarity = dot_product / (norm1 * norm2)
            return float(similarity)

        except Exception as e:
            logger.error(f"Failed to calculate similarity: {e}")
            return 0.0

    def find_most_similar(
        self,
        query_embedding: List[float],
        candidate_embeddings: List[List[float]],
        top_k: int = 5,
    ) -> List[tuple]:
        """
        Find the most similar embeddings to a query embedding.

        Args:
            query_embedding: Query embedding vector
            candidate_embeddings: List of candidate embedding vectors
            top_k: Number of top results to return

        Returns:
            List of tuples (index, similarity_score) sorted by similarity
        """
        try:
            similarities = []

            for i, candidate in enumerate(candidate_embeddings):
                similarity = self.calculate_similarity(query_embedding, candidate)
                similarities.append((i, similarity))

            similarities.sort(key=lambda x: x[1], reverse=True)
            return similarities[:top_k]

        except Exception as e:
            logger.error(f"Failed to find most similar embeddings: {e}")
            return []

    def get_embedding_dimension(self) -> int:
        """Get the dimension of embeddings produced by this service."""
        return self.embedding_dimension

    def clear_cache(self):
        """Clear the embedding cache."""
        self._embedding_cache.clear()
        logger.info("Cleared embedding cache")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get statistics about the embedding cache."""
        return {
            "cache_size": len(self._embedding_cache),
            "model": self.model_name,
            "embedding_dimension": self.embedding_dimension,
            "use_fp16": self.use_fp16,
            "local_processing": True,
        }


class VectorServiceError(Exception):
    """Exception raised for vector service operations."""
    pass


def create_vector_service(
    model_name: str = "BAAI/bge-base-zh-v1.5",
    device: Optional[str] = None,
    use_fp16: bool = True,
) -> VectorService:
    """
    Create a local vector service instance.

    Args:
        model_name: BGE model to use (default: base model, 768-dim)
        device: Device to run on (None=auto, 'cuda', 'cpu')
        use_fp16: Use half precision for speed

    Returns:
        VectorService instance
    """
    return VectorService(
        model_name=model_name,
        device=device,
        use_fp16=use_fp16,
        normalize_embeddings=True,
    )
