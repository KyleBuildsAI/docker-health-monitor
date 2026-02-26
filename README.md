# Docker Health Monitor

A comprehensive CLI tool for monitoring Docker container health and generating detailed summary reports. This tool provides real-time health status checking, resource monitoring, and flexible reporting options to help you maintain healthy Docker deployments.

## Features

- **Comprehensive Health Checking**: Monitor container state, health checks, resource usage, and restart patterns
- **Flexible Filtering**: Filter containers by name patterns, labels, or specific container IDs
- **Multiple Report Formats**: Generate reports in console, JSON, or HTML formats
- **Configurable Thresholds**: Set custom thresholds for CPU, memory, and uptime monitoring
- **Rich Console Output**: Beautiful, colored terminal output with tables and status indicators
- **Detailed Analysis**: Get insights into container performance, health trends, and potential issues
- **Export Capabilities**: Save reports to files for documentation and historical analysis

## Installation

### From PyPI (when available)

```bash
pip install docker-health-monitor
```

### From Source

```bash
git clone https://github.com/yourusername/docker-health-monitor.git
cd docker-health-monitor
pip install -e .
```

### Development Installation

```bash
git clone https://github.com/yourusername/docker-health-monitor.git
cd docker-health-monitor
pip install -e ".[dev]"
```

## Requirements

- Python 3.7+
- Docker daemon running and accessible
- Docker Python SDK permissions

## Quick Start

### Basic Usage

Check health of all running containers:
```bash
docker-health-monitor
```

Check specific containers:
```bash
docker-health-monitor --containers web-server database
```

Generate JSON report:
```bash
docker-health-monitor --format json --output health-report.json
```

### Advanced Usage

Monitor containers with custom thresholds:
```bash
docker-health-monitor --cpu-threshold 80 --memory-threshold 90 --format html --output report.html
```

Filter by container name patterns:
```bash
docker-health-monitor --filter-pattern "web-*" --include-stopped
```

Use configuration file:
```bash
docker-health-monitor --config /path/to/config.json
```

## Configuration

### Command Line Options

```
Usage: docker-health-monitor [OPTIONS]

Options:
  --containers TEXT               Specific container names or IDs to check
  --filter-pattern TEXT          Filter containers by name pattern (supports wildcards)
  --include-stopped              Include stopped containers in the report
  --format [console|json|html]   Output format (default: console)
  --output PATH                  Output file path (default: stdout for console)
  --config PATH                  Path to configuration file
  --cpu-threshold FLOAT          CPU usage threshold percentage (0-100)
  --memory-threshold FLOAT       Memory usage threshold percentage (0-100)
  --uptime-threshold INTEGER     Minimum uptime in hours
  --restart-threshold INTEGER    Maximum restart count
  --verbose                      Enable verbose logging
  --quiet                        Suppress non-error output
  --help                         Show this message and exit
```

### Configuration File

Create a JSON configuration file for persistent settings:

```json
{
  "thresholds": {
    "cpu_percent": 75.0,
    "memory_percent": 85.0,
    "uptime_hours": 24,
    "max_restarts": 3
  },
  "filters": {
    "include_stopped": false,
    "name_patterns": ["web-*", "api-*"],
    "exclude_patterns": ["temp-*"],
    "labels": {
      "environment": "production"
    }
  },
  "reporting": {
    "default_format": "console",
    "show_resource_usage": true,
    "show_health_history": true,
    "group_by_labels": ["environment", "service"]
  }
}
```

## Output Formats

### Console Output

Rich, colored terminal output with:
- Container status overview table
- Health check results
- Resource usage indicators
- Warnings and alerts
- Summary statistics

### JSON Output

Structured JSON format suitable for:
- API integration
- Automated monitoring systems
- Data analysis tools
- Historical tracking

```json
{
  "timestamp": "2024-01-20T10:30:00Z",
  "summary": {
    "total_containers": 5,
    "healthy": 4,
    "unhealthy": 1,
    "stopped": 0
  },
  "containers": [
    {
      "name": "web-server",
      "status": "healthy",
      "uptime": "2 days, 3 hours",
      "cpu_percent": 15.2,
      "memory_percent": 45.8
    }
  ]
}
```

### HTML Output

Comprehensive HTML reports with:
- Interactive tables
- Visual status indicators
- Resource usage charts
- Responsive design
- Print-friendly styling

## Use Cases

### Development Environment

Monitor local development containers:
```bash
docker-health-monitor --filter-pattern "dev-*" --include-stopped
```

### Production Monitoring

Generate regular health reports:
```bash
# Daily health report
docker-health-monitor --format html --output "/reports/health-$(date +%Y%m%d).html"

# JSON for monitoring systems
docker-health-monitor --format json --output /var/log/docker-health.json
```

### CI/CD Integration

```yaml
# GitHub Actions example
- name: Check Docker Health
  run: |
    docker-health-monitor --format json --output health-report.json
    # Process results or fail build based on health status
```

### Automated Monitoring

```bash
#!/bin/bash
# monitoring-script.sh
REPORT=$(docker-health-monitor --format json)
UNHEALTHY=$(echo "$REPORT" | jq '.summary.unhealthy')

if [ "$UNHEALTHY" -gt 0 ]; then
    echo "Alert: $UNHEALTHY unhealthy containers detected"
    # Send notification, restart containers, etc.
fi
```

## Health Check Criteria

The tool evaluates container health based on:

1. **Container State**: Running, stopped, paused, restarting
2. **Health Check Status**: Docker native health checks
3. **Resource Usage**: CPU and memory consumption
4. **Uptime Analysis**: Container restart patterns and uptime
5. **Exit Code History**: Analysis of container exit codes
6. **Port Connectivity**: Network port accessibility (when configured)

## Troubleshooting

### Common Issues

**Docker Permission Denied**
```bash
# Add user to docker group
sudo usermod -aG docker $USER
# Or run with sudo
sudo docker-health-monitor
```

**No Containers Found**
```bash
# Check if containers are running
docker ps
# Include stopped containers
docker-health-monitor --include-stopped
```

**Connection Errors**
```bash
# Check Docker daemon status
docker info
# Verify DOCKER_HOST environment variable
echo $DOCKER_HOST
```

### Debug Mode

Enable verbose logging for troubleshooting:
```bash
docker-health-monitor --verbose
```

## Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Development Setup

```bash
git clone https://github.com/yourusername/docker-health-monitor.git
cd docker-health-monitor
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -e ".[dev]"
```

### Running Tests

```bash
pytest
pytest --cov=docker_health_monitor  # With coverage
```

### Code Quality

```bash
# Format code
black docker_health_monitor/
isort docker_health_monitor/

# Lint code
flake8 docker_health_monitor/
pylint docker_health_monitor/

# Type checking
mypy docker_health_monitor/
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Changelog

### v0.1.0
- Initial release
- Basic health checking functionality
- Console, JSON, and HTML output formats
- Configurable thresholds and filters
- Rich terminal output

## Support

- **Documentation**: [Full documentation](https://docker-health-monitor.readthedocs.io/)
- **Issues**: [GitHub Issues](https://github.com/yourusername/docker-health-monitor/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/docker-health-monitor/discussions)

## Related Projects

- [Docker](https://www.docker.com/) - Container platform
- [Docker SDK for Python](https://docker-py.readthedocs.io/) - Python Docker API
- [Rich](https://rich.readthedocs.io/) - Rich text and beautiful formatting
- [Click](https://click.palletsprojects.com/) - Command line interface creation kit