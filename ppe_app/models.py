from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=[
        ('admin', 'Администратор'),
        ('client', 'Клиент')
    ], default='client')
    organization = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.role}"


class DetectionModel(models.Model):
    name = models.CharField(max_length=100)
    model_id = models.CharField(max_length=100)
    api_key = models.CharField(max_length=100)
    version = models.CharField(max_length=50)
    is_active = models.BooleanField(default=False)
    upload_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Модель распознавания'
        verbose_name_plural = 'Модели распознавания'

    def __str__(self):
        return self.name


class DetectionImage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    original_image = models.ImageField(upload_to='uploads/%Y/%m/%d/')
    processed_image = models.ImageField(upload_to='results/%Y/%m/%d/', blank=True, null=True)
    upload_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Изображение для распознавания'
        verbose_name_plural = 'Изображения для распознавания'

    def __str__(self):
        return f"Изображение {self.id} от {self.user.username}"


class DetectionResult(models.Model):
    image = models.OneToOneField(DetectionImage, on_delete=models.CASCADE, related_name='result')
    persons_detected = models.IntegerField(default=0)
    with_mask = models.IntegerField(default=0)
    without_mask = models.IntegerField(default=0)
    confidence = models.FloatField(default=0.0)
    processing_time = models.FloatField(default=0.0)
    raw_results = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Результат распознавания'
        verbose_name_plural = 'Результаты распознавания'

    def __str__(self):
        return f"Результат для изображения {self.image.id}"


class Feedback(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    detection_result = models.ForeignKey(DetectionResult, on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, str(i)) for i in range(1, 6)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Обратная связь'
        verbose_name_plural = 'Обратная связь'


class UserStatistics(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    total_images_processed = models.IntegerField(default=0)
    total_persons_detected = models.IntegerField(default=0)
    total_with_mask = models.IntegerField(default=0)
    total_without_mask = models.IntegerField(default=0)
    last_activity = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Статистика пользователя'
        verbose_name_plural = 'Статистика пользователей'

    def __str__(self):
        return f"Статистика {self.user.username}"