from rest_framework import serializers
from django.urls import reverse
from django.conf import settings
from PIL import Image

from base.models import CellImage, CellImageCollection


class CellImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CellImage
        fields = (
            'id',
            'title',
            'uploaded_image',
            'processed_image',
            'cell_count',
            'average_area_px2',
            'measurements',
            'processing_time_ms',
        )
        read_only_fields = (
            'id',
            'processed_image',
            'cell_count',
            'average_area_px2',
            'measurements',
            'processing_time_ms',
        )

    def create(self, validated_data):
        try:
            return CellImage.objects.create(
                user=self.context['request'].user,
                **validated_data,
            )
        except ValueError as error:
            raise serializers.ValidationError({'uploaded_image': str(error)}) from error

    def validate(self, attrs):
        if self.instance is not None and 'uploaded_image' in attrs:
            raise serializers.ValidationError({
                'uploaded_image': 'Uploaded images cannot be replaced.',
            })
        return attrs

    def validate_uploaded_image(self, uploaded):
        if uploaded.size > getattr(settings, 'MAX_IMAGE_UPLOAD_SIZE', 10 * 1024 * 1024):
            raise serializers.ValidationError('Uploaded image must be 10 MB or smaller.')
        try:
            uploaded.seek(0)
            with Image.open(uploaded) as image:
                image.verify()
                if image.width * image.height > getattr(settings, 'MAX_IMAGE_PIXELS', 40_000_000):
                    raise serializers.ValidationError('Uploaded image dimensions are too large.')
        except (OSError, Image.DecompressionBombError) as error:
            raise serializers.ValidationError('The uploaded file is not a valid image.') from error
        finally:
            uploaded.seek(0)
        return uploaded

    def to_representation(self, instance):
        data = super().to_representation(instance)
        for field_name in ('uploaded', 'preview', 'processed'):
            model_field = f'{field_name}_image'
            field_file = getattr(instance, model_field)
            data[field_name + '_image'] = (
                reverse(
                    'base_api:cell_image_media',
                    kwargs={'pk': instance.pk, 'field_name': field_name},
                )
                if field_file
                else None
            )
        return data


class CellImageCollectionSerializer(serializers.ModelSerializer):
    images = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=CellImage.objects.none(),
        required=False,
    )

    class Meta:
        model = CellImageCollection
        fields = ('id', 'title', 'images')
        read_only_fields = ('id',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request is not None and request.user.is_authenticated:
            self.fields['images'].child_relation.queryset = CellImage.objects.filter(
                user=request.user,
            )