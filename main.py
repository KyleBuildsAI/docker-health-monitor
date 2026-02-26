#!/usr/bin/env python3
"""
Docker Health Monitor CLI
A tool for checking Docker container health and generating summary reports.
"""

import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

from docker_health_monitor.health_checker import HealthChecker
from docker_health_monitor.reporter import Reporter, ReportFormat
from docker_health_monitor.config import Config

console = Console()

@click.command()
@click.option(
    '--format', 
    'output_format',
    type=click.Choice(['console', 'json', 'html'], case_sensitive=False),
    default='console',
    help='Output format for the health report'
)
@click.option(
    '--output', 
    '-o',
    type=click.Path(path_type=Path),
    help='Output file path (only for json/html formats)'
)
@click.option(
    '--containers',
    '-c',
    multiple=True,
    help='Specific container names or IDs to check (default: all running containers)'
)
@click.option(
    '--include-stopped',
    is_flag=True,
    default=False,
    help='Include stopped containers in the health check'
)
@click.option(
    '--timeout',
    type=int,
    default=30,
    help='Timeout in seconds for Docker operations'
)
@click.option(
    '--verbose',
    '-v',
    is_flag=True,
    default=False,
    help='Enable verbose output'
)
@click.option(
    '--config',
    type=click.Path(exists=True, path_type=Path),
    help='Path to configuration file'
)
@click.version_option()
def main(
    output_format: str,
    output: Optional[Path],
    containers: tuple[str, ...],
    include_stopped: bool,
    timeout: int,
    verbose: bool,
    config: Optional[Path]
) -> None:
    """
    Docker Health Monitor - Check container health and generate reports.
    
    This tool monitors Docker containers and provides detailed health information
    in multiple output formats (console, JSON, HTML).
    """
    try:
        # Load configuration
        app_config = Config.load(config_path=config)
        
        # Override config with CLI options
        if timeout != 30:  # Default value check
            app_config.docker_timeout = timeout
        if verbose:
            app_config.verbose_output = verbose
        
        # Validate output format and file combination
        if output_format in ['json', 'html'] and not output:
            console.print("[red]Error: Output file path is required for json/html formats[/red]")
            sys.exit(1)
        
        if output_format == 'console' and output:
            console.print("[yellow]Warning: Output file ignored for console format[/yellow]")
        
        # Initialize components
        health_checker = HealthChecker(config=app_config)
        reporter = Reporter(config=app_config)
        
        if verbose:
            console.print("[dim]Starting Docker health check...[/dim]")
        
        # Perform health check
        container_list = list(containers) if containers else None
        health_report = health_checker.check_health(
            container_names=container_list,
            include_stopped=include_stopped
        )
        
        if verbose:
            console.print(f"[dim]Found {len(health_report.containers)} containers to analyze[/dim]")
        
        # Generate and output report
        report_format = ReportFormat(output_format.upper())
        
        if output_format == 'console':
            reporter.generate_console_report(health_report)
        else:
            report_content = reporter.generate_report(health_report, report_format)
            
            # Write to file
            try:
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(report_content, encoding='utf-8')
                console.print(f"[green]Report saved to: {output}[/green]")
            except IOError as e:
                console.print(f"[red]Error writing report file: {e}[/red]")
                sys.exit(1)
        
        # Exit with appropriate code based on health status
        if health_report.has_unhealthy_containers():
            if verbose:
                console.print("[yellow]Some containers are unhealthy[/yellow]")
            sys.exit(1)
        else:
            if verbose:
                console.print("[green]All containers are healthy[/green]")
            sys.exit(0)
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user[/yellow]")
        sys.exit(130)
    except Exception as e:
        if verbose:
            console.print_exception()
        else:
            console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)

if __name__ == '__main__':
    main()