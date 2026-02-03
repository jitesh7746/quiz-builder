"""
Streamlit UI for Quiz Builder.

Multi-page application for generating quizzes, viewing history,
and analyzing performance.
"""
from dotenv import load_dotenv
from pathlib import Path
load_dotenv(dotenv_path=Path(__file__).resolve().parents[3] / ".env")

import streamlit as st
from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="AI Quiz Builder",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .stButton>button {
        width: 100%;
    }
    .correct-answer {
        background-color: #d4edda;
        border-left: 4px solid #28a745;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .incorrect-answer {
        background-color: #f8d7da;
        border-left: 4px solid #dc3545;
        padding: 1rem;
        margin: 0.5rem 0;
    }
    .quiz-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 1.5rem;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize database
from quiz_builder.database import init_db
init_db()

# Title
st.markdown('<h1 class="main-header">🎓 AI-Powered Quiz Builder</h1>', unsafe_allow_html=True)

# Sidebar navigation
st.sidebar.title("Navigation")
page = st.sidebar.radio(
    "Go to",
    ["🏠 Generate Quiz", "📚 Quiz History", "📊 Statistics"],
    label_visibility="collapsed"
)

# Provider info in sidebar
from quiz_builder.providers import get_provider_info
provider_info = get_provider_info()
st.sidebar.divider()
st.sidebar.subheader("System Info")
st.sidebar.info(f"""
**Provider:** {provider_info['provider']}  
**Status:** {provider_info['status']}  
{f"**Model:** {provider_info.get('model', 'N/A')}" if 'model' in provider_info else ""}
""")

# Route to appropriate page
if page == "🏠 Generate Quiz":
    import streamlit as st_gen
    from quiz_builder.services import QuizGenerator, QuizEvaluator
    from quiz_builder.models import UserAnswer
    from quiz_builder.database import get_session
    from quiz_builder.models import QuizHistory
    import json
    
    st.header("Generate New Quiz")
    
    # Initialize session state
    if 'quiz' not in st.session_state:
        st.session_state.quiz = None
    if 'user_answers' not in st.session_state:
        st.session_state.user_answers = {}
    if 'submitted' not in st.session_state:
        st.session_state.submitted = False
    if 'result' not in st.session_state:
        st.session_state.result = None
    
    # Quiz generation form
    if st.session_state.quiz is None:
        with st.form(key="quiz_generation_form"):
            col1, col2 = st.columns([3, 1])
            
            with col1:
                topic = st.text_input(
                    "Enter a topic for your quiz:",
                    placeholder="e.g., Photosynthesis, Neural Networks, Ancient Rome"
                )
            
            with col2:
                st.write("")  # Spacing
                st.write("")  # Spacing
                use_rag = st.checkbox("Use Wikipedia RAG", value=True)
            
            submit_button = st.form_submit_button("🎯 Generate Quiz", type="primary")
            
        if submit_button:
            if topic and topic.strip():
                with st.spinner(f"Generating quiz on '{topic}'..."):
                    try:
                        generator = QuizGenerator()
                        quiz = generator.generate(topic, use_rag=use_rag)
                        st.session_state.quiz = quiz
                        st.session_state.user_answers = {}
                        st.session_state.submitted = False
                        st.session_state.result = None
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error: {e}")
            else:
                st.error("Please enter a topic!")
    
    # Display quiz
    if st.session_state.quiz is not None and not st.session_state.submitted:
        quiz = st.session_state.quiz
        st.success(f"✅ Quiz: **{quiz.topic}**")
        st.divider()
        
        for i, question in enumerate(quiz.questions):
            st.markdown(f"### Question {i + 1} of 5")
            st.write(question.question)
            options = [f"{opt.label}. {opt.text}" for opt in question.options]
            selected = st.radio("Select:", options, key=f"q_{i}", index=None, label_visibility="collapsed")
            if selected:
                st.session_state.user_answers[i] = selected[0]
            st.divider()
        
        if st.button("📝 Submit", type="primary"):
            if len(st.session_state.user_answers) == 5:
                with st.spinner("Evaluating your answers..."):
                    user_answers = [UserAnswer(question_index=idx, selected_answer=ans) for idx, ans in st.session_state.user_answers.items()]
                    evaluator = QuizEvaluator()
                    result = evaluator.evaluate(quiz, user_answers, generate_explanations=True)
                    st.session_state.result = result
                    st.session_state.submitted = True
                    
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
                st.rerun()
            else:
                st.error("Please answer all questions!")
    
    # Display results
    if st.session_state.submitted and st.session_state.result:
        result = st.session_state.result
        st.success(f"Score: {result.score}/{result.total} ({result.percentage}%)")
        st.divider()
        for detail in result.details:
            if detail.is_correct:
                st.success(f"✓ Q{detail.question_index + 1}: {detail.explanation}")
            else:
                st.error(f"✗ Q{detail.question_index + 1}: {detail.explanation}")
        if st.button("🔄 New Quiz"):
            for key in ['quiz', 'user_answers', 'submitted', 'result']:
                st.session_state.pop(key, None)
            st.rerun()

