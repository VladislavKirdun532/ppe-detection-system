import os
import json
import cv2
import numpy as np
from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth import login
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.core.files.storage import default_storage
from django.core.files.base import ContentFile
from .models import *
from .forms import *
from inference_sdk import InferenceHTTPClient
from PIL import Image
import base64
import io


def is_admin(user):
    try:
        return user.userprofile.role == 'admin'
    except:
        return False


def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()

            # Создаем статистику для пользователя
            UserStatistics.objects.create(user=user)

            login(request, user)
            return redirect('index')
    else:
        form = CustomUserCreationForm()
    return render(request, 'register.html', {'form': form})


def index(request):
    return render(request, 'index.html')


@login_required
def detection_interface(request):
    if request.method == 'POST':
        form = ImageUploadForm(request.POST, request.FILES)
        if form.is_valid():
            # Сохраняем изображение
            image_file = request.FILES['image']
            detection_image = DetectionImage.objects.create(
                user=request.user,
                original_image=image_file
            )

            # Обрабатываем изображение
            result = process_image(detection_image)

            return redirect('results', result_id=result.id)
    else:
        form = ImageUploadForm()

    return render(request, 'detection_interface.html', {'form': form})


def process_image(detection_image):
    try:
        # Инициализация клиента Roboflow
        CLIENT = InferenceHTTPClient(
            api_url="https://serverless.roboflow.com",
            api_key=settings.ROBOFLOW_API_KEY
        )

        # Получаем путь к изображению
        original_path = detection_image.original_image.path

        # ВАЖНО: Не используем временный файл, а передаем путь напрямую
        # Roboflow SDK умеет работать с путями

        print("\n" + "=" * 80)
        print("НАЧАЛО ОБРАБОТКИ ИЗОБРАЖЕНИЯ")
        print("=" * 80)
        print(f"Путь к изображению: {original_path}")

        # Выполняем распознавание напрямую по пути
        start_time = datetime.now()

        try:
            # Пытаемся передать путь как строку
            result = CLIENT.infer(original_path, model_id=settings.ROBOFLOW_MODEL_ID)
        except Exception as e:
            print(f"Ошибка при передаче пути: {e}")
            print("Пробуем альтернативный метод...")

            # Альтернативный метод - читаем файл и передаем bytes
            with open(original_path, 'rb') as f:
                image_bytes = f.read()
                result = CLIENT.infer(image_bytes, model_id=settings.ROBOFLOW_MODEL_ID)

        processing_time = (datetime.now() - start_time).total_seconds()

        # Анализируем результаты
        predictions = result.get('predictions', [])

        print(f"\nВсего предсказаний: {len(predictions)}")
        print("-" * 80)

        persons_detected = 0
        with_mask = 0
        without_mask = 0
        confidence_sum = 0

        for i, pred in enumerate(predictions):
            class_name = pred.get('class', '')
            confidence = pred.get('confidence', 0)
            x = pred.get('x', 0)
            y = pred.get('y', 0)

            print(f"{i + 1}. Класс: '{class_name}'")
            print(f"   Уверенность: {confidence:.2f}")

            # ЛОГИКА ПОДСЧЕТА ДЛЯ ВАШИХ КЛАССОВ:

            # Класс 1: "==============================" = лицо БЕЗ маски
            if class_name == "==============================":
                persons_detected += 1
                without_mask += 1
                confidence_sum += confidence
                print(f"   -> БЕЗ МАСКИ")

            # Класс 2: "Mask Wearing - v18 V3-augmented5x-FAST" = лицо С маской
            elif class_name == "Mask Wearing - v18 V3-augmented5x-FAST":
                persons_detected += 1
                with_mask += 1
                confidence_sum += confidence
                print(f"   -> С МАСКОЙ")

            # На всякий случай - если будут другие классы
            elif 'mask' in class_name.lower() or 'wearing' in class_name.lower():
                persons_detected += 1
                with_mask += 1
                confidence_sum += confidence
                print(f"   -> С МАСКОЙ (по ключевым словам)")

            elif 'person' in class_name.lower() or 'face' in class_name.lower():
                persons_detected += 1
                without_mask += 1
                confidence_sum += confidence
                print(f"   -> БЕЗ МАСКИ (человек/лицо)")

            else:
                persons_detected += 1
                without_mask += 1
                confidence_sum += confidence
                print(f"   -> БЕЗ МАСКИ (другой класс)")

        print("\n" + "-" * 80)
        print(f"ИТОГОВАЯ СТАТИСТИКА:")
        print(f"  Всего лиц: {persons_detected}")
        print(f"  С масками: {with_mask}")
        print(f"  Без масок: {without_mask}")

        if persons_detected > 0:
            avg_confidence = confidence_sum / persons_detected
            print(f"  Средняя уверенность: {avg_confidence:.2f}")
        else:
            avg_confidence = 0
            print(f"  Средняя уверенность: 0")

        print(f"  Время обработки: {processing_time:.2f} сек")
        print("=" * 80 + "\n")

        # Создаем результат распознавания
        detection_result = DetectionResult.objects.create(
            image=detection_image,
            persons_detected=persons_detected,
            with_mask=with_mask,
            without_mask=without_mask,
            confidence=avg_confidence,
            processing_time=processing_time,
            raw_results=result
        )

        # Обновляем статистику пользователя
        stats, created = UserStatistics.objects.get_or_create(user=detection_image.user)
        stats.total_images_processed += 1
        stats.total_persons_detected += persons_detected
        stats.total_with_mask += with_mask
        stats.total_without_mask += without_mask
        stats.save()

        # Создаем обработанное изображение с рамками
        success = create_annotated_image(detection_image, result)
        print(f"Создание аннотированного изображения: {'УСПЕХ' if success else 'ОШИБКА'}")

        return detection_result

    except Exception as e:
        print(f"Error processing image: {str(e)}")
        import traceback
        traceback.print_exc()
        # Создаем результат с ошибкой
        return DetectionResult.objects.create(
            image=detection_image,
            persons_detected=0,
            with_mask=0,
            without_mask=0,
            confidence=0.0,
            processing_time=0.0,
            raw_results={'error': str(e)}
        )


