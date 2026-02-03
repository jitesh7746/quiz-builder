"""
CLI interface for quiz builder using Typer and Rich.

Provides an interactive command-line experience for generating
and taking quizzes.
"""

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from typing import Optional

from quiz_builder.database import init_db, get_session
from quiz_builder.services import QuizGenerator, QuizEvaluator
from quiz_builder.models import UserAnswer, Quiz, QuizHistory
from quiz_builder.providers import get_provider_info


# Create Typer app
app = typer.Typer(
    name="quiz-builder",
    help="AI-Powered Knowledge Quiz Builder",
    add_completion=False,
)

# Rich console for formatted output
console = Console()


@app.command("generate")
def generate_quiz_cmd(
    topic: str = typer.Argument(..., help="Quiz topic (e.g., 'Photosynthesis')"),
    no_rag: bool = typer.Option(False, "--no-rag", help="Disable Wikipedia RAG"),
):
    """
    Generate and take a quiz interactively.
    
    This command:
    1. Generates a quiz on the topic
    2. Displays questions one by one
    3. Collects user answers
    4. Evaluates and shows results
    
    Example:
        $ quiz-builder generate "Photosynthesis"
        $ quiz-builder generate "Neural Networks" --no-rag
    """
    # Initialize database
    init_db()
    
    # Show provider info
    provider_info = get_provider_info()
    console.print(
        f"[dim]Using {provider_info['provider']} provider[/dim]\n"
    )
    
    # Generate quiz
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(f"Generating quiz on '{topic}'...", total=None)
        
        try:
            generator = QuizGenerator()
            quiz = generator.generate(topic, use_rag=not no_rag)
            progress.update(task, completed=True)
        except Exception as e:
            console.print(f"[red]Error generating quiz: {e}[/red]")
            raise typer.Exit(1)
    
    # Display quiz info
    console.print()
    console.print(Panel(
        f"[bold]{quiz.topic}[/bold]\n"
        f"Difficulty: [yellow]{quiz.difficulty}[/yellow]\n"
        f"Questions: 5 multiple-choice",
        title="Quiz Generated",
        border_style="green",
    ))
    console.print()
    
    # Ask questions
    user_answers: list[UserAnswer] = []
    
    for i, question in enumerate(quiz.questions):
        console.print(f"[bold cyan]Question {i + 1} of 5[/bold cyan]")
        console.print(f"\n{question.question}\n")
        
        # Display options
        for option in question.options:
            console.print(f"  {option.label}. {option.text}")
        
        console.print()
        
        # Get user answer
        while True:
            answer = Prompt.ask(
                "Your answer",
                choices=["A", "B", "C", "D"],
                show_choices=False,
            ).upper()
            
            if answer in ["A", "B", "C", "D"]:
                user_answers.append(
                    UserAnswer(question_index=i, selected_answer=answer)
                )
                break
        
        console.print()
    
    # Evaluate answers
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Evaluating answers...", total=None)
        
        try:
            evaluator = QuizEvaluator()
            result = evaluator.evaluate(quiz, user_answers, generate_explanations=True)
            progress.update(task, completed=True)
        except Exception as e:
            console.print(f"[red]Error evaluating quiz: {e}[/red]")
            raise typer.Exit(1)
    
    # Save to database
    import json
    with get_session() as session:
        quiz_history = QuizHistory(
            topic=quiz.topic,
            difficulty=quiz.difficulty,
            quiz_data=quiz.model_dump_json(),
            score=result.score,
            user_answers=json.dumps([ans.selected_answer for ans in user_answers]),
            provider_used=provider_info['provider'],
        )
        session.add(quiz_history)
        session.commit()
        saved_id = quiz_history.id
    
    # Display results
    console.print()
    console.print(Panel(
        f"[bold]Score: {result.score}/{result.total} ({result.percentage}%)[/bold]",
        title="Results",
        border_style="blue",
    ))
    console.print()
    
    # Show detailed results
    for detail in result.details:
        if detail.is_correct:
            icon = "✓"
            color = "green"
        else:
            icon = "✗"
            color = "red"
        
        console.print(f"[{color}]{icon} Question {detail.question_index + 1}[/{color}]")
        console.print(f"[dim]{detail.question_text}[/dim]")
        console.print(f"Your answer: {detail.user_answer}")
        console.print(f"Correct answer: {detail.correct_answer}")
        console.print(f"[italic]{detail.explanation}[/italic]")
        console.print()
    
    console.print(f"[dim]Quiz saved with ID: {saved_id}. Use 'quiz-builder review {saved_id}' to review later.[/dim]")