elif page == "📚 Quiz History":
    from sqlmodel import select
    from quiz_builder.models import Quiz, QuizHistory
    from quiz_builder.database import get_session
    import json
    
    st.header("📚 Quiz History")
    with get_session() as session:
        statement = select(QuizHistory).order_by(QuizHistory.created_at.desc()).limit(20)
        quiz_records = list(session.exec(statement))
        quizzes = [{'id': q.id, 'topic': q.topic, 'score': q.score, 'created_at': q.created_at, 'provider_used': q.provider_used, 'quiz_data': q.quiz_data, 'user_answers': q.user_answers, 'difficulty': q.difficulty} for q in quiz_records]
    
    if not quizzes:
        st.info("No history yet!")
    else:
        for q in quizzes:
            with st.expander(f"{q['topic']} - {q['score']}/5 - {q['created_at'].strftime('%Y-%m-%d %H:%M')}"):
                col1, col2, col3 = st.columns(3)
                col1.metric("Score", f"{q['score']}/5")
                col2.metric("Accuracy", f"{(q['score']/5*100):.0f}%")
                col3.metric("Provider", q['provider_used'])
                
                st.write(f"**Difficulty:** {q['difficulty']}")
                st.divider()
                
                # Parse quiz data and user answers
                quiz = Quiz.model_validate_json(q['quiz_data'])
                user_answers_list = json.loads(q['user_answers']) if q['user_answers'] else []
                
                # Display each question with results
                for i, question in enumerate(quiz.questions):
                    user_answer = user_answers_list[i] if i < len(user_answers_list) else None
                    is_correct = user_answer == question.correct_answer if user_answer else False
                    
                    if is_correct:
                        st.success(f"**✓ Question {i + 1}** - Correct")
                    else:
                        st.error(f"**✗ Question {i + 1}** - Incorrect")
                    
                    st.write(f"*{question.question}*")
                    
                    # Display options
                    for opt in question.options:
                        if opt.label == user_answer and opt.label == question.correct_answer:
                            st.success(f"→ **{opt.label}. {opt.text}** ✓ (Your answer - Correct!)")
                        elif opt.label == user_answer:
                            st.error(f"→ **{opt.label}. {opt.text}** (Your answer)")
                        elif opt.label == question.correct_answer:
                            st.success(f"✓ **{opt.label}. {opt.text}** (Correct answer)")
                        else:
                            st.write(f"{opt.label}. {opt.text}")
                    
                    st.write("")  # Add spacing

