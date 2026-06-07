"""CLI interface for Global Scholarship Scout using Typer + Rich."""

from __future__ import annotations

import asyncio
import json
import pathlib
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from src.config import settings

app = typer.Typer(
    name="scout",
    help="Global Scholarship Scout - AI-powered scholarship discovery engine",
    add_completion=False,
)
console = Console()


@app.command()
def crawl(
    source: str = typer.Argument("all", help="Source name to crawl, or 'all' for enabled sources"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
) -> None:
    """Crawl scholarship sources and update the database."""
    from src.crawler.manager import CrawlerManager

    manager = CrawlerManager()
    console.print(f"[bold blue]Starting crawl for: {source}[/bold blue]")

    if source == "all":
        results = asyncio.run(manager.crawl_all(enabled_only=True))
        for r in results:
            status_color = "green" if r.status == "success" else "red" if r.status == "failed" else "yellow"
            console.print(f"  [{status_color}]{r.status}[/] {r.source_name}: {r.records_normalized} normalized, {r.records_quarantined} quarantined")
    else:
        result = asyncio.run(manager.crawl_source(source))
        status_color = "green" if result.status == "success" else "red"
        console.print(f"[{status_color}]{result.status}[/] {result.source_name}: {result.records_normalized} normalized")

    # Show status
    status = manager.get_status()
    console.print(f"\n[bold]Total scholarships in DB: {status['total_scholarships']}[/bold]")
    for domain, count in status["by_source"].items():
        console.print(f"  {domain}: {count}")


@app.command()
def search(
    query: str = typer.Argument("", help="Search query text"),
    level: Optional[str] = typer.Option(None, "--level", "-l", help="Filter by level: bachelor, master, phd, postdoc, short_course"),
    field: Optional[str] = typer.Option(None, "--field", "-f", help="Filter by field (comma-separated)"),
    country: Optional[str] = typer.Option(None, "--country", "-c", help="Filter by country code (comma-separated)"),
    funding: Optional[str] = typer.Option(None, "--funding", help="Filter by funding type: full, partial, tuition_only, stipend_only, travel"),
    deadline: Optional[int] = typer.Option(None, "--deadline", "-d", help="Deadline within N days"),
    limit: int = typer.Option(20, "--limit", "-n", help="Max results"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="Output file (json or csv)"),
) -> None:
    """Search scholarships with filters."""
    from src.search.filter_engine import FilterEngine

    engine = FilterEngine()
    levels = [level] if level else None
    fields_list = field.split(",") if field else None
    countries = country.split(",") if country else None

    results, total = engine.search(
        query=query,
        levels=levels,
        fields=fields_list,
        countries_of_study=countries,
        funding_type=funding,
        deadline_within_days=deadline,
        limit=limit,
    )

    if not results:
        console.print("[yellow]No scholarships found matching your criteria.[/yellow]")
        return

    # Display results
    table = Table(title=f"Scholarship Results ({total} total, showing {len(results)})")
    table.add_column("Title", style="cyan", max_width=50)
    table.add_column("Level", style="green")
    table.add_column("Funding", style="yellow")
    table.add_column("Country", style="magenta")
    table.add_column("Deadline", style="red")
    table.add_column("Source", style="dim")

    for r in results:
        levels_str = r.get("levels", "[]")
        if isinstance(levels_str, str):
            try:
                levels_str = ", ".join(json.loads(levels_str))
            except (json.JSONDecodeError, TypeError):
                pass
        countries_str = r.get("countries_of_study", "[]")
        if isinstance(countries_str, str):
            try:
                countries_str = ", ".join(json.loads(countries_str))
            except (json.JSONDecodeError, TypeError):
                pass
        deadline_str = r.get("deadline", "N/A") or "N/A"
        table.add_row(
            str(r.get("title", ""))[:50],
            str(levels_str)[:15],
            str(r.get("funding_type", "")),
            str(countries_str)[:10],
            str(deadline_str),
            str(r.get("source_domain", "")),
        )

    console.print(table)

    if output:
        from src.storage.manager import StorageManager
        sm = StorageManager()
        exported = sm.export_scholarships(format="csv" if output.endswith(".csv") else "json")
        from pathlib import Path  # already imported at module level
        Path(output).write_text(exported, encoding="utf-8")
        console.print(f"[green]Exported {len(results)} results to {output}[/green]")


@app.command()
def status() -> None:
    """Show crawl status and database statistics."""
    from src.storage.manager import StorageManager

    sm = StorageManager()
    info = sm.get_crawl_status()

    console.print("[bold]Database Status[/bold]")
    console.print(f"  Total scholarships: {info['total_scholarships']}")
    console.print(f"  Quarantined records: {info['quarantined']}")

    if info["by_source"]:
        console.print("\n[bold]By Source:[/bold]")
        for domain, count in info["by_source"].items():
            console.print(f"  {domain}: {count}")


@app.command()
def profile(
    action: str = typer.Argument("list", help="Action: list, set, show, delete"),
    profile_id: Optional[int] = typer.Option(None, "--id", help="Profile ID"),
) -> None:
    """Manage user profiles."""
    from src.storage.manager import StorageManager

    sm = StorageManager()

    if action == "list":
        profiles = sm.list_profiles()
        if not profiles:
            console.print("[yellow]No profiles found. Use 'scout profile set' to create one.[/yellow]")
            return
        table = Table(title="User Profiles")
        table.add_column("ID", style="bold")
        table.add_column("Name", style="cyan")
        table.add_column("Level", style="green")
        table.add_column("Nationality", style="magenta")
        table.add_column("GPA", style="yellow")
        table.add_column("IELTS", style="blue")
        for p in profiles:
            table.add_row(
                str(p.get("id", "")),
                str(p.get("name", "")),
                str(p.get("current_level", "")),
                str(p.get("nationality", "")),
                str(p.get("gpa", "N/A")),
                str(p.get("ielts_score", "N/A")),
            )
        console.print(table)
    elif action == "delete" and profile_id:
        sm.delete_profile(profile_id)
        console.print(f"[green]Profile {profile_id} deleted.[/green]")
    else:
        console.print("[yellow]Use 'scout profile set' to create a profile interactively.[/yellow]")


@app.command()
def saved(
    action: str = typer.Argument("list", help="Action: list, add, remove"),
    profile_id: int = typer.Option(..., "--profile-id", "-p", help="Profile ID"),
    scholarship_id: Optional[str] = typer.Option(None, "--scholarship-id", "-s", help="Scholarship ID"),
) -> None:
    """Manage saved scholarships."""
    from src.storage.manager import StorageManager

    sm = StorageManager()

    if action == "add" and scholarship_id:
        sm.save_scholarship(profile_id, scholarship_id)
        console.print(f"[green]Saved scholarship {scholarship_id} for profile {profile_id}.[/green]")
    elif action == "remove" and scholarship_id:
        sm.remove_saved(profile_id, scholarship_id)
        console.print(f"[green]Removed scholarship {scholarship_id} from profile {profile_id}.[/green]")
    elif action == "list":
        results = sm.list_saved(profile_id)
        if not results:
            console.print(f"[yellow]No saved scholarships for profile {profile_id}.[/yellow]")
            return
        table = Table(title=f"Saved Scholarships (Profile {profile_id})")
        table.add_column("Title", style="cyan", max_width=50)
        table.add_column("Status", style="green")
        table.add_column("Deadline", style="red")
        for r in results:
            table.add_row(
                str(r.get("title", ""))[:50],
                str(r.get("save_status", "")),
                str(r.get("deadline", "N/A")),
            )
        console.print(table)


if __name__ == "__main__":
    app()


@app.command()
def ask(
    query: str = typer.Argument(..., help="Natural language query"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="LLM provider"),
    limit: int = typer.Option(10, "--limit", "-n", help="Max results"),
    profile_id: Optional[int] = typer.Option(None, "--profile-id", help="User profile ID"),
) -> None:
    """Ask a natural language question about scholarships using LLM."""
    from src.llm.provider import get_provider
    from src.search.filter_engine import FilterEngine
    from src.storage.manager import StorageManager

    console.print(f"[bold blue]Processing query:[/] {query}")

    try:
        llm = get_provider(provider)
        console.print(f"[dim]Using provider: {llm.__class__.__name__} ({llm.model})[/dim]")
    except Exception as e:
        console.print(f"[red]Error initializing LLM provider: {e}[/red]")
        llm = None

    filters = {}
    if llm:
        try:
            filters = asyncio.run(llm.parse_query(query))
            console.print(f"[dim]Parsed filters: {json.dumps(filters, indent=2)}[/dim]")
        except Exception as e:
            console.print(f"[yellow]LLM query parsing failed: {e}. Using raw query.[/yellow]")
            filters = {"query": query}

    engine = FilterEngine()
    results, total = engine.search(
        query=filters.get("query", query) if not filters.get("levels") else "",
        levels=filters.get("levels"),
        fields=filters.get("fields"),
        countries_of_study=filters.get("countries_of_study"),
        funding_type=filters.get("funding_type"),
        deadline_within_days=filters.get("deadline_within_days"),
        min_funding_usd=filters.get("min_funding_usd"),
        limit=limit,
    )

    if not results:
        console.print("[yellow]No scholarships found.[/yellow]")
        return

    if llm and profile_id:
        sm = StorageManager()
        profile = sm.get_profile(profile_id)
        if profile:
            results = asyncio.run(llm.rank_results(profile, results, query))

    table = Table(title=f"Results ({total} total, showing {len(results)})")
    table.add_column("#", style="dim", width=3)
    table.add_column("Title", style="cyan", max_width=45)
    table.add_column("Level", style="green", width=10)
    table.add_column("Funding", style="yellow", width=10)
    table.add_column("Deadline", style="red", width=12)
    if any(r.get("fit_score") for r in results):
        table.add_column("Fit", style="bold", width=5)

    for i, r in enumerate(results[:limit], 1):
        levels_str = r.get("levels", "[]")
        if isinstance(levels_str, str):
            try:
                levels_str = ", ".join(json.loads(levels_str))
            except (json.JSONDecodeError, TypeError):
                pass
        row = [str(i), str(r.get("title", ""))[:45], str(levels_str)[:10],
                str(r.get("funding_type", ""))[:10], str(r.get("deadline", "N/A") or "N/A")[:12]]
        if any(r2.get("fit_score") for r2 in results):
            score = r.get("fit_score", 0)
            row.append(str(int(score)) if score else "-")
        table.add_row(*row)
    console.print(table)


@app.command()
def explain(
    scholarship_id: str = typer.Argument(..., help="Scholarship ID"),
    profile_id: int = typer.Option(..., "--profile-id", "-p", help="Profile ID"),
    provider: Optional[str] = typer.Option(None, "--provider", help="LLM provider"),
) -> None:
    """Explain eligibility for a specific scholarship using LLM."""
    from src.llm.provider import get_provider
    from src.storage.manager import StorageManager

    sm = StorageManager()
    scholarship = sm.get_scholarship(scholarship_id)
    if not scholarship:
        console.print(f"[red]Scholarship {scholarship_id} not found.[/red]")
        return
    profile = sm.get_profile(profile_id)
    if not profile:
        console.print(f"[red]Profile {profile_id} not found.[/red]")
        return
    try:
        llm = get_provider(provider)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        return
    result = asyncio.run(llm.check_eligibility(profile, scholarship))
    console.print(f"[bold]Eligibility: {scholarship.get('title', '')}[/bold]")
    console.print(f"  Eligible: {result.get('eligible', 'Unknown')}")
    console.print(f"  Score: {result.get('score', 0)}/100")
    if result.get("missing_requirements"):
        console.print("[yellow]Missing:[/yellow]")
        for req in result["missing_requirements"]:
            console.print(f"  - {req}")
    if result.get("tips"):
        console.print("[green]Tips:[/green]")
        for tip in result["tips"]:
            console.print(f"  - {tip}")
    if result.get("reasoning"):
        console.print(f"[dim]Reasoning: {result['reasoning']}[/dim]")


@app.command()
def config(
    action: str = typer.Argument("show", help="Action: show, set-key"),
    provider_name: Optional[str] = typer.Option(None, "--provider", "-p", help="Provider name"),
) -> None:
    """Show or set configuration."""
    if action == "show":
        console.print("[bold]Configuration:[/bold]")
        console.print(f"  LLM Provider: {settings.llm_provider}")
        console.print(f"  DB Path: {settings.db_path}")
        console.print(f"  Semantic Search: {settings.enable_semantic_search}")
    elif action == "set-key":
        if not provider_name:
            console.print("[red]Specify --provider (claude, openai, gemini)[/red]")
            return
        key = typer.prompt(f"Enter {provider_name} API key", hide_input=True)
        env_path = pathlib.Path(".env")
        content = env_path.read_text() if env_path.exists() else ""
        key_map = {"claude": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GOOGLE_API_KEY"}
        env_key = key_map.get(provider_name.lower())
        if not env_key:
            console.print(f"[red]Unknown provider: {provider_name}[/red]")
            return
        import re
        pattern = rf"^{env_key}=.*$"
        if re.search(pattern, content, re.MULTILINE):
            content = re.sub(pattern, f"{env_key}={key}", content, flags=re.MULTILINE)
        else:
            content += f"\n{env_key}={key}"
        env_path.write_text(content)
        console.print(f"[green]{env_key} saved to .env[/green]")
