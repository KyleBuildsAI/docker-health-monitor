"""
Docker API client for interacting with Docker containers.

This module provides a wrapper around the Docker API for retrieving
container information and health status.
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

import docker
from docker.errors import DockerException, APIError, NotFound
from pydantic import BaseModel

logger = logging.getLogger(__name__)


class ContainerInfo(BaseModel):
    """Container information model."""
    id: str
    name: str
    image: str
    status: str
    state: str
    created: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    health_status: Optional[str] = None
    health_log: List[Dict[str, Any]] = []
    ports: Dict[str, Any] = {}
    labels: Dict[str, str] = {}
    restart_count: int = 0
    exit_code: Optional[int] = None
    error: Optional[str] = None


class DockerClient:
    """Docker API client wrapper."""
    
    def __init__(self, base_url: Optional[str] = None, timeout: int = 30):
        """
        Initialize Docker client.
        
        Args:
            base_url: Docker daemon URL. If None, uses default socket.
            timeout: API request timeout in seconds.
        """
        self.timeout = timeout
        self._client: Optional[docker.DockerClient] = None
        self._base_url = base_url
        
    def _get_client(self) -> docker.DockerClient:
        """Get or create Docker client instance."""
        if self._client is None:
            try:
                if self._base_url:
                    self._client = docker.DockerClient(
                        base_url=self._base_url,
                        timeout=self.timeout
                    )
                else:
                    self._client = docker.from_env(timeout=self.timeout)
                    
                # Test connection
                self._client.ping()
                logger.debug("Docker client connected successfully")
                
            except DockerException as e:
                logger.error(f"Failed to connect to Docker daemon: {e}")
                raise
                
        return self._client
    
    def is_docker_available(self) -> bool:
        """
        Check if Docker daemon is available.
        
        Returns:
            True if Docker is available, False otherwise.
        """
        try:
            client = self._get_client()
            client.ping()
            return True
        except DockerException as e:
            logger.warning(f"Docker not available: {e}")
            return False
    
    def get_containers(self, all_containers: bool = False) -> List[ContainerInfo]:
        """
        Get list of Docker containers.
        
        Args:
            all_containers: If True, include stopped containers.
            
        Returns:
            List of ContainerInfo objects.
            
        Raises:
            DockerException: If Docker API call fails.
        """
        try:
            client = self._get_client()
            containers = client.containers.list(all=all_containers)
            
            container_infos = []
            for container in containers:
                try:
                    info = self._extract_container_info(container)
                    container_infos.append(info)
                except Exception as e:
                    logger.error(f"Error processing container {container.id[:12]}: {e}")
                    # Create minimal info for failed container
                    container_infos.append(ContainerInfo(
                        id=container.id,
                        name=getattr(container, 'name', 'unknown'),
                        image='unknown',
                        status='unknown',
                        state='unknown',
                        created=datetime.now(timezone.utc),
                        error=str(e)
                    ))
            
            logger.info(f"Retrieved {len(container_infos)} containers")
            return container_infos
            
        except DockerException as e:
            logger.error(f"Failed to get containers: {e}")
            raise
    
    def get_container_by_name(self, name: str) -> Optional[ContainerInfo]:
        """
        Get container by name.
        
        Args:
            name: Container name.
            
        Returns:
            ContainerInfo if found, None otherwise.
        """
        try:
            client = self._get_client()
            container = client.containers.get(name)
            return self._extract_container_info(container)
            
        except NotFound:
            logger.warning(f"Container '{name}' not found")
            return None
        except DockerException as e:
            logger.error(f"Error getting container '{name}': {e}")
            return None
    
    def get_container_logs(self, container_id: str, tail: int = 100) -> str:
        """
        Get container logs.
        
        Args:
            container_id: Container ID or name.
            tail: Number of lines to retrieve from end of logs.
            
        Returns:
            Container logs as string.
        """
        try:
            client = self._get_client()
            container = client.containers.get(container_id)
            logs = container.logs(tail=tail, timestamps=True)
            return logs.decode('utf-8', errors='replace')
            
        except NotFound:
            logger.warning(f"Container '{container_id}' not found for logs")
            return ""
        except DockerException as e:
            logger.error(f"Error getting logs for container '{container_id}': {e}")
            return ""
    
    def get_container_stats(self, container_id: str) -> Dict[str, Any]:
        """
        Get container resource usage statistics.
        
        Args:
            container_id: Container ID or name.
            
        Returns:
            Dictionary containing container stats.
        """
        try:
            client = self._get_client()
            container = client.containers.get(container_id)
            
            # Get single stats snapshot (stream=False)
            stats = container.stats(stream=False, decode=True)
            return stats
            
        except NotFound:
            logger.warning(f"Container '{container_id}' not found for stats")
            return {}
        except DockerException as e:
            logger.error(f"Error getting stats for container '{container_id}': {e}")
            return {}
    
    def _extract_container_info(self, container) -> ContainerInfo:
        """
        Extract container information from Docker container object.
        
        Args:
            container: Docker container object.
            
        Returns:
            ContainerInfo object.
        """
        # Reload container to get latest info
        container.reload()
        
        attrs = container.attrs
        config = attrs.get('Config', {})
        state = attrs.get('State', {})
        network_settings = attrs.get('NetworkSettings', {})
        host_config = attrs.get('HostConfig', {})
        
        # Parse timestamps
        created = self._parse_timestamp(attrs.get('Created'))
        started_at = self._parse_timestamp(state.get('StartedAt'))
        finished_at = self._parse_timestamp(state.get('FinishedAt'))
        
        # Extract health information
        health_status = None
        health_log = []
        if 'Health' in state:
            health = state['Health']
            health_status = health.get('Status')
            health_log = health.get('Log', [])
        
        # Extract port mappings
        ports = {}
        port_bindings = network_settings.get('Ports', {})
        for container_port, host_bindings in port_bindings.items():
            if host_bindings:
                ports[container_port] = host_bindings
        
        # Get restart count
        restart_count = state.get('RestartCount', 0)
        
        # Get exit code
        exit_code = state.get('ExitCode')
        
        return ContainerInfo(
            id=container.id,
            name=container.name,
            image=config.get('Image', 'unknown'),
            status=container.status,
            state=state.get('Status', 'unknown'),
            created=created,
            started_at=started_at,
            finished_at=finished_at,
            health_status=health_status,
            health_log=health_log,
            ports=ports,
            labels=config.get('Labels') or {},
            restart_count=restart_count,
            exit_code=exit_code
        )
    
    def _parse_timestamp(self, timestamp_str: Optional[str]) -> Optional[datetime]:
        """
        Parse Docker timestamp string to datetime.
        
        Args:
            timestamp_str: Timestamp string from Docker API.
            
        Returns:
            Parsed datetime or None if invalid.
        """
        if not timestamp_str or timestamp_str == '0001-01-01T00:00:00Z':
            return None
            
        try:
            # Docker uses RFC3339 format
            return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
        except ValueError as e:
            logger.warning(f"Failed to parse timestamp '{timestamp_str}': {e}")
            return None
    
    def close(self):
        """Close Docker client connection."""
        if self._client:
            try:
                self._client.close()
                logger.debug("Docker client connection closed")
            except Exception as e:
                logger.warning(f"Error closing Docker client: {e}")
            finally:
                self._client = None