@app.command("info")
def show_info():
    """
    Show system information and active provider.
    
    Example:
        $ quiz-builder info
    """
    provider_info = get_provider_info()
    
    table = Table(title="Quiz Builder System Info")
    table.add_column("Property", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Provider", provider_info["provider"])
    table.add_row("Status", provider_info["status"])
    
    if "model" in provider_info:
        table.add_row("Model", provider_info["model"])
    
    if "region" in provider_info:
        table.add_row("AWS Region", provider_info["region"])
    
    table.add_row("Details", provider_info.get("details", "N/A"))
    
    console.print(table)


@app.command("test")
def test_providers():
    """
    Test LLM provider connectivity.
    
    Example:
        $ quiz-builder test
    """
    console.print("[bold]Testing LLM provider connectivity...[/bold]\n")
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Testing provider...", total=None)
        
        try:
            generator = QuizGenerator()
            quiz = generator.generate("Test Topic", use_rag=False)
            progress.update(task, completed=True)
            
            console.print(f"[green]✓ Provider {generator.provider.provider_name} is working[/green]")
            console.print(f"Generated test quiz with {len(quiz.questions)} questions")
        
        except Exception as e:
            progress.update(task, completed=True)
            console.print(f"[red]✗ Provider test failed: {e}[/red]")
            raise typer.Exit(1)


@app.command("history")
def show_history(
    limit: int = typer.Option(10, "--limit", "-n", help="Number of quizzes to show"),
):
    """
    Show past quiz history.
    
    Displays a table of previously completed quizzes with scores and timestamps.
    
    Example:
        $ quiz-builder history
        $ quiz-builder history --limit 20
    """
    init_db()
    
    from sqlmodel import select
    with get_session() as session:
        statement = select(QuizHistory).order_by(
            QuizHistory.created_at.desc()
        ).limit(limit)
        quizzes = list(session.exec(statement))
        
        if not quizzes:
            console.print("[yellow]No quiz history found. Generate a quiz to get started![/yellow]")
            return
        
        table = Table(title=f"Quiz History (Last {len(quizzes)} Quizzes)")
        table.add_column("ID", style="cyan", justify="right")
        table.add_column("Topic", style="green")
        table.add_column("Score", style="magenta")
        table.add_column("Date", style="dim")
        table.add_column("Provider", style="blue")
        
        for quiz in quizzes:
            score_display = f"{quiz.score}/5" if quiz.score is not None else "Not completed"
            table.add_row(
                str(quiz.id),
                quiz.topic,
                score_display,
                quiz.created_at.strftime("%Y-%m-%d %H:%M"),
                quiz.provider_used or "Unknown",
            )
        
        console.print(table)
        console.print(f"\n[dim]Tip: Use 'quiz-builder review <ID>' to see detailed results[/dim]")


@app.command("review")
def review_quiz(
    quiz_id: int = typer.Argument(..., help="Quiz ID to review"),
):
    """
    Review a past quiz with detailed results.
    
    Shows all questions, user answers, correct answers, and AI-generated explanations.
    
    Example:
        $ quiz-builder review 1
    """
    init_db()
    
    with get_session() as session:
        quiz_record = session.get(QuizHistory, quiz_id)
        
        if not quiz_record:
            console.print(f"[red]Quiz with ID {quiz_id} not found.[/red]")
            raise typer.Exit(1)
        
        # Deserialize quiz data
        quiz = Quiz.model_validate_json(quiz_record.quiz_data)
        
        # Display header
        console.print()
        console.print(Panel(
            f"[bold]{quiz.topic}[/bold]\n"
            f"Difficulty: [yellow]{quiz.difficulty}[/yellow]\n"
            f"Date: {quiz_record.created_at.strftime('%Y-%m-%d %H:%M')}\n"
            f"Provider: {quiz_record.provider_used or 'Unknown'}\n"
            f"Score: [bold]{quiz_record.score or 'N/A'}/5[/bold]",
            title=f"Quiz Review - ID {quiz_id}",
            border_style="blue",
        ))
        console.print()
        
        # If no user answers, just show the quiz
        if not quiz_record.user_answers:
            console.print("[yellow]This quiz was not completed.[/yellow]\n")
            for i, question in enumerate(quiz.questions):
                console.print(f"[bold cyan]Question {i + 1}[/bold cyan]")
                console.print(f"{question.question}\n")
                for option in question.options:
                    color = "green" if option.label == question.correct_answer else "white"
                    console.print(f"  [{color}]{option.label}. {option.text}[/{color}]")
                console.print()
            return
        
        # Parse user answers
        import json
        user_answers = json.loads(quiz_record.user_answers)
        
        # Show each question with results
        for i, question in enumerate(quiz.questions):
            user_answer = user_answers[i] if i < len(user_answers) else None
            is_correct = user_answer == question.correct_answer if user_answer else None
            
            if is_correct is True:
                icon = "✓"
                color = "green"
            elif is_correct is False:
                icon = "✗"
                color = "red"
            else:
                icon = "○"
                color = "yellow"
            
            console.print(f"[{color}]{icon} Question {i + 1}[/{color}]")
            console.print(f"[bold]{question.question}[/bold]\n")
            
            for option in question.options:
                prefix = ""
                style = "white"
                
                if option.label == user_answer and option.label == question.correct_answer:
                    prefix = "→ "
                    style = "green bold"
                elif option.label == user_answer:
                    prefix = "→ "
                    style = "red"
                elif option.label == question.correct_answer:
                    prefix = "✓ "
                    style = "green"
                
                console.print(f"  [{style}]{prefix}{option.label}. {option.text}[/{style}]")
            
            console.print()


@app.command("stats")
def show_stats():
    """
    Show quiz performance statistics.
    
    Displays overall accuracy, difficulty breakdown, and recent performance trends.
    
    Example:
        $ quiz-builder stats
    """
    init_db()
    
    from sqlmodel import select
    with get_session() as session:
        statement = select(QuizHistory).where(QuizHistory.score.isnot(None))
        quizzes = list(session.exec(statement))
        
        if not quizzes:
            console.print("[yellow]No completed quizzes found. Take some quizzes to see stats![/yellow]")
            return
        
        # Calculate overall stats
        total_quizzes = len(quizzes)
        total_questions = total_quizzes * 5
        total_correct = sum(q.score for q in quizzes if q.score is not None)
        overall_accuracy = (total_correct / total_questions * 100) if total_questions > 0 else 0
        
        # Provider breakdown
        from collections import Counter
        provider_counts = Counter(q.provider_used for q in quizzes if q.provider_used)
        
        # Display stats
        console.print()
        console.print(Panel(
            f"[bold]Total Quizzes:[/bold] {total_quizzes}\n"
            f"[bold]Total Questions:[/bold] {total_questions}\n"
            f"[bold]Overall Accuracy:[/bold] {overall_accuracy:.1f}% ({total_correct}/{total_questions})",
            title="Quiz Statistics",
            border_style="blue",
        ))
        console.print()
        
        # Provider breakdown
        if provider_counts:
            table = Table(title="Quizzes by Provider")
            table.add_column("Provider", style="blue")
            table.add_column("Count", style="cyan", justify="right")
            
            for provider, count in provider_counts.most_common():
                table.add_row(provider, str(count))
            
            console.print(table)
            console.print()
        
        # Recent performance (last 5 quizzes)
        recent = quizzes[-5:] if len(quizzes) >= 5 else quizzes
        if recent:
            table = Table(title="Recent Performance")
            table.add_column("Topic", style="green")
            table.add_column("Score", style="magenta")
            table.add_column("Date", style="dim")
            
            for quiz in reversed(recent):
                table.add_row(
                    quiz.topic[:40] + "..." if len(quiz.topic) > 40 else quiz.topic,
                    f"{quiz.score}/5",
                    quiz.created_at.strftime("%Y-%m-%d"),
                )
            
            console.print(table)


@app.callback()
def main():
    """
    AI-Powered Knowledge Quiz Builder
    
    Generate educational quizzes using AI with RAG-enhanced factual accuracy.
    Supports Anthropic (primary) and AWS Bedrock (fallback) providers.
    """
    pass


if __name__ == "__main__":
    app()
