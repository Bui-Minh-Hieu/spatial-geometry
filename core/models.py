from django.db import models
from django.contrib.auth.models import User

class ProblemHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    problem_text = models.TextField()
    result_latex = models.TextField(blank=True)
    solution_text = models.TextField(blank=True)
    steps_json = models.TextField(blank=True)        # lưu JSON danh sách các bước
    figure_json = models.TextField(blank=True)        # lưu JSON của Plotly figure
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.problem_text[:30]}"