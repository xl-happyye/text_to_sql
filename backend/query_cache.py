"""
Query Cache Module
Supports Redis, Memcached, and in-memory fallback for caching natural language -> SQL results.
"""

import os
import hashlib
import json
import time
from abc import ABC, abstractmethod
from typing import Optional, Any, Dict


class CacheBackend(ABC):
    """Abstract cache backend"""
    
    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        pass
    
    @abstractmethod
    def set(self, key: str, value: Any, ttl: int = 300):
        pass
    
    @abstractmethod
    def delete(self, key: str):
        pass
    
    @abstractmethod
    def clear(self):
        pass


class InMemoryCache(CacheBackend):
    """Simple in-memory cache with TTL"""
    
    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}
    
    def get(self, key: str) -> Optional[Any]:
        item = self._cache.get(key)
        if not item:
            return None
        if item['expires_at'] < time.time():
            self._cache.pop(key, None)
            return None
        return item['value']
    
    def set(self, key: str, value: Any, ttl: int = 300):
        self._cache[key] = {
            'value': value,
            'expires_at': time.time() + ttl
        }
    
    def delete(self, key: str):
        self._cache.pop(key, None)
    
    def clear(self):
        self._cache.clear()


class RedisCache(CacheBackend):
    """Redis cache backend"""
    
    def __init__(self, host: str = 'localhost', port: int = 6379, db: int = 0, password: Optional[str] = None):
        try:
            import redis
            self._client = redis.Redis(host=host, port=port, db=db, password=password, decode_responses=True)
            self._client.ping()
        except ImportError:
            raise ImportError("redis package not installed. Install: pip install redis")
        except Exception as e:
            raise Exception(f"Redis connection failed: {e}")
    
    def get(self, key: str) -> Optional[Any]:
        value = self._client.get(key)
        if value is None:
            return None
        return json.loads(value)
    
    def set(self, key: str, value: Any, ttl: int = 300):
        self._client.setex(key, ttl, json.dumps(value))
    
    def delete(self, key: str):
        self._client.delete(key)
    
    def clear(self):
        self._client.flushdb()


class MemcachedCache(CacheBackend):
    """Memcached cache backend"""
    
    def __init__(self, servers: list = None):
        if servers is None:
            servers = ['localhost:11211']
        try:
            import memcache
            self._client = memcache.Client(servers)
        except ImportError:
            raise ImportError("memcache package not installed. Install: pip install python-memcached")
    
    def get(self, key: str) -> Optional[Any]:
        value = self._client.get(key)
        if value is None:
            return None
        return json.loads(value)
    
    def set(self, key: str, value: Any, ttl: int = 300):
        self._client.set(key, json.dumps(value), time=ttl)
    
    def delete(self, key: str):
        self._client.delete(key)
    
    def clear(self):
        self._client.flush_all()


class QueryCache:
    """High-level query cache wrapper"""
    
    def __init__(self, backend: str = 'memory', ttl: int = 300, **kwargs):
        """
        Initialize query cache
        
        Args:
            backend: 'memory', 'redis', or 'memcached'
            ttl: Default cache TTL in seconds
            **kwargs: Backend-specific connection params
        """
        backend = backend.lower()
        self.ttl = ttl
        
        if backend == 'redis':
            self._backend = RedisCache(**kwargs)
        elif backend == 'memcached':
            self._backend = MemcachedCache(**kwargs)
        else:
            self._backend = InMemoryCache()
    
    def _make_key(self, natural_query: str, pipeline_mode: str = '', scope: str = 'query') -> str:
        """Create a cache key from natural language query"""
        key_str = f"{scope}:{pipeline_mode}:{natural_query.strip().lower()}"
        return f"text2sql:{hashlib.md5(key_str.encode('utf-8')).hexdigest()}"
    
    def get(self, natural_query: str, pipeline_mode: str = '', scope: str = 'query') -> Optional[Dict[str, Any]]:
        """Get cached result for a natural language query"""
        return self._backend.get(self._make_key(natural_query, pipeline_mode, scope))
    
    def set(self, natural_query: str, result: Dict[str, Any], pipeline_mode: str = '', scope: str = 'query'):
        """Cache result for a natural language query"""
        self._backend.set(self._make_key(natural_query, pipeline_mode, scope), result, ttl=self.ttl)
    
    def delete(self, natural_query: str, pipeline_mode: str = '', scope: str = 'query'):
        """Delete cached result"""
        self._backend.delete(self._make_key(natural_query, pipeline_mode, scope))
    
    def clear(self):
        """Clear all cached results"""
        self._backend.clear()


def create_query_cache() -> QueryCache:
    """Create query cache from environment variables"""
    backend = os.getenv('CACHE_BACKEND', 'memory').lower()
    ttl = int(os.getenv('CACHE_TTL', '300'))
    
    if backend == 'redis':
        return QueryCache(
            backend='redis',
            ttl=ttl,
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', '6379')),
            db=int(os.getenv('REDIS_DB', '0')),
            password=os.getenv('REDIS_PASSWORD')
        )
    elif backend == 'memcached':
        servers = os.getenv('MEMCACHED_SERVERS', 'localhost:11211').split(',')
        return QueryCache(backend='memcached', ttl=ttl, servers=servers)
    else:
        return QueryCache(backend='memory', ttl=ttl)


if __name__ == "__main__":
    cache = create_query_cache()
    cache.set("Show all patients", {"sql": "SELECT * FROM patients", "result": []})
    print(cache.get("Show all patients"))