def create_annotated_image(detection_image, result):
    try:
        from PIL import Image, ImageDraw, ImageFont
        import io

        # Открываем изображение через PIL
        img_path = detection_image.original_image.path
        img = Image.open(img_path)

        if img.mode != 'RGB':
            img = img.convert('RGB')

        img_width, img_height = img.size
        draw = ImageDraw.Draw(img)

        # Пытаемся загрузить шрифт
        try:
            font = ImageFont.truetype("arial.ttf", 16)
        except:
            try:
                font = ImageFont.truetype("arialbd.ttf", 16)
            except:
                font = ImageFont.load_default()

        # Рисуем рамки для каждого обнаруженного объекта
        predictions = result.get('predictions', [])

        for i, pred in enumerate(predictions):
            x = int(pred.get('x', 0))
            y = int(pred.get('y', 0))
            width = int(pred.get('width', 0))
            height = int(pred.get('height', 0))

            if width > 0 and height > 0:
                x1 = max(0, x - width // 2)
                y1 = max(0, y - height // 2)
                x2 = min(img_width, x + width // 2)
                y2 = min(img_height, y + height // 2)

                # Определяем цвет и текст по классу
                class_name = pred.get('class', '')
                confidence = pred.get('confidence', 0)

                # ЦВЕТА ДЛЯ ВАШИХ КЛАССОВ:
                if class_name == "==============================":
                    color = (255, 0, 0)  # Красный - БЕЗ маски
                    label = f"Без маски: {confidence:.2f}"
                elif class_name == "Mask Wearing - v18 V3-augmented5x-FAST":
                    color = (0, 255, 0)  # Зеленый - С маской
                    label = f"С маской: {confidence:.2f}"
                elif 'mask' in class_name.lower() or 'wearing' in class_name.lower():
                    color = (0, 255, 0)  # Зеленый - с маской
                    label = f"Маска: {confidence:.2f}"
                else:
                    color = (255, 255, 0)  # Желтый - другой
                    label = f"Объект: {confidence:.2f}"

                # Рисуем прямоугольник
                draw.rectangle([x1, y1, x2, y2], outline=color, width=3)

                # Добавляем текст
                try:
                    # Получаем размер текста
                    bbox = draw.textbbox((0, 0), label, font=font)
                    text_width = bbox[2] - bbox[0]
                    text_height = bbox[3] - bbox[1]

                    # Рисуем фон для текста
                    draw.rectangle(
                        [x1, y1 - text_height - 5, x1 + text_width, y1],
                        fill=color
                    )

                    # Добавляем текст
                    draw.text(
                        (x1, y1 - text_height),
                        label,
                        fill=(255, 255, 255),  # Белый текст
                        font=font
                    )
                except:
                    # Простой текст если не удалось с фоном
                    draw.text((x1, y1 - 20), label, fill=color)

        # Сохраняем обработанное изображение
        buffer = io.BytesIO()
        img.save(buffer, format='JPEG', quality=85)
        buffer.seek(0)

        file_name = f'result_{detection_image.id}.jpg'

        from django.core.files.base import ContentFile
        detection_image.processed_image.save(
            file_name,
            ContentFile(buffer.read()),
            save=True
        )

        print(f"Аннотированное изображение сохранено: {file_name}")
        return True

    except Exception as e:
        print(f"Ошибка при создании изображения: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


@login_required
def results_view(request, result_id):
    result = get_object_or_404(DetectionResult, id=result_id)

    if request.method == 'POST':
        feedback_form = FeedbackForm(request.POST)
        if feedback_form.is_valid():
            feedback = feedback_form.save(commit=False)
            feedback.user = request.user
            feedback.detection_result = result
            feedback.save()
            return redirect('results', result_id=result_id)
    else:
        feedback_form = FeedbackForm()

    # Получаем все отзывы для этого результата
    feedbacks = Feedback.objects.filter(detection_result=result)

    context = {
        'result': result,
        'image': result.image,
        'feedback_form': feedback_form,
        'feedbacks': feedbacks,
    }
    return render(request, 'results.html', context)


@login_required
@user_passes_test(is_admin)
def admin_panel(request):
    # Статистика
    total_users = User.objects.count()
    total_images = DetectionImage.objects.count()
    total_results = DetectionResult.objects.count()

    # Последние изображения
    recent_images = DetectionImage.objects.order_by('-upload_date')[:5]

    # Статистика по пользователям
    user_stats = UserStatistics.objects.all()

    # Модели
    models = DetectionModel.objects.all()

    # Последние отзывы
    recent_feedbacks = Feedback.objects.order_by('-created_at')[:5]

    context = {
        'total_users': total_users,
        'total_images': total_images,
        'total_results': total_results,
        'recent_images': recent_images,
        'user_stats': user_stats,
        'models': models,
        'recent_feedbacks': recent_feedbacks,
        'settings': settings,  # Добавляем settings в контекст
    }

    return render(request, 'admin_panel.html', context)


@login_required
@user_passes_test(is_admin)
def update_model(request, model_id):
    model = get_object_or_404(DetectionModel, id=model_id)

    if request.method == 'POST':
        # Деактивируем все модели
        DetectionModel.objects.update(is_active=False)
        # Активируем выбранную модель
        model.is_active = True
        model.save()

        # Обновляем настройки в settings.py
        update_settings_model(model)

    return redirect('admin_panel')


def update_settings_model(model):
    # Здесь должна быть логика обновления настроек модели
    # В реальном приложении это может быть сложнее
    pass


@login_required
def user_statistics(request):
    stats, created = UserStatistics.objects.get_or_create(user=request.user)

    # Получаем историю обработки пользователя
    user_results = DetectionResult.objects.filter(
        image__user=request.user
    ).order_by('-created_at')[:20]

    context = {
        'stats': stats,
        'recent_results': user_results,
    }

    return render(request, 'user_statistics.html', context)


def api_process_image(request):
    if request.method == 'POST' and request.FILES.get('image'):
        try:
            # Создаем запись изображения
            image_file = request.FILES['image']
            detection_image = DetectionImage.objects.create(
                user=request.user if request.user.is_authenticated else None,
                original_image=image_file
            )

            # Обрабатываем изображение
            result = process_image(detection_image)

            return JsonResponse({
                'success': True,
                'result_id': result.id,
                'persons_detected': result.persons_detected,
                'with_mask': result.with_mask,
                'without_mask': result.without_mask,
                'confidence': result.confidence,
                'processing_time': result.processing_time,
                'processed_image_url': detection_image.processed_image.url if detection_image.processed_image else None
            })

        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    return JsonResponse({'success': False, 'error': 'No image provided'})


from django.core.paginator import Paginator
from django.contrib.auth.models import User


@login_required
@user_passes_test(is_admin)
def admin_feedback(request):
    """Просмотр отзывов пользователей для администратора"""
    # Получаем все отзывы
    feedbacks = Feedback.objects.all().order_by('-created_at')

    # Фильтрация по рейтингу
    rating_filter = request.GET.get('rating')
    if rating_filter:
        feedbacks = feedbacks.filter(rating=rating_filter)

    # Фильтрация по пользователю
    user_filter = request.GET.get('user')
    if user_filter:
        feedbacks = feedbacks.filter(user_id=user_filter)

    # Пагинация
    paginator = Paginator(feedbacks, 10)  # 10 отзывов на странице
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)

    # Средний рейтинг
    if feedbacks.exists():
        avg_rating = feedbacks.aggregate(models.Avg('rating'))['rating__avg']
    else:
        avg_rating = 0

    # Все пользователи для фильтра
    all_users = User.objects.all()

    context = {
        'feedbacks': page_obj,
        'avg_rating': avg_rating,
        'all_users': all_users,
    }

    return render(request, 'admin_feedback.html', context)


