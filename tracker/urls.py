from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('groups/create/', views.create_group, name='create_group'),
    path('groups/<int:group_id>/', views.group_detail, name='group_detail'),
    path('students/<int:student_id>/', views.student_detail, name='student_detail'),
    path('students/<int:student_id>/delete/', views.delete_student, name='delete_student'),
    path('students/<int:student_id>/pin/', views.pin_student, name='pin_student'),
    path('groups/<int:group_id>/export/', views.export_group, name='export_group'),
    path('groups/<int:group_id>/rename/', views.rename_group, name='rename_group'),
    path('groups/<int:group_id>/delete/', views.delete_group, name='delete_group'),
    path('admin-panel/users/', views.admin_users, name='admin_users'),
    path('admin-panel/users/<int:user_id>/delete/', views.delete_user, name='delete_user'),
    path('admin-panel/users/<int:user_id>/reset-password/', views.reset_user_password, name='reset_user_password'),
    path('admin-panel/stats/', views.platform_stats, name='platform_stats'),
]