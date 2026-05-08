import json
from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.shortcuts import get_object_or_404


from .models import ProblemHistory
from .utils.solver import solve_problem
from .utils.reader_agent import ReaderAgent


def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('index')
    else:
        form = UserCreationForm()
    return render(request, 'register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('index')
    else:
        form = AuthenticationForm()
    return render(request, 'login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def index_view(request):
    history = ProblemHistory.objects.filter(user=request.user).order_by('-created_at')[:20]
    return render(request, 'index.html', {'history': history})


@csrf_exempt
@login_required
def solve_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    data = json.loads(request.body)
    problem_text = data.get('problem', '').strip()
    if not problem_text:
        return JsonResponse({'error': 'Vui lòng nhập đề bài'}, status=400)

    try:
        # Bước 1: Parse đề bằng AI (Gemini)
        api_key = settings.GEMINI_API_KEY
        reader = ReaderAgent(api_key=api_key)
        parsed = reader.parse_problem(problem_text).model_dump()

        # Bước 2: Giải toán
        result_str, explanation, figure_json, steps = solve_problem(parsed)

        if result_str is None:
            return JsonResponse({'error': 'Không thể giải bài toán'}, status=500)

        # Lưu lịch sử
        history_entry = ProblemHistory.objects.create(
            user=request.user,
            problem_text=problem_text,
            result_latex=result_str,
            solution_text=explanation,
            steps_json=json.dumps(steps, ensure_ascii=False),  # lưu danh sách bước
            figure_json=json.dumps(figure_json) if figure_json else ""  # lưu JSON Plotly
        )

        return JsonResponse({
            'id': history_entry.id,
            'result': result_str,
            'explanation': explanation,
            'figure_json': figure_json,
            'steps': steps       # mảng các bước [["Tiêu đề", "Nội dung"], ...]
        })

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def history_detail_api(request, history_id):
    try:
        entry = ProblemHistory.objects.get(id=history_id, user=request.user)
    except ProblemHistory.DoesNotExist:
        return JsonResponse({'error': 'Không tìm thấy lịch sử'}, status=404)

    data = {
        'id': entry.id,
        'result': entry.result_latex,
        'explanation': entry.solution_text,
        'steps': json.loads(entry.steps_json) if entry.steps_json else [],
        'figure_json': json.loads(entry.figure_json) if entry.figure_json else None,
        'problem_text': entry.problem_text,
    }
    return JsonResponse(data)

@csrf_exempt
@login_required
def delete_history_api(request, history_id):
    if request.method != 'DELETE':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    entry = get_object_or_404(ProblemHistory, id=history_id, user=request.user)
    entry.delete()
    return JsonResponse({'success': True})