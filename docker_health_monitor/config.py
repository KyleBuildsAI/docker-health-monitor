"""
Configuration management and default settings.

This module provides configuration management for the Docker health monitor,
including default settings, environment variable handling, and configuration validation.
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from datetime import timedelta

from pydantic import BaseModel, Field, validator, root_validator
from pydantic.env_settings import BaseSettings

logger = logging.getLogger(__name__)


class ThresholdConfig(BaseModel):
    """Configuration for health check thresholds."""
    
    memory_usage_warning: float = Field(default=80.0, ge=0.0, le=100.0)
    memory_usage_critical: float = Field(default=95.0, ge=0.0, le=100.0)
    cpu_usage_warning: float = Field(default=80.0, ge=0.0, le=100.0)
    cpu_usage_critical: float = Field(default=95.0, ge=0.0, le=100.0)
    restart_count_warning: int = Field(default=3, ge=0)
    restart_count_critical: int = Field(default=10, ge=0)
    uptime_warning_hours: float = Field(default=1.0, gt=0.0)
    
    @validator('memory_usage_critical')
    def memory_critical_must_be_higher_than_warning(cls, v, values):
        if 'memory_usage_warning' in values and v <= values['memory_usage_warning']:
            raise ValueError('memory_usage_critical must be higher than memory_usage_warning')
        return v
    
    @validator('cpu_usage_critical')
    def cpu_critical_must_be_higher_than_warning(cls, v, values):
        if 'cpu_usage_warning' in values and v <= values['cpu_usage_warning']:
            raise ValueError('cpu_usage_critical must be higher than cpu_usage_warning')
        return v
    
    @validator('restart_count_critical')
    def restart_critical_must_be_higher_than_warning(cls, v, values):
        if 'restart_count_warning' in values and v <= values['restart_count_warning']:
            raise ValueError('restart_count_critical must be higher than restart_count_warning')
        return v


class DockerConfig(BaseModel):
    """Configuration for Docker client settings."""
    
    base_url: Optional[str] = Field(default=None)
    timeout: int = Field(default=30, gt=0)
    api_version: Optional[str] = Field(default="auto")
    use_ssh_client: bool = Field(default=False)
    tls: bool = Field(default=False)
    tls_verify: bool = Field(default=False)
    tls_ca_cert: Optional[Path] = Field(default=None)
    tls_client_cert: Optional[Path] = Field(default=None)
    tls_client_key: Optional[Path] = Field(default=None)
    
    @validator('tls_ca_cert', 'tls_client_cert', 'tls_client_key', pre=True)
    def validate_path_exists(cls, v):
        if v is not None:
            path = Path(v)
            if not path.exists():
                raise ValueError(f'Path does not exist: {path}')
        return v
    
    @root_validator
    def validate_tls_config(cls, values):
        tls = values.get('tls', False)
        tls_verify = values.get('tls_verify', False)
        
        if tls_verify and not tls:
            raise ValueError('tls must be enabled when tls_verify is True')
            
        return values


class ReportConfig(BaseModel):
    """Configuration for report generation."""
    
    default_format: str = Field(default="console")
    show_healthy: bool = Field(default=True)
    show_warnings: bool = Field(default=True)
    show_critical: bool = Field(default=True)
    max_containers_per_page: int = Field(default=50, gt=0)
    include_system_containers: bool = Field(default=False)
    sort_by: str = Field(default="name")
    sort_ascending: bool = Field(default=True)
    
    @validator('default_format')
    def validate_format(cls, v):
        valid_formats = ['console', 'json', 'html']
        if v not in valid_formats:
            raise ValueError(f'Invalid format: {v}. Must be one of: {valid_formats}')
        return v
    
    @validator('sort_by')
    def validate_sort_field(cls, v):
        valid_fields = ['name', 'status', 'health', 'uptime', 'memory', 'cpu']
        if v not in valid_fields:
            raise ValueError(f'Invalid sort field: {v}. Must be one of: {valid_fields}')
        return v


class LoggingConfig(BaseModel):
    """Configuration for logging settings."""
    
    level: str = Field(default="INFO")
    format: str = Field(default="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    file_path: Optional[Path] = Field(default=None)
    max_file_size: int = Field(default=10485760, gt=0)  # 10MB
    backup_count: int = Field(default=5, ge=0)
    
    @validator('level')
    def validate_log_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'Invalid log level: {v}. Must be one of: {valid_levels}')
        return v.upper()


class Config(BaseSettings):
    """Main configuration class for Docker health monitor."""
    
    # Main settings
    check_interval: int = Field(default=60, gt=0)
    max_concurrent_checks: int = Field(default=10, gt=0)
    include_stopped_containers: bool = Field(default=False)
    container_name_patterns: List[str] = Field(default_factory=list)
    exclude_container_patterns: List[str] = Field(default_factory=list)
    
    # Sub-configurations
    thresholds: ThresholdConfig = Field(default_factory=ThresholdConfig)
    docker: DockerConfig = Field(default_factory=DockerConfig)
    reporting: ReportConfig = Field(default_factory=ReportConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    class Config:
        env_prefix = "DHM_"
        env_nested_delimiter = "__"
        case_sensitive = False
    
    @classmethod
    def load_from_file(cls, config_path: Union[str, Path]) -> 'Config':
        """Load configuration from a file."""
        config_path = Path(config_path)
        
        if not config_path.exists():
            logger.warning(f"Configuration file not found: {config_path}")
            return cls()
        
        try:
            if config_path.suffix.lower() == '.json':
                import json
                with open(config_path, 'r') as f:
                    data = json.load(f)
            elif config_path.suffix.lower() in ['.yml', '.yaml']:
                try:
                    import yaml
                    with open(config_path, 'r') as f:
                        data = yaml.safe_load(f)
                except ImportError:
                    raise ValueError("PyYAML is required to load YAML configuration files")
            else:
                raise ValueError(f"Unsupported configuration file format: {config_path.suffix}")
            
            return cls(**data)
            
        except Exception as e:
            logger.error(f"Error loading configuration from {config_path}: {e}")
            raise
    
    def save_to_file(self, config_path: Union[str, Path], format: str = "json") -> None:
        """Save configuration to a file."""
        config_path = Path(config_path)
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = self.dict()
        
        try:
            if format.lower() == 'json':
                with open(config_path, 'w') as f:
                    json.dump(data, f, indent=2, default=str)
            elif format.lower() in ['yml', 'yaml']:
                try:
                    import yaml
                    with open(config_path, 'w') as f:
                        yaml.dump(data, f, default_flow_style=False)
                except ImportError:
                    raise ValueError("PyYAML is required to save YAML configuration files")
            else:
                raise ValueError(f"Unsupported format: {format}")
                
            logger.info(f"Configuration saved to {config_path}")
            
        except Exception as e:
            logger.error(f"Error saving configuration to {config_path}: {e}")
            raise
    
    def get_docker_client_kwargs(self) -> Dict[str, Any]:
        """Get Docker client connection parameters."""
        kwargs = {
            'timeout': self.docker.timeout,
            'version': self.docker.api_version,
        }
        
        if self.docker.base_url:
            kwargs['base_url'] = self.docker.base_url
        
        if self.docker.tls or self.docker.tls_verify:
            import docker.tls
            tls_config = docker.tls.TLSConfig(
                verify=self.docker.tls_verify,
                ca_cert=str(self.docker.tls_ca_cert) if self.docker.tls_ca_cert else None,
                client_cert=(
                    str(self.docker.tls_client_cert),
                    str(self.docker.tls_client_key)
                ) if self.docker.tls_client_cert and self.docker.tls_client_key else None
            )
            kwargs['tls'] = tls_config
        
        return kwargs
    
    def setup_logging(self) -> None:
        """Set up logging based on configuration."""
        import logging.handlers
        
        # Create logger
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, self.logging.level))
        
        # Clear existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        
        # Create formatter
        formatter = logging.Formatter(self.logging.format)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)
        
        # File handler (if specified)
        if self.logging.file_path:
            self.logging.file_path.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.handlers.RotatingFileHandler(
                self.logging.file_path,
                maxBytes=self.logging.max_file_size,
                backupCount=self.logging.backup_count
            )
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)
    
    @property
    def uptime_warning_threshold(self) -> timedelta:
        """Get uptime warning threshold as timedelta."""
        return timedelta(hours=self.thresholds.uptime_warning_hours)


# Default configuration instance
default_config = Config()


def get_config_file_path() -> Path:
    """Get the default configuration file path."""
    # Check for config file in order of preference:
    # 1. Current directory
    # 2. User config directory
    # 3. System config directory
    
    config_filenames = ['dhm_config.json', 'dhm_config.yml', 'dhm_config.yaml']
    
    # Current directory
    for filename in config_filenames:
        path = Path.cwd() / filename
        if path.exists():
            return path
    
    # User config directory
    try:
        from pathlib import Path
        user_config_dir = Path.home() / '.config' / 'docker-health-monitor'
        for filename in config_filenames:
            path = user_config_dir / filename
            if path.exists():
                return path
    except Exception:
        pass
    
    # Return default path for creation
    return Path.cwd() / 'dhm_config.json'


def load_config(config_path: Optional[Union[str, Path]] = None) -> Config:
    """Load configuration from file or environment variables."""
    if config_path:
        return Config.load_from_file(config_path)
    
    # Try to find config file automatically
    auto_config_path = get_config_file_path()
    if auto_config_path.exists():
        logger.info(f"Loading configuration from {auto_config_path}")
        return Config.load_from_file(auto_config_path)
    
    # Fall back to environment variables and defaults
    logger.info("No configuration file found, using environment variables and defaults")
    return Config()