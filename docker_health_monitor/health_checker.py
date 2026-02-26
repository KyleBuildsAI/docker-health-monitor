"""
Core health checking logic and container analysis.

This module implements the main health checking functionality,
analyzing Docker containers and determining their health status.
"""

import logging
from typing import Dict, List, Optional, Set
from datetime import datetime, timezone, timedelta
from enum import Enum

from pydantic import BaseModel

from .docker_client import DockerClient, ContainerInfo, ContainerState, HealthStatus
from .config import Config

logger = logging.getLogger(__name__)


class HealthLevel(str, Enum):
    """Health levels for containers and overall system."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


class ContainerHealth(BaseModel):
    """Health assessment for a single container."""
    container_info: ContainerInfo
    health_level: HealthLevel
    issues: List[str]
    warnings: List[str]
    uptime_seconds: Optional[float] = None
    cpu_usage_percent: Optional[float] = None
    memory_usage_mb: Optional[float] = None
    restart_count: int = 0
    last_restart: Optional[datetime] = None


class HealthSummary(BaseModel):
    """Overall health summary for all containers."""
    timestamp: datetime
    total_containers: int
    healthy_count: int
    warning_count: int
    critical_count: int
    unknown_count: int
    overall_health: HealthLevel
    containers: List[ContainerHealth]
    duration_ms: float


class HealthChecker:
    """Core health checker that analyzes container health."""

    def __init__(self, docker_client: DockerClient, config: Config):
        """
        Initialize the health checker.
        
        Args:
            docker_client: Docker client for container operations
            config: Configuration settings
        """
        self.docker_client = docker_client
        self.config = config
        self.logger = logging.getLogger(__name__)

    def check_all_containers(self) -> HealthSummary:
        """
        Check health of all containers.
        
        Returns:
            Health summary for all containers
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            containers = self.docker_client.get_all_containers(
                include_stopped=self.config.include_stopped
            )
            
            container_healths = []
            for container in containers:
                try:
                    health = self._analyze_container_health(container)
                    container_healths.append(health)
                except Exception as e:
                    self.logger.error(f"Failed to analyze container {container.name}: {e}")
                    # Create a critical health entry for failed analysis
                    health = ContainerHealth(
                        container_info=container,
                        health_level=HealthLevel.CRITICAL,
                        issues=[f"Health analysis failed: {str(e)}"],
                        warnings=[]
                    )
                    container_healths.append(health)
            
            # Calculate summary statistics
            health_counts = {
                HealthLevel.HEALTHY: 0,
                HealthLevel.WARNING: 0,
                HealthLevel.CRITICAL: 0,
                HealthLevel.UNKNOWN: 0
            }
            
            for health in container_healths:
                health_counts[health.health_level] += 1
            
            # Determine overall health
            overall_health = self._determine_overall_health(health_counts)
            
            duration = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            
            return HealthSummary(
                timestamp=start_time,
                total_containers=len(containers),
                healthy_count=health_counts[HealthLevel.HEALTHY],
                warning_count=health_counts[HealthLevel.WARNING],
                critical_count=health_counts[HealthLevel.CRITICAL],
                unknown_count=health_counts[HealthLevel.UNKNOWN],
                overall_health=overall_health,
                containers=container_healths,
                duration_ms=duration
            )
            
        except Exception as e:
            self.logger.error(f"Failed to check container health: {e}")
            duration = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            
            # Return empty summary with error
            return HealthSummary(
                timestamp=start_time,
                total_containers=0,
                healthy_count=0,
                warning_count=0,
                critical_count=0,
                unknown_count=1,
                overall_health=HealthLevel.CRITICAL,
                containers=[],
                duration_ms=duration
            )

    def check_containers(self, container_names: List[str]) -> HealthSummary:
        """
        Check health of specific containers.
        
        Args:
            container_names: List of container names or IDs to check
            
        Returns:
            Health summary for specified containers
        """
        start_time = datetime.now(timezone.utc)
        
        try:
            containers = []
            for name in container_names:
                try:
                    container = self.docker_client.get_container(name)
                    if container:
                        containers.append(container)
                    else:
                        self.logger.warning(f"Container not found: {name}")
                except Exception as e:
                    self.logger.error(f"Failed to get container {name}: {e}")
            
            container_healths = []
            for container in containers:
                try:
                    health = self._analyze_container_health(container)
                    container_healths.append(health)
                except Exception as e:
                    self.logger.error(f"Failed to analyze container {container.name}: {e}")
                    health = ContainerHealth(
                        container_info=container,
                        health_level=HealthLevel.CRITICAL,
                        issues=[f"Health analysis failed: {str(e)}"],
                        warnings=[]
                    )
                    container_healths.append(health)
            
            # Calculate summary statistics
            health_counts = {
                HealthLevel.HEALTHY: 0,
                HealthLevel.WARNING: 0,
                HealthLevel.CRITICAL: 0,
                HealthLevel.UNKNOWN: 0
            }
            
            for health in container_healths:
                health_counts[health.health_level] += 1
            
            overall_health = self._determine_overall_health(health_counts)
            duration = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            
            return HealthSummary(
                timestamp=start_time,
                total_containers=len(containers),
                healthy_count=health_counts[HealthLevel.HEALTHY],
                warning_count=health_counts[HealthLevel.WARNING],
                critical_count=health_counts[HealthLevel.CRITICAL],
                unknown_count=health_counts[HealthLevel.UNKNOWN],
                overall_health=overall_health,
                containers=container_healths,
                duration_ms=duration
            )
            
        except Exception as e:
            self.logger.error(f"Failed to check specific containers: {e}")
            duration = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            
            return HealthSummary(
                timestamp=start_time,
                total_containers=0,
                healthy_count=0,
                warning_count=0,
                critical_count=0,
                unknown_count=1,
                overall_health=HealthLevel.CRITICAL,
                containers=[],
                duration_ms=duration
            )

    def _analyze_container_health(self, container: ContainerInfo) -> ContainerHealth:
        """
        Analyze the health of a single container.
        
        Args:
            container: Container information
            
        Returns:
            Container health assessment
        """
        issues = []
        warnings = []
        health_level = HealthLevel.HEALTHY
        
        # Check container state
        if container.state == ContainerState.EXITED:
            if container.exit_code != 0:
                issues.append(f"Container exited with non-zero code: {container.exit_code}")
                health_level = HealthLevel.CRITICAL
            else:
                warnings.append("Container is stopped")
                if health_level == HealthLevel.HEALTHY:
                    health_level = HealthLevel.WARNING
                    
        elif container.state == ContainerState.DEAD:
            issues.append("Container is in dead state")
            health_level = HealthLevel.CRITICAL
            
        elif container.state == ContainerState.PAUSED:
            warnings.append("Container is paused")
            if health_level == HealthLevel.HEALTHY:
                health_level = HealthLevel.WARNING
                
        elif container.state == ContainerState.RESTARTING:
            warnings.append("Container is restarting")
            if health_level == HealthLevel.HEALTHY:
                health_level = HealthLevel.WARNING

        # Check health status if available
        if container.health_status == HealthStatus.UNHEALTHY:
            issues.append("Container health check is failing")
            health_level = HealthLevel.CRITICAL
        elif container.health_status == HealthStatus.STARTING:
            warnings.append("Container health check is starting")
            if health_level == HealthLevel.HEALTHY:
                health_level = HealthLevel.WARNING

        # Check restart count
        restart_count = container.restart_count or 0
        if restart_count > self.config.max_restart_count:
            issues.append(f"High restart count: {restart_count}")
            health_level = HealthLevel.CRITICAL
        elif restart_count > self.config.warning_restart_count:
            warnings.append(f"Elevated restart count: {restart_count}")
            if health_level == HealthLevel.HEALTHY:
                health_level = HealthLevel.WARNING

        # Check uptime for running containers
        uptime_seconds = None
        if container.state == ContainerState.RUNNING and container.started_at:
            uptime_seconds = (datetime.now(timezone.utc) - container.started_at).total_seconds()
            
            # Check if container restarted recently
            if uptime_seconds < self.config.min_uptime_seconds:
                warnings.append(f"Container recently started ({uptime_seconds:.0f}s ago)")
                if health_level == HealthLevel.HEALTHY:
                    health_level = HealthLevel.WARNING

        # Check resource usage if available
        cpu_usage = None
        memory_usage = None
        
        try:
            stats = self.docker_client.get_container_stats(container.id)
            if stats:
                cpu_usage = stats.get('cpu_percent')
                memory_usage = stats.get('memory_usage_mb')
                
                # Check CPU usage
                if cpu_usage is not None:
                    if cpu_usage > self.config.cpu_critical_threshold:
                        issues.append(f"High CPU usage: {cpu_usage:.1f}%")
                        health_level = HealthLevel.CRITICAL
                    elif cpu_usage > self.config.cpu_warning_threshold:
                        warnings.append(f"Elevated CPU usage: {cpu_usage:.1f}%")
                        if health_level == HealthLevel.HEALTHY:
                            health_level = HealthLevel.WARNING
                
                # Check memory usage
                if memory_usage is not None:
                    memory_gb = memory_usage / 1024
                    if memory_gb > self.config.memory_critical_threshold_gb:
                        issues.append(f"High memory usage: {memory_gb:.1f}GB")
                        health_level = HealthLevel.CRITICAL
                    elif memory_gb > self.config.memory_warning_threshold_gb:
                        warnings.append(f"Elevated memory usage: {memory_gb:.1f}GB")
                        if health_level == HealthLevel.HEALTHY:
                            health_level = HealthLevel.WARNING
                            
        except Exception as e:
            self.logger.debug(f"Could not get stats for container {container.name}: {e}")

        # If we couldn't determine health and no other issues, mark as unknown
        if (container.health_status == HealthStatus.NONE and 
            container.state not in [ContainerState.RUNNING, ContainerState.EXITED] and
            health_level == HealthLevel.HEALTHY and not issues and not warnings):
            health_level = HealthLevel.UNKNOWN

        return ContainerHealth(
            container_info=container,
            health_level=health_level,
            issues=issues,
            warnings=warnings,
            uptime_seconds=uptime_seconds,
            cpu_usage_percent=cpu_usage,
            memory_usage_mb=memory_usage,
            restart_count=restart_count,
            last_restart=container.started_at if restart_count > 0 else None
        )

    def _determine_overall_health(self, health_counts: Dict[HealthLevel, int]) -> HealthLevel:
        """
        Determine overall system health based on individual container health.
        
        Args:
            health_counts: Count of containers at each health level
            
        Returns:
            Overall health level
        """
        if health_counts[HealthLevel.CRITICAL] > 0:
            return HealthLevel.CRITICAL
        elif health_counts[HealthLevel.WARNING] > 0:
            return HealthLevel.WARNING
        elif health_counts[HealthLevel.UNKNOWN] > 0:
            return HealthLevel.UNKNOWN
        else:
            return HealthLevel.HEALTHY