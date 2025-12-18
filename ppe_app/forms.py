from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Feedback, DetectionModel, UserProfile


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    # УДАЛИТЕ поле role
    organization = forms.CharField(max_length=100, required=False, label='Организация (необязательно)')

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2', 'organization')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            # ВСЕГДА создаем как клиента
            profile = UserProfile.objects.create(
                user=user,
                role='client',  # ТОЛЬКО КЛИЕНТ
                organization=self.cleaned_data.get('organization', '')
            )
        return user


class ImageUploadForm(forms.Form):
    image = forms.ImageField(
        label='Выберите изображение',
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*'
        })
    )


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(choices=[(i, str(i)) for i in range(1, 6)], attrs={'class': 'form-select'}),
            'comment': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }


class ModelSettingsForm(forms.ModelForm):
    class Meta:
        model = DetectionModel
        fields = ['name', 'model_id', 'api_key', 'version', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'model_id': forms.TextInput(attrs={'class': 'form-control'}),
            'api_key': forms.TextInput(attrs={'class': 'form-control'}),
            'version': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }