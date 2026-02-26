"""
Utility functions for formatting and helpers.

This module provides common utility functions used across the Docker health monitor,
including time formatting, data conversion, and other helper functions.
"""

import re
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any, Union, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


def format_duration(seconds: Union[int, float]) -> str:
    """
    Format duration in seconds to human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Human-readable duration string
        
    Examples:
        >>> format_duration(65)
        '1m 5s'
        >>> format_duration(3661)
        '1h 1m 1s'
        >>> format_duration(86461)
        '1d 1m 1s'
    """
    if seconds < 0:
        return "0s"
    
    seconds = int(seconds)
    
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if secs > 0 or not parts:
        parts.append(f"{secs}s")
    
    return " ".join(parts)


def format_timestamp(dt: datetime, format_type: str = "iso") -> str:
    """
    Format datetime object to string.
    
    Args:
        dt: Datetime object to format
        format_type: Format type ('iso', 'human', 'short')
        
    Returns:
        Formatted timestamp string
    """
    if dt is None:
        return "N/A"
    
    # Ensure timezone awareness
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    
    if format_type == "iso":
        return dt.isoformat()
    elif format_type == "human":
        return dt.strftime("%Y-%m-%d %H:%M:%S %Z")
    elif format_type == "short":
        return dt.strftime("%m/%d %H:%M")
    else:
        return dt.isoformat()


def format_bytes(bytes_value: Union[int, float], precision: int = 2) -> str:
    """
    Format bytes to human-readable string with appropriate units.
    
    Args:
        bytes_value: Size in bytes
        precision: Decimal precision
        
    Returns:
        Human-readable size string
        
    Examples:
        >>> format_bytes(1024)
        '1.00 KB'
        >>> format_bytes(1536)
        '1.50 KB'
        >>> format_bytes(1048576)
        '1.00 MB'
    """
    if bytes_value is None or bytes_value < 0:
        return "0 B"
    
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    size = float(bytes_value)
    unit_index = 0
    
    while size >= 1024 and unit_index < len(units) - 1:
        size /= 1024
        unit_index += 1
    
    if unit_index == 0:
        return f"{int(size)} {units[unit_index]}"
    else:
        return f"{size:.{precision}f} {units[unit_index]}"


def parse_duration(duration_str: str) -> timedelta:
    """
    Parse duration string to timedelta object.
    
    Supports formats like: '30s', '5m', '2h', '1d', '1h30m', '2d12h30m45s'
    
    Args:
        duration_str: Duration string to parse
        
    Returns:
        Timedelta object
        
    Raises:
        ValueError: If duration string is invalid
    """
    if not duration_str:
        raise ValueError("Duration string cannot be empty")
    
    # Pattern to match duration components
    pattern = r'(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?'
    match = re.fullmatch(pattern, duration_str.lower().strip())
    
    if not match:
        raise ValueError(f"Invalid duration format: {duration_str}")
    
    days, hours, minutes, seconds = match.groups()
    
    total_seconds = 0
    if days:
        total_seconds += int(days) * 86400
    if hours:
        total_seconds += int(hours) * 3600
    if minutes:
        total_seconds += int(minutes) * 60
    if seconds:
        total_seconds += int(seconds)
    
    if total_seconds == 0:
        raise ValueError(f"Duration must be greater than 0: {duration_str}")
    
    return timedelta(seconds=total_seconds)


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename by removing/replacing invalid characters.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename safe for filesystem
    """
    # Replace invalid characters with underscores
    invalid_chars = r'[<>:"/\\|?*]'
    sanitized = re.sub(invalid_chars, '_', filename)
    
    # Remove leading/trailing dots and spaces
    sanitized = sanitized.strip('. ')
    
    # Limit length
    if len(sanitized) > 255:
        name, ext = Path(sanitized).stem, Path(sanitized).suffix
        max_name_length = 255 - len(ext)
        sanitized = name[:max_name_length] + ext
    
    return sanitized or "unnamed"


def truncate_string(text: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate string to maximum length with optional suffix.
    
    Args:
        text: Text to truncate
        max_length: Maximum length including suffix
        suffix: Suffix to add when truncating
        
    Returns:
        Truncated string
    """
    if not text or len(text) <= max_length:
        return text
    
    if max_length <= len(suffix):
        return suffix[:max_length]
    
    return text[:max_length - len(suffix)] + suffix


