from django import forms
from django.conf import settings
from PIL import Image

from .models import CellImage, CellImageCollection

class CellImageForm(forms.Form):
    title = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    uploaded_image = forms.ImageField(
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control upload-input',
            'accept': '.jpg,.jpeg,.png,.tif,.tiff',
        })
    )

    def clean_uploaded_image(self):
        uploaded = self.cleaned_data['uploaded_image']
        if uploaded.size > getattr(settings, 'MAX_IMAGE_UPLOAD_SIZE', 10 * 1024 * 1024):
            raise forms.ValidationError('Uploaded image must be 10 MB or smaller.')
        try:
            uploaded.seek(0)
            with Image.open(uploaded) as image:
                image.verify()
                if getattr(image, 'width', 0) * getattr(image, 'height', 0) > getattr(
                    settings, 'MAX_IMAGE_PIXELS', 40_000_000
                ):
                    raise forms.ValidationError('Uploaded image dimensions are too large.')
        except (OSError, Image.DecompressionBombError) as error:
            raise forms.ValidationError('The uploaded file is not a valid image.') from error
        finally:
            uploaded.seek(0)
        return uploaded


class CellImageTitleForm(forms.ModelForm):
    class Meta:
        model = CellImage
        fields = ('title',)
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
        }


class CellImageCollectionForm(forms.ModelForm):
    class Meta:
        model = CellImageCollection
        fields = ('title', 'images')
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'images': forms.SelectMultiple(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['images'].queryset = CellImage.objects.filter(
            user=user,
        ).order_by('-pk')