elif page == "📊 Statistics":
    from sqlmodel import select
    from quiz_builder.models import QuizHistory
    from quiz_builder.database import get_session
    import plotly.graph_objects as go
    import plotly.express as px
    from collections import Counter
    
    st.header("📊 Statistics")
    with get_session() as session:
        statement = select(QuizHistory).where(QuizHistory.score.isnot(None))
        quiz_records = list(session.exec(statement))
        quizzes = [{'score': q.score, 'created_at': q.created_at, 'provider_used': q.provider_used, 'topic': q.topic} for q in quiz_records]
    
    if not quizzes:
        st.info("No stats yet!")
    else:
        total = len(quizzes)
        correct = sum(q['score'] for q in quizzes)
        accuracy = (correct / (total * 5) * 100) if total > 0 else 0
        
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Quizzes", total)
        col2.metric("Total Questions", total * 5)
        col3.metric("Overall Accuracy", f"{accuracy:.1f}%")
        col4.metric("Avg Score", f"{correct/total:.1f}/5" if total > 0 else "0/5")
        
        st.divider()
        
        # Recent performance table
        st.subheader("📋 Recent Performance (Last 10)")
        recent = sorted(quizzes, key=lambda q: q['created_at'], reverse=True)[:10]
        data = []
        for quiz in recent:
            data.append({
                "Topic": quiz['topic'],
                "Score": f"{quiz['score']}/5",
                "Accuracy": f"{(quiz['score'] / 5 * 100):.0f}%",
                "Date": quiz['created_at'].strftime("%Y-%m-%d %H:%M"),
                "Provider": quiz['provider_used'] or "Unknown"
            })
        st.dataframe(data, use_container_width=True)
        
        st.divider()
        
        # Charts in two columns
        col1, col2 = st.columns(2)
        
        with col1:
            # Performance over time
            st.subheader("📈 Performance Over Time")
            from datetime import datetime
            
            # Sort quizzes by date and create labels
            sorted_quizzes = sorted(quizzes, key=lambda q: q['created_at'])
            quiz_labels = []
            accuracies = []
            
            for i, q in enumerate(sorted_quizzes, 1):
                created_at = q['created_at']
                # Format: "Quiz #1\nFeb 2, 2:30 PM"
                if isinstance(created_at, str):
                    created_at = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                label = f"Quiz #{i}\n{created_at.strftime('%b %d, %I:%M %p')}"
                quiz_labels.append(label)
                accuracies.append(q['score'] / 5 * 100)
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=quiz_labels,
                y=accuracies,
                mode='lines+markers',
                name='Accuracy',
                line=dict(color='#1f77b4', width=3),
                marker=dict(size=8),
                hovertemplate='<b>%{x}</b><br>Accuracy: %{y:.1f}%<extra></extra>'
            ))
            fig.update_layout(
                xaxis_title="Quiz Timeline",
                yaxis_title="Accuracy (%)",
                yaxis_range=[0, 100],
                hovermode='x unified',
                height=400,
                xaxis={'tickangle': -45}
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Provider distribution
            st.subheader("🔧 Quizzes by Provider")
            provider_counts = Counter(q['provider_used'] for q in quizzes if q['provider_used'])
            
            fig = px.pie(
                values=list(provider_counts.values()),
                names=list(provider_counts.keys()),
                hole=0.4
            )
            fig.update_traces(textposition='inside', textinfo='percent+label')
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)
        
        st.divider()
        
        # Second row of charts
        col1, col2 = st.columns(2)
        
        with col1:
            # Score distribution
            st.subheader("📊 Score Distribution")
            scores = [q['score'] for q in quizzes]
            score_counts = Counter(scores)
            
            fig = go.Figure(data=[
                go.Bar(
                    x=list(range(6)),
                    y=[score_counts.get(i, 0) for i in range(6)],
                    marker_color=['#d32f2f', '#f57c00', '#fbc02d', '#7cb342', '#388e3c', '#1976d2']
                )
            ])
            fig.update_layout(
                xaxis_title="Score (out of 5)",
                yaxis_title="Number of Quizzes",
                xaxis=dict(tickmode='linear', tick0=0, dtick=1),
                height=400
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Top topics
            st.subheader("🎯 Top Topics")
            topic_stats = {}
            for quiz in quizzes:
                if quiz['topic'] not in topic_stats:
                    topic_stats[quiz['topic']] = {'count': 0, 'total_score': 0}
                topic_stats[quiz['topic']]['count'] += 1
                topic_stats[quiz['topic']]['total_score'] += quiz['score']
            
            sorted_topics = sorted(topic_stats.items(), key=lambda x: x[1]['count'], reverse=True)[:10]
            topics = [t[:30] + '...' if len(t) > 30 else t for t, _ in sorted_topics]
            counts = [stats['count'] for _, stats in sorted_topics]
            
            fig = go.Figure(data=[
                go.Bar(
                    x=counts,
                    y=topics,
                    orientation='h',
                    marker_color='#1f77b4'
                )
            ])
            fig.update_layout(
                xaxis_title="Number of Quizzes",
                yaxis_title="Topic",
                height=400,
                margin=dict(l=150, r=20, t=40, b=40)
            )
            st.plotly_chart(fig, use_container_width=True)

