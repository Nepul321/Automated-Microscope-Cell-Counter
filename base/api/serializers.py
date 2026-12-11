from rest_framework import serializers

from base.models import CellImage


class CellImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = CellImage
        fields = (
            'id',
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
        return CellImage.objects.create(
            user=self.context['request'].user,
            **validated_data,
        )