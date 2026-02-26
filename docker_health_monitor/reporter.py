"""
Report generation and formatting for Docker health monitoring.

This module handles generating reports in various formats (console, JSON, HTML)
from health check results.
"""

import json
import logging
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any, Union

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.layout import Layout
from rich.columns import Columns
from rich import box
from pydantic import BaseModel

from .health_checker import HealthCheckResult, ContainerHealthInfo, OverallHealth
from .docker_client import ContainerState, HealthStatus
from .utils import format_uptime, format_memory

logger = logging.getLogger(__name__)


class ReportFormat(Enum):
    """Available report output formats."""
    CONSOLE = "console"
    JSON = "json"
    HTML = "html"


class ReportData(BaseModel):
    """Structured report data model."""
    timestamp: datetime
    summary: Dict[str, Any]
    containers: List[Dict[str, Any]]
    overall_health: str
    total_containers: int
    healthy_containers: int
    unhealthy_containers: int
    warnings: List[str]
    errors: List[str]


class Reporter:
    """Generates reports from health check results in various formats."""

    def __init__(self, console: Optional[Console] = None):
        """
        Initialize the reporter.
        
        Args:
            console: Rich console instance for output
        """
        self.console = console or Console()

    def generate_report(
        self,
        health_result: HealthCheckResult,
        format: ReportFormat = ReportFormat.CONSOLE,
        output_file: Optional[Path] = None
    ) -> Optional[str]:
        """
        Generate a health report in the specified format.
        
        Args:
            health_result: Health check results
            format: Output format
            output_file: Optional file path to write report
            
        Returns:
            Report content as string (for JSON/HTML), None for console output
        """
        try:
            if format == ReportFormat.CONSOLE:
                self._generate_console_report(health_result)
                return None
            elif format == ReportFormat.JSON:
                content = self._generate_json_report(health_result)
            elif format == ReportFormat.HTML:
                content = self._generate_html_report(health_result)
            else:
                raise ValueError(f"Unsupported report format: {format}")

            if output_file:
                self._write_to_file(content, output_file)
                self.console.print(f"Report written to: {output_file}")
            
            return content

        except Exception as e:
            logger.error(f"Failed to generate report: {e}")
            self.console.print(f"[red]Error generating report: {e}[/red]")
            raise

    def _generate_console_report(self, health_result: HealthCheckResult) -> None:
        """Generate a rich console report."""
        # Header
        self._print_header(health_result)
        
        # Summary
        self._print_summary(health_result)
        
        # Container details
        if health_result.containers:
            self._print_container_table(health_result.containers)
        else:
            self.console.print("[yellow]No containers found[/yellow]")
        
        # Warnings and errors
        self._print_issues(health_result)

    def _print_header(self, health_result: HealthCheckResult) -> None:
        """Print report header with timestamp and overall status."""
        title = "Docker Health Monitor Report"
        timestamp = health_result.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        
        # Determine overall status color
        status_color = self._get_health_color(health_result.overall_health)
        status_text = health_result.overall_health.value.upper()
        
        header_text = f"[bold]{title}[/bold]\n"
        header_text += f"Generated: {timestamp}\n"
        header_text += f"Overall Status: [{status_color}]{status_text}[/{status_color}]"
        
        panel = Panel(
            header_text,
            box=box.DOUBLE,
            expand=False,
            padding=(1, 2)
        )
        
        self.console.print(panel)
        self.console.print()

    def _print_summary(self, health_result: HealthCheckResult) -> None:
        """Print summary statistics."""
        total = health_result.total_containers
        healthy = health_result.healthy_containers
        unhealthy = health_result.unhealthy_containers
        warnings = len(health_result.warnings)
        errors = len(health_result.errors)

        summary_data = [
            ("Total Containers", str(total), "blue"),
            ("Healthy", str(healthy), "green"),
            ("Unhealthy", str(unhealthy), "red" if unhealthy > 0 else "white"),
            ("Warnings", str(warnings), "yellow" if warnings > 0 else "white"),
            ("Errors", str(errors), "red" if errors > 0 else "white"),
        ]

        columns = []
        for label, value, color in summary_data:
            content = f"[bold]{value}[/bold]\n{label}"
            panel = Panel(
                content,
                box=box.ROUNDED,
                padding=(0, 1),
                border_style=color
            )
            columns.append(panel)

        self.console.print(Columns(columns, equal=True))
        self.console.print()

    def _print_container_table(self, containers: List[ContainerHealthInfo]) -> None:
        """Print detailed container information in a table."""
        table = Table(title="Container Details", box=box.ROUNDED)
        
        # Table columns
        table.add_column("Name", style="bold", no_wrap=True)
        table.add_column("Status", justify="center")
        table.add_column("Health", justify="center")
        table.add_column("CPU %", justify="right")
        table.add_column("Memory", justify="right")
        table.add_column("Uptime", justify="right")
        table.add_column("Ports", no_wrap=True)
        table.add_column("Issues", style="red")

        for container in containers:
            # Format container name
            name = container.name
            if len(name) > 20:
                name = name[:17] + "..."

            # Status with color
            status_color = "green" if container.state == ContainerState.RUNNING else "red"
            status = f"[{status_color}]{container.state.value}[/{status_color}]"

            # Health status with color
            health_color = self._get_health_status_color(container.health_status)
            health = f"[{health_color}]{container.health_status.value}[/{health_color}]"

            # Resource usage
            cpu_usage = f"{container.stats.cpu_percent:.1f}%" if container.stats else "N/A"
            memory_usage = format_memory(container.stats.memory_usage) if container.stats else "N/A"

            # Uptime
            uptime = format_uptime(container.uptime) if container.uptime else "N/A"

            # Port mappings
            ports = ", ".join([
                f"{p.private_port}:{p.public_port}"
                for p in container.ports[:2]  # Show max 2 ports
            ]) if container.ports else "None"

            # Issues count
            issue_count = len(container.warnings) + len(container.errors)
            issues = str(issue_count) if issue_count > 0 else ""

            table.add_row(
                name, status, health, cpu_usage,
                memory_usage, uptime, ports, issues
            )

        self.console.print(table)
        self.console.print()

    def _print_issues(self, health_result: HealthCheckResult) -> None:
        """Print warnings and errors."""
        if health_result.warnings:
            warning_text = "\n".join(f"• {warning}" for warning in health_result.warnings)
            warning_panel = Panel(
                warning_text,
                title="[yellow]Warnings[/yellow]",
                border_style="yellow",
                box=box.ROUNDED
            )
            self.console.print(warning_panel)
            self.console.print()

        if health_result.errors:
            error_text = "\n".join(f"• {error}" for error in health_result.errors)
            error_panel = Panel(
                error_text,
                title="[red]Errors[/red]",
                border_style="red",
                box=box.ROUNDED
            )
            self.console.print(error_panel)
            self.console.print()

    def _generate_json_report(self, health_result: HealthCheckResult) -> str:
        """Generate a JSON report."""
        report_data = self._create_report_data(health_result)
        
        # Convert to dict and handle datetime serialization
        data = report_data.model_dump()
        data['timestamp'] = health_result.timestamp.isoformat()
        
        # Add container details
        data['containers'] = []
        for container in health_result.containers:
            container_data = {
                'id': container.id,
                'name': container.name,
                'image': container.image,
                'state': container.state.value,
                'health_status': container.health_status.value,
                'created': container.created.isoformat() if container.created else None,
                'uptime_seconds': container.uptime.total_seconds() if container.uptime else None,
                'ports': [
                    {
                        'private_port': p.private_port,
                        'public_port': p.public_port,
                        'type': p.type
                    }
                    for p in container.ports
                ],
                'stats': {
                    'cpu_percent': container.stats.cpu_percent,
                    'memory_usage': container.stats.memory_usage,
                    'memory_limit': container.stats.memory_limit,
                    'memory_percent': container.stats.memory_percent,
                    'network_rx': container.stats.network_rx,
                    'network_tx': container.stats.network_tx
                } if container.stats else None,
                'warnings': container.warnings,
                'errors': container.errors
            }
            data['containers'].append(container_data)
        
        return json.dumps(data, indent=2, ensure_ascii=False)

    def _generate_html_report(self, health_result: HealthCheckResult) -> str:
        """Generate an HTML report."""
        timestamp = health_result.timestamp.strftime("%Y-%m-%d %H:%M:%S UTC")
        status_class = health_result.overall_health.value.lower()
        
        html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Docker Health Monitor Report</title>
    <style>
        {self._get_html_styles()}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>Docker Health Monitor Report</h1>
            <p>Generated: {timestamp}</p>
            <div class="status-badge status-{status_class}">
                Status: {health_result.overall_health.value.upper()}
            </div>
        </header>

        <section class="summary">
            <h2>Summary</h2>
            <div class="metrics">
                <div class="metric">
                    <span class="metric-value">{health_result.total_containers}</span>
                    <span class="metric-label">Total Containers</span>
                </div>
                <div class="metric">
                    <span class="metric-value text-green">{health_result.healthy_containers}</span>
                    <span class="metric-label">Healthy</span>
                </div>
                <div class="metric">
                    <span class="metric-value text-red">{health_result.unhealthy_containers}</span>
                    <span class="metric-label">Unhealthy</span>
                </div>
                <div class="metric">
                    <span class="metric-value text-yellow">{len(health_result.warnings)}</span>
                    <span class="metric-label">Warnings</span>
                </div>
                <div class="metric">
                    <span class="metric-value text-red">{len(health_result.errors)}</span>
                    <span class="metric-label">Errors</span>
                </div>
            </div>
        </section>

        {self._generate_html_container_table(health_result.containers)}
        {self._generate_html_issues(health_result)}
    </div>
