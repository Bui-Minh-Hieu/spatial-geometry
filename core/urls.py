from django.urls import path
from . import views

urlpatterns = [
    path('', views.index_view, name='index'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('api/solve/', views.solve_api, name='solve_api'),
    path('api/history/<int:history_id>/', views.history_detail_api, name='history_detail_api'),
    path('api/history/<int:history_id>/delete/', views.delete_history_api, name='delete_history_api'),
]