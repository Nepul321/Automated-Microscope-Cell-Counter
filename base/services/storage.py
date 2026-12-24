def delete_cell_image_with_files(cell_image):
    files = []
    for field_name in ('uploaded_image', 'preview_image', 'processed_image'):
        image_file = getattr(cell_image, field_name)
        if image_file:
            files.append((image_file.storage, image_file.name))

    cell_image.delete()
    for storage, name in files:
        storage.delete(name)