</body>
</html>
        """.strip()
        
        return html_content

    def _generate_html_container_table(self, containers: List[ContainerHealthInfo]) -> str:
        """Generate HTML table for container details."""
        if not containers:
            return "<section><h2>Containers</h2><p>No containers found.</p></section>"

        rows = ""
        for container in containers:
            state_class = "running" if container.state == ContainerState.RUNNING else "stopped"
            health_class = container.health_status.value.lower()
            
            cpu_usage = f"{container.stats.cpu_percent:.1f}%" if container.stats else "N/A"
            memory_usage = format_memory(container.stats.memory_usage) if container.stats else "N/A"
            uptime = format_uptime(container.uptime) if container.uptime else "N/A"
            ports = ", ".join([f"{p.private_port}:{p.public_port}" for p in container.ports]) or "None"
            
            issue_count = len(container.warnings) + len(container.errors)
            issues_cell = f'<span class="badge badge-error">{issue_count}</span>' if issue_count > 0 else ""

            rows += f"""
            <tr>
                <td>{container.name}</td>
                <td><span class="badge badge-{state_class}">{container.state.value}</span></td>
                <td><span class="badge badge-{health_class}">{container.health_status.value}</span></td>
                <td>{cpu_usage}</td>
                <td>{memory_usage}</td>
                <td>{uptime}</td>
                <td>{ports}</td>
                <td>{issues_cell}</td>
            </tr>
            """

        return f"""
        <section>
            <h2>Container Details</h2>
            <table class="container-table">
                <thead>
                    <tr>
                        <th>Name</th>
                        <th>Status</th>
                        <th>Health</th>
                        <th>CPU %</th>
                        <th>Memory</th>
                        <th>Uptime</th>
                        <th>Ports</th>
                        <th>Issues</th>
                    </tr>
                </thead>
                <tbody>
                    {rows}
                </tbody>
            </table>
        </section>
        """

    def _generate_html_issues(self, health_result: HealthCheckResult) -> str:
        """Generate HTML for warnings and errors."""
        html = ""
        
        if health_result.warnings:
            warning_items = "\n".join(f"<li>{warning}</li>" for warning in health_result.warnings)
            html += f"""
            <section class="issues">
                <h3 class="text-yellow">Warnings</h3>
                <ul class="issue-list warning">
                    {warning_items}
                </ul>
            </section>
            """

        if health_result.errors:
            error_items = "\n".join(f"<li>{error}</li>" for error in health_result.errors)
            html += f"""
            <section class="issues">
                <h3 class="text-red">Errors</h3>
                <ul class="issue-list error">
                    {error_items}
                </ul>
            </section>
            """
        
        return html

    def _get_html_styles(self) -> str:
        """Return CSS styles for HTML report."""
        return """
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; 
               background: #f5f5f5; color: #333; line-height: 1.6; }
        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }
        header { background: white; padding: 30px; border-radius: 8px; margin-bottom: 20px; 
                box-shadow: 0 2px 10px rgba(0,0,0,0.1); text-align: center; }
        h1 { color: #2c3e50; margin-bottom: 10px; }
        h2, h3 { color: #34495e; margin-bottom: 15px; }
        .status-badge { display: inline-block; padding: 8px 16px; border-radius: 20px; 
                       font-weight: bold; text-transform: uppercase; margin-top: 15px; }
        .status-healthy { background: #d4edda; color: #155724; }
        .status-warning { background: #fff3cd; color: #856404; }
        .status-unhealthy { background: #f8d7da; color: #721c24; }
        .summary { background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;
                  box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); 
                  gap: 20px; margin-top: 20px; }
        .metric { text-align: center; }
        .metric-value { display: block; font-size: 2em; font-weight: bold; }
        .metric-label { display: block; color: #666; font-size: 0.9em; }
        .container-table { width: 100%; border-collapse: collapse; background: white; 
                          border-radius: 8px; overflow: hidden; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .container-table th, .container-table td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }
        .container-table th { background: #f8f9fa; font-weight: 600; }
        .badge { padding: 4px 8px; border-radius: 4px; font-size: 0.8em; font-weight: bold; }
        .badge-running { background: #d4edda; color: #155724; }
        .badge-stopped, .badge-exited { background: #f8d7da; color: #721c24; }
        .badge-healthy { background: #d4edda; color: #155724; }
        .badge-unhealthy { background: #f8d7da; color: #721c24; }
        .badge-none, .badge-starting { background: #e2e3e5; color: #495057; }
        .badge-error { background: #f8d7da; color: #721c24; }
        .issues { background: white; padding: 20px; border-radius: 8px; margin-bottom: 20px;
                 box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        .issue-list { margin-left: 20px; }
        .issue-list li { margin-bottom: 5px; }
        .text-green { color: #28a745; }
        .text-yellow { color: #ffc107; }
        .text-red { color: #dc3545; }
        """

    def _create_report_data(self, health_result: HealthCheckResult) -> ReportData:
        """Create structured report data."""
        return ReportData(
            timestamp=health_result.timestamp,
            summary={
                'total_containers': health_result.total_containers,
                'healthy_containers': health_result.healthy_containers,
                'unhealthy_containers': health_result.unhealthy_containers,
                'overall_health': health_result.overall_health.value
            },
            containers=[],  # Will be populated in format-specific methods
            overall_health=health_result.overall_health.value,
            total_containers=health_result.total_containers,
            healthy_containers=health_result.healthy_containers,
            unhealthy_containers=health_result.unhealthy_containers,
            warnings=health_result.warnings,
            errors=health_result.errors
        )

    def _write_to_file(self, content: str, file_path: Path) -> None:
        """Write report content to file."""
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
        except Exception as e:
            logger.error(f"Failed to write report to {file_path}: {e}")
            raise

    def _get_health_color(self, health: OverallHealth) -> str:
        """Get color for overall health status."""
        color_map = {
            OverallHealth.HEALTHY: "green",
            OverallHealth.WARNING: "yellow",
            OverallHealth.UNHEALTHY: "red"
        }
        return color_map.get(health, "white")

    def _get_health_status_color(self, status: HealthStatus) -> str:
        """Get color for container health status."""
        color_map = {
            HealthStatus.HEALTHY: "green",
            HealthStatus.UNHEALTHY: "red",
            HealthStatus.STARTING: "yellow",
            HealthStatus.NONE: "white"
        }
        return color_map.get(status, "white")