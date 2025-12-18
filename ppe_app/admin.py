from django.contrib import admin
from .models import *

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'organization')
    search_fields = ('user__username', 'organization')

@admin.register(DetectionModel)
class DetectionModelAdmin(admin.ModelAdmin):
    list_display = ('name', 'model_id', 'version', 'is_active', 'upload_date')
    list_filter = ('is_active', 'upload_date')
    search_fields = ('name', 'model_id')

@admin.register(DetectionImage)
class DetectionImageAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'upload_date')
    list_filter = ('upload_date', 'user')
    search_fields = ('user__username',)

@admin.register(DetectionResult)
class DetectionResultAdmin(admin.ModelAdmin):
    list_display = ('id', 'persons_detected', 'with_mask', 'without_mask', 'confidence', 'processing_time')
    list_filter = ('created_at',)
    search_fields = ('image__user__username',)

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('user', 'detection_result', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('user__username', 'comment')

@admin.register(UserStatistics)
class UserStatisticsAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_images_processed', 'total_persons_detected', 'last_activity')
    search_fields = ('user__username',)