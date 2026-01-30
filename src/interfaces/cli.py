"""Rich CLI interface for the data agent."""

import sys
import uuid
from typing import Optional
from pathlib import Path

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from rich.syntax import Syntax
from rich import print as rprint

from src.agents.data_agent import create_data_agent, DataAgentConfig, run_agent_sync
from src.agents.sql_expert import create_sql_expert
from src.agents.visualizer import create_visualization_agent
from src.tools.sql_executor import execute_sql
from src.context.schema_layer import SchemaLayer
from src.context.memory import MemoryLayer

app = typer.Typer(
    name="data-agent",
    help="OpenAI-style Data Agent - Natural language interface for financial data",
    add_completion=False,
)

console = Console()


def print_welcome():
    """Print welcome message."""
    console.print(Panel.fit(
        "[bold blue]OpenAI Data Agent[/bold blue]\n"
        "[dim]Natural language interface for financial data analysis[/dim]\n\n"
        "Commands:\n"
        "  [green]Type your question[/green] - Ask about the data\n"
        "  [yellow]/sql <query>[/yellow] - Execute SQL directly\n"
        "  [yellow]/tables[/yellow] - List available tables\n"
        "  [yellow]/schema <table>[/yellow] - Show table schema\n"
        "  [yellow]/sample <table>[/yellow] - Show sample data\n"
        "  [yellow]/memory[/yellow] - View saved memories\n"
        "  [yellow]/help[/yellow] - Show this help\n"
        "  [yellow]/quit[/yellow] - Exit",
        title="Welcome",
        border_style="blue",
    ))


def print_response(response: str):
    """Print agent response with markdown formatting."""
    md = Markdown(response)
    console.print(md)


def print_error(message: str):
    """Print error message."""
    console.print(f"[red]Error:[/red] {message}")


def handle_sql_command(query: str, db_path: str):
    """Handle direct SQL execution."""
    result = execute_sql(query, db_path=db_path, return_format="markdown")

    if result["success"]:
        console.print(f"\n[green]✓[/green] {result['row_count']} rows returned\n")
        if result["truncated"]:
            console.print("[yellow]⚠ Results truncated[/yellow]")
        console.print(Markdown(result["data"]))
    else:
        print_error(result["error"])


def handle_tables_command(db_path: str):
    """List available tables."""
    schema_layer = SchemaLayer(db_path)
    schema_layer.load_schema()

    table = Table(title="Available Tables")
    table.add_column("Table", style="cyan")
    table.add_column("Rows", justify="right")
    table.add_column("Columns", justify="right")

    for table_name in schema_layer.get_all_tables():
        info = schema_layer.get_table_info(table_name)
        if info:
            table.add_row(
                table_name,
                f"{info.row_count:,}",
                str(len(info.columns)),
            )

    console.print(table)


def handle_schema_command(table_name: str, db_path: str):
    """Show table schema."""
    schema_layer = SchemaLayer(db_path)
    schema_layer.load_schema()

    info = schema_layer.get_table_info(table_name)
    if not info:
        print_error(f"Table '{table_name}' not found")
        return

    table = Table(title=f"Schema: {table_name}")
    table.add_column("Column", style="cyan")
    table.add_column("Type")
    table.add_column("Nullable")
    table.add_column("Key")

    for col in info.columns:
        key = ""
        if col.is_primary_key:
            key = "PK"
        elif col.is_foreign_key:
            key = f"FK → {col.references}"

        table.add_row(
            col.name,
            col.data_type,
            "✓" if col.nullable else "✗",
            key,
        )

    console.print(table)
    console.print(f"\n[dim]Total rows: {info.row_count:,}[/dim]")


def handle_sample_command(table_name: str, db_path: str, n_rows: int = 5):
    """Show sample data from a table."""
    result = execute_sql(
        f"SELECT * FROM {table_name} LIMIT {n_rows}",
        db_path=db_path,
        return_format="markdown",
    )

    if result["success"]:
        console.print(f"\n[bold]Sample from {table_name}:[/bold]\n")
        console.print(Markdown(result["data"]))
    else:
        print_error(result["error"])


