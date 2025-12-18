from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('register/', views.register_view, name='register'),
    path('detection/', views.detection_interface, name='detection_interface'),
    path('results/<int:result_id>/', views.results_view, name='results'),
    path('admin-panel/', views.admin_panel, name='admin_panel'),
    path('admin-feedback/', views.admin_feedback, name='admin_feedback'),
    path('update-model/<int:model_id>/', views.update_model, name='update_model'),
    path('statistics/', views.user_statistics, name='user_statistics'),
    path('api/process-image/', views.api_process_image, name='api_process_image'),
]