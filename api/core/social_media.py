from urllib.parse import urlsplit

from django.db.models import F
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response

from .images import decode_image, image_response, public_image_url
from .models import GuideSocialMediaSettings, SocialMediaPost


def _settings_payload(settings, request):
    image_url = public_image_url(settings.cover_image, "/api/social-media/cover/", request) if settings.cover_image else ""
    return {
        "facebook_enabled": settings.facebook_enabled,
        "instagram_enabled": settings.instagram_enabled,
        "instagram_url": settings.instagram_url,
        "cover_image_url": image_url,
        "share_text": settings.share_text,
    }


@api_view(["GET", "PUT"])
def settings_view(request):
    settings = GuideSocialMediaSettings.objects.get(pk=1)
    if request.method == "GET":
        response = Response(_settings_payload(settings, request))
        response["Cache-Control"] = "private, no-store"
        return response

    if not IsAdminUser().has_permission(request, None):
        return Response({"detail": "Acesso restrito à equipe de gestão."}, status=status.HTTP_403_FORBIDDEN)

    facebook_enabled = request.data.get("facebook_enabled")
    instagram_enabled = request.data.get("instagram_enabled")
    instagram_url = request.data.get("instagram_url")
    cover_image = request.data.get("cover_image", settings.cover_image)
    share_text = request.data.get("share_text", settings.share_text)
    if not isinstance(facebook_enabled, bool) or not isinstance(instagram_enabled, bool):
        return Response({"detail": "Informe o estado dos canais sociais."}, status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(instagram_url, str):
        return Response({"detail": "Informe o link do perfil do Instagram."}, status=status.HTTP_400_BAD_REQUEST)
    parsed = urlsplit(instagram_url)
    if parsed.scheme != "https" or parsed.hostname not in {"instagram.com", "www.instagram.com"}:
        return Response({"detail": "Informe um perfil HTTPS válido do Instagram."}, status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(cover_image, str):
        return Response({"detail": "A imagem de capa é inválida."}, status=status.HTTP_400_BAD_REQUEST)
    if not isinstance(share_text, str) or len(share_text) > 300:
        return Response({"detail": "Informe um texto de compartilhamento com até 300 caracteres."}, status=status.HTTP_400_BAD_REQUEST)
    if cover_image:
        try:
            decode_image(cover_image)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)

    settings.facebook_enabled = facebook_enabled
    settings.instagram_enabled = instagram_enabled
    settings.instagram_url = instagram_url
    settings.cover_image = cover_image
    settings.share_text = share_text.strip()
    settings.save(update_fields=["facebook_enabled", "instagram_enabled", "instagram_url", "cover_image", "share_text", "updated_at"])
    response = Response(_settings_payload(settings, request))
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET"])
@permission_classes([AllowAny])
def cover_image(request):
    settings = GuideSocialMediaSettings.objects.get(pk=1)
    response = image_response(settings.cover_image)
    response["Cache-Control"] = "public, max-age=3600"
    return response


def _post_payload(post, request):
    return {
        "id": post.pk,
        "caption": post.caption,
        "cta_text": post.cta_text,
        "cta_url": post.cta_url,
        "image_url": public_image_url(post.image_data, f"/api/social-media/posts/{post.pk}/image/", request),
        "share_count": post.share_count,
        "last_shared_at": post.last_shared_at,
        "created_at": post.created_at,
        "updated_at": post.updated_at,
    }


def _post_values(data):
    caption = data.get("caption", "")
    cta_text = data.get("cta_text", "")
    cta_url = data.get("cta_url", "")
    image_data = data.get("image_data", "")
    if not isinstance(caption, str) or len(caption) > 2000:
        return None, "A legenda pode ter até 2.000 caracteres."
    if not isinstance(cta_text, str) or not cta_text.strip() or len(cta_text) > 100:
        return None, "Informe o texto do CTA (até 100 caracteres)."
    if not isinstance(cta_url, str) or len(cta_url) > 500:
        return None, "O link do CTA é inválido."
    if cta_url:
        parsed = urlsplit(cta_url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            return None, "Informe um link HTTPS ou HTTP válido para o CTA."
    if not isinstance(image_data, str):
        return None, "Envie uma imagem válida."
    try:
        decode_image(image_data)
    except ValueError as error:
        return None, str(error)
    return {"caption": caption.strip(), "cta_text": cta_text.strip(), "cta_url": cta_url.strip(), "image_data": image_data}, None


@api_view(["GET", "POST"])
def posts(request):
    if not IsAdminUser().has_permission(request, None):
        return Response({"detail": "Acesso restrito à equipe de gestão."}, status=status.HTTP_403_FORBIDDEN)
    if request.method == "GET":
        return Response([_post_payload(post, request) for post in SocialMediaPost.objects.all()])
    values, error = _post_values(request.data)
    if error:
        return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
    post = SocialMediaPost.objects.create(**values)
    return Response(_post_payload(post, request), status=status.HTTP_201_CREATED)


@api_view(["PATCH", "DELETE", "POST"])
def post_detail(request, post_id):
    if not IsAdminUser().has_permission(request, None):
        return Response({"detail": "Acesso restrito à equipe de gestão."}, status=status.HTTP_403_FORBIDDEN)
    post = SocialMediaPost.objects.filter(pk=post_id).first()
    if not post:
        return Response({"detail": "Publicação não encontrada."}, status=status.HTTP_404_NOT_FOUND)
    if request.method == "DELETE":
        post.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "POST":
        SocialMediaPost.objects.filter(pk=post.pk).update(share_count=F("share_count") + 1, last_shared_at=timezone.now())
        post.refresh_from_db()
        return Response(_post_payload(post, request))
    data = request.data.copy()
    if not data.get("image_data"):
        data["image_data"] = post.image_data
    values, error = _post_values(data)
    if error:
        return Response({"detail": error}, status=status.HTTP_400_BAD_REQUEST)
    for key, value in values.items():
        setattr(post, key, value)
    post.save(update_fields=[*values.keys(), "updated_at"])
    return Response(_post_payload(post, request))


@api_view(["GET"])
def post_image(request, post_id):
    if not IsAdminUser().has_permission(request, None):
        return Response({"detail": "Acesso restrito à equipe de gestão."}, status=status.HTTP_403_FORBIDDEN)
    post = SocialMediaPost.objects.filter(pk=post_id).first()
    if not post:
        return Response({"detail": "Publicação não encontrada."}, status=status.HTTP_404_NOT_FOUND)
    response = image_response(post.image_data)
    response["Cache-Control"] = "public, max-age=3600"
    return response