def handle_memory_command():
    """Show saved memories."""
    memory_layer = MemoryLayer()
    memories = memory_layer.retrieve_memories(limit=20)

    if not memories:
        console.print("[dim]No memories saved yet.[/dim]")
        return

    table = Table(title="Saved Memories")
    table.add_column("Type", style="cyan")
    table.add_column("Key")
    table.add_column("Value")
    table.add_column("Scope")

    for memory in memories:
        table.add_row(
            memory.memory_type,
            memory.key[:30] + "..." if len(memory.key) > 30 else memory.key,
            memory.value[:50] + "..." if len(memory.value) > 50 else memory.value,
            memory.scope,
        )

    console.print(table)


@app.command()
def interactive(
    db_path: str = typer.Option(
        "./data/sample_warehouse/financial.duckdb",
        "--db", "-d",
        help="Path to DuckDB database",
    ),
    model: str = typer.Option(
        "gpt-4o",
        "--model", "-m",
        help="OpenAI model to use",
    ),
):
    """Start interactive session with the data agent."""
    print_welcome()

    # Create agent
    config = DataAgentConfig(db_path=db_path, model=model)

    with console.status("[bold green]Initializing agent..."):
        sql_expert = create_sql_expert(db_path)
        visualizer = create_visualization_agent(db_path)
        agent = create_data_agent(
            config=config,
            handoff_agents=[sql_expert, visualizer],
        )

    session_id = str(uuid.uuid4())
    console.print(f"\n[dim]Session: {session_id[:8]}...[/dim]\n")

    while True:
        try:
            # Get user input
            user_input = Prompt.ask("\n[bold cyan]You[/bold cyan]")

            if not user_input.strip():
                continue

            # Handle commands
            if user_input.startswith("/"):
                parts = user_input[1:].split(maxsplit=1)
                command = parts[0].lower()
                args = parts[1] if len(parts) > 1 else ""

                if command in ("quit", "exit", "q"):
                    console.print("\n[dim]Goodbye![/dim]")
                    break

                elif command in ("help", "h", "?"):
                    print_welcome()

                elif command == "sql" and args:
                    handle_sql_command(args, db_path)

                elif command == "tables":
                    handle_tables_command(db_path)

                elif command == "schema" and args:
                    handle_schema_command(args.strip(), db_path)

                elif command == "sample" and args:
                    handle_sample_command(args.strip(), db_path)

                elif command == "memory":
                    handle_memory_command()

                else:
                    print_error(f"Unknown command: {command}")

                continue

            # Run agent
            with console.status("[bold green]Thinking..."):
                response = run_agent_sync(agent, user_input, session_id)

            console.print("\n[bold green]Agent[/bold green]")
            print_response(response)

        except KeyboardInterrupt:
            console.print("\n[dim]Use /quit to exit[/dim]")
            continue
        except Exception as e:
            print_error(str(e))


@app.command()
def query(
    question: str = typer.Argument(..., help="Question to ask"),
    db_path: str = typer.Option(
        "./data/sample_warehouse/financial.duckdb",
        "--db", "-d",
        help="Path to DuckDB database",
    ),
    model: str = typer.Option(
        "gpt-4o",
        "--model", "-m",
        help="OpenAI model to use",
    ),
):
    """Ask a single question and get a response."""
    config = DataAgentConfig(db_path=db_path, model=model)

    with console.status("[bold green]Processing..."):
        agent = create_data_agent(config=config)
        response = run_agent_sync(agent, question)

    print_response(response)


@app.command()
def sql(
    query_str: str = typer.Argument(..., help="SQL query to execute"),
    db_path: str = typer.Option(
        "./data/sample_warehouse/financial.duckdb",
        "--db", "-d",
        help="Path to DuckDB database",
    ),
):
    """Execute a SQL query directly."""
    handle_sql_command(query_str, db_path)


@app.command()
def schema(
    table_name: Optional[str] = typer.Argument(None, help="Table name (optional)"),
    db_path: str = typer.Option(
        "./data/sample_warehouse/financial.duckdb",
        "--db", "-d",
        help="Path to DuckDB database",
    ),
):
    """Show database schema or specific table schema."""
    if table_name:
        handle_schema_command(table_name, db_path)
    else:
        handle_tables_command(db_path)


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host", "-h", help="Host to bind to"),
    port: int = typer.Option(8000, "--port", "-p", help="Port to bind to"),
):
    """Start the REST API server."""
    import uvicorn
    from src.api.routes import app as api_app

    console.print(f"[bold green]Starting API server at http://{host}:{port}[/bold green]")
    uvicorn.run(api_app, host=host, port=port)


def main():
    """Entry point."""
    app()


if __name__ == "__main__":
    main()