def flatten_dict(data: Dict[str, Any], separator: str = ".") -> Dict[str, Any]:
    """
    Flatten nested dictionary using separator.
    
    Args:
        data: Dictionary to flatten
        separator: Separator for nested keys
        
    Returns:
        Flattened dictionary
        
    Examples:
        >>> flatten_dict({"a": {"b": {"c": 1}}})
        {"a.b.c": 1}
    """
    def _flatten(obj: Any, parent_key: str = "") -> Dict[str, Any]:
        items = []
        if isinstance(obj, dict):
            for key, value in obj.items():
                new_key = f"{parent_key}{separator}{key}" if parent_key else key
                items.extend(_flatten(value, new_key).items())
        else:
            return {parent_key: obj}
        return dict(items)
    
    return _flatten(data)


def get_nested_value(data: Dict[str, Any], key_path: str, default: Any = None) -> Any:
    """
    Get nested dictionary value using dot notation.
    
    Args:
        data: Dictionary to search
        key_path: Dot-separated key path (e.g., 'a.b.c')
        default: Default value if key not found
        
    Returns:
        Value at key path or default
        
    Examples:
        >>> get_nested_value({"a": {"b": {"c": 1}}}, "a.b.c")
        1
        >>> get_nested_value({"a": {"b": {"c": 1}}}, "a.b.d", "not found")
        'not found'
    """
    keys = key_path.split('.')
    current = data
    
    try:
        for key in keys:
            current = current[key]
        return current
    except (KeyError, TypeError):
        return default


def chunks(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """
    Split list into chunks of specified size.
    
    Args:
        lst: List to split
        chunk_size: Size of each chunk
        
    Returns:
        List of chunks
        
    Examples:
        >>> chunks([1, 2, 3, 4, 5], 2)
        [[1, 2], [3, 4], [5]]
    """
    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")
    
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def ensure_directory(path: Union[str, Path]) -> Path:
    """
    Ensure directory exists, create if necessary.
    
    Args:
        path: Directory path
        
    Returns:
        Path object for the directory
        
    Raises:
        OSError: If directory cannot be created
    """
    directory = Path(path)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        return directory
    except OSError as e:
        logger.error(f"Failed to create directory {directory}: {e}")
        raise


def safe_int(value: Any, default: int = 0) -> int:
    """
    Safely convert value to integer.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Integer value or default
    """
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def safe_float(value: Any, default: float = 0.0) -> float:
    """
    Safely convert value to float.
    
    Args:
        value: Value to convert
        default: Default value if conversion fails
        
    Returns:
        Float value or default
    """
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge multiple dictionaries, with later ones taking precedence.
    
    Args:
        *dicts: Dictionaries to merge
        
    Returns:
        Merged dictionary
    """
    result = {}
    for d in dicts:
        if isinstance(d, dict):
            result.update(d)
    return result


def format_port_mapping(port_info: Dict[str, Any]) -> str:
    """
    Format Docker port mapping information.
    
    Args:
        port_info: Port mapping information from Docker API
        
    Returns:
        Formatted port string
        
    Examples:
        >>> format_port_mapping({'80/tcp': [{'HostPort': '8080'}]})
        '8080:80/tcp'
    """
    if not port_info:
        return "No ports exposed"
    
    mappings = []
    for container_port, host_configs in port_info.items():
        if host_configs:
            for config in host_configs:
                host_port = config.get('HostPort', '')
                host_ip = config.get('HostIp', '0.0.0.0')
                if host_ip != '0.0.0.0':
                    mappings.append(f"{host_ip}:{host_port}:{container_port}")
                else:
                    mappings.append(f"{host_port}:{container_port}")
        else:
            mappings.append(container_port)
    
    return ", ".join(mappings) if mappings else "No port mappings"


class ColorHelper:
    """Helper class for console color management."""
    
    @staticmethod
    def get_health_color(health_status: str) -> str:
        """
        Get color for health status.
        
        Args:
            health_status: Health status string
            
        Returns:
            Color name for rich console
        """
        status_colors = {
            'healthy': 'green',
            'unhealthy': 'red',
            'starting': 'yellow',
            'none': 'blue',
            'unknown': 'magenta'
        }
        return status_colors.get(health_status.lower(), 'white')
    
    @staticmethod
    def get_state_color(state: str) -> str:
        """
        Get color for container state.
        
        Args:
            state: Container state string
            
        Returns:
            Color name for rich console
        """
        state_colors = {
            'running': 'green',
            'exited': 'red',
            'paused': 'yellow',
            'restarting': 'orange3',
            'removing': 'magenta',
            'dead': 'bright_red',
            'created': 'blue'
        }
        return state_colors.get(state.lower(), 'white')