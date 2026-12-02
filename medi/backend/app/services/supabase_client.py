from supabase import create_client, Client, ClientOptions
import httpx
import asyncpg
import asyncio
from typing import Optional, Dict, Any, List
import logging
from contextlib import asynccontextmanager

from ..config import settings

logger = logging.getLogger(__name__)

class SupabaseService:
    """
    Enhanced Supabase service with connection pooling and error handling.
    """
    
    def __init__(self):
        self._client: Optional[Client] = None
        self._db_pool: Optional[asyncpg.Pool] = None
        
    @property
    def client(self) -> Client:
        """Get synchronous Supabase client with guaranteed service role authorization."""
        if self._client is None:
            self._client = create_client(
                settings.supabase_url,
                settings.supabase_service_role_key,
                options=ClientOptions(
                    httpx_client=httpx.Client(timeout=25.0),
                    postgrest_client_timeout=25.0,
                    storage_client_timeout=25.0,
                    persist_session=False,
                    auto_refresh_token=False,
                )
            )
            logger.info("Supabase client initialized with 25s timeout")
        
        # Guard: Ensure the service role key is always the active authorization header
        service_auth = f"Bearer {settings.supabase_service_role_key}"
        if self._client.options.headers.get("Authorization") != service_auth:
            self._client.options.headers["Authorization"] = service_auth
        if hasattr(self._client, "auth") and self._client.auth._headers.get("Authorization") != service_auth:
            self._client.auth._headers["Authorization"] = service_auth
        if hasattr(self._client, "auth") and hasattr(self._client.auth, "admin") and self._client.auth.admin._headers.get("Authorization") != service_auth:
            self._client.auth.admin._headers["Authorization"] = service_auth

        return self._client
    
    async def get_db_pool(self) -> asyncpg.Pool:
        """Get database connection pool for direct SQL queries."""
        if self._db_pool is None:
            try:
                # Parse Supabase URL to get database connection details
                url_parts = settings.supabase_url.replace("https://", "").split(".")
                host = f"{url_parts[0]}.supabase.co"
                
                self._db_pool = await asyncpg.create_pool(
                    host=host,
                    port=5432,
                    user="postgres",
                    password=settings.supabase_service_role_key,
                    database="postgres",
                    min_size=settings.db_pool_min_size,
                    max_size=settings.db_pool_max_size,
                    command_timeout=30
                )
                logger.info(f"Database pool initialized with {settings.db_pool_min_size}-{settings.db_pool_max_size} connections")
            except Exception as e:
                logger.error(f"Failed to create database pool: {e}")
                raise
        return self._db_pool
    
    @asynccontextmanager
    async def get_db_connection(self):
        """Get a database connection from the pool."""
        pool = await self.get_db_pool()
        async with pool.acquire() as connection:
            yield connection
    
    async def execute_query(self, query: str, *args) -> List[Dict[str, Any]]:
        """Execute a SQL query and return results."""
        async with self.get_db_connection() as conn:
            try:
                rows = await conn.fetch(query, *args)
                return [dict(row) for row in rows]
            except Exception as e:
                logger.error(f"Database query failed: {e}")
                raise
    
    async def execute_transaction(self, queries: List[tuple]) -> bool:
        """Execute multiple queries in a transaction."""
        async with self.get_db_connection() as conn:
            async with conn.transaction():
                try:
                    for query, args in queries:
                        await conn.execute(query, *args)
                    return True
                except Exception as e:
                    logger.error(f"Transaction failed: {e}")
                    raise
    
    async def health_check(self) -> Dict[str, Any]:
        """Check Supabase connection health."""
        try:
            # Test Supabase client
            response = self.client.table("profiles").select("count", count="exact").limit(1).execute()
            
            # Test direct database connection
            async with self.get_db_connection() as conn:
                await conn.fetchval("SELECT 1")
            
            return {
                "supabase_client": "healthy",
                "database_pool": "healthy",
                "profiles_table": "accessible"
            }
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return {
                "supabase_client": "unhealthy",
                "database_pool": "unhealthy", 
                "error": str(e)
            }
    
    async def close(self):
        """Close all connections."""
        if self._db_pool:
            await self._db_pool.close()
            logger.info("Database pool closed")

# Global service instance
_supabase_service = SupabaseService()

def get_supabase() -> Client:
    """Get the synchronous Supabase client instance."""
    return _supabase_service.client

async def get_db_pool() -> asyncpg.Pool:
    """Get the database connection pool."""
    return await _supabase_service.get_db_pool()

def get_supabase_service() -> SupabaseService:
    """Get the Supabase service instance."""
    return _supabase_service