import re
from urllib.parse import parse_qs, urlsplit

from django.db.models.functions import Substr
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .benefits import business_benefits
from .models import BusinessVideo
from .publication import public_businesses
from .views import active_advertiser_for

LIMIT = 12 * 1024 * 1024


def youtube_id(value):
    try:
        url = urlsplit(value)
        host = url.hostname
        if url.scheme != "https" or url.username or url.password or url.port not in (None, 443):
            return ""
    except (ValueError, TypeError):
        return ""
    if host == "youtu.be":
        candidate = url.path.lstrip("/")
    elif host in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        if url.path == "/watch":
            candidate = parse_qs(url.query).get("v", [""])[0]
        elif url.path.startswith(("/shorts/", "/embed/")):
            candidate = url.path.split("/", 2)[-1]
        else:
            return ""
    else:
        return ""
    return candidate if re.fullmatch(r"[\w-]{11}", candidate, re.ASCII) else ""


def boxes(data):
    offset = 0
    while len(data) - offset >= 8:
        length = int.from_bytes(data[offset:offset+4], "big")
        kind = bytes(data[offset+4:offset+8])
        header = 8
        if length == 1:
            length = int.from_bytes(data[offset+8:offset+16], "big")
            header = 16
        elif length == 0:
            length = len(data) - offset
        if length < header or offset + length > len(data):
            raise ValueError("invalid MP4 box")
        yield kind, data[offset+header:offset+length]
        offset += length
    if offset != len(data):
        raise ValueError("invalid MP4 tail")


def valid_mp4(content):
    if content[4:8] != b"ftyp":
        return False
    has_video = has_samples = False
    try:
        for kind, data in boxes(memoryview(content)):
            if kind == b"mdat" and data:
                has_samples = True
            if kind == b"moov":
                has_video |= any(handler[8:12] == b"vide" for tag, track in boxes(data) if tag == b"trak"
                                 for tag, media in boxes(track) if tag == b"mdia"
                                 for tag, handler in boxes(media) if tag == b"hdlr")
    except ValueError:
        return False
    return has_video and has_samples


def metadata(video):
    return {"kind": "youtube" if video.youtube_id else "mp4", "youtube": video.youtube_id, "size": video.size} if video else None


@api_view(["GET", "POST", "DELETE"])
def manage(request, slug):
    advertiser = active_advertiser_for(request)
    if not advertiser:
        return Response(status=403)
    business = get_object_or_404(advertiser.businesses, slug=slug)
    videos = BusinessVideo.objects.filter(business=business)
    if request.method == "DELETE":
        videos.delete()
        return Response(status=204)
    if business_benefits(business)["plan_type"] != "paid":
        return Response({"detail": "Vídeos estão disponíveis no plano pago."}, status=403)
    if request.method == "GET":
        return Response({"video": metadata(videos.defer("content").first())})
    file = request.FILES.get("file")
    link = request.data.get("youtube", "")
    if bool(file) == bool(link):
        return Response({"detail": "Escolha um arquivo MP4 ou um link do YouTube."}, status=400)
    content, external = b"", ""
    if file:
        if file.size > LIMIT:
            return Response({"detail": "O limite é 12 MB por vídeo."}, status=413)
        content = file.read()
        if not valid_mp4(content):
            return Response({"detail": "Selecione um arquivo MP4 com uma faixa de vídeo."}, status=400)
    else:
        external = youtube_id(link) if isinstance(link, str) else ""
        if not external:
            return Response({"detail": "Informe um link HTTPS de vídeo do YouTube."}, status=400)
    video, _ = videos.update_or_create(business=business, defaults={"youtube_id":external, "content":content, "size":len(content)})
    return Response({"video":metadata(video)})


@api_view(["GET"])
def public(request, slug, stream=False):
    business = get_object_or_404(public_businesses(), slug=slug)
    if business_benefits(business)["plan_type"] != "paid":
        return Response(status=404)
    videos = BusinessVideo.objects.filter(business=business)
    video = videos.defer("content").first()
    if not stream:
        return Response({"video": metadata(video)})
    if not video or not video.size:
        return Response(status=404)
    size = video.size
    start, end = 0, size - 1
    header = request.headers.get("Range", "")
    if header:
        match = re.fullmatch(r"bytes=(\d{0,16})-(\d{0,16})", header)
        if not match or not any(match.groups()):
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
        left, right = match.groups()
        if left:
            start = int(left)
            if right:
                end = min(end, int(right))
        else:
            start = max(0, size - int(right))
        if start > end:
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
    length = end - start + 1
    chunk = videos.annotate(part=Substr("content", start+1, length)).values_list("part", flat=True).first()
    if chunk is None:
        return Response(status=404)
    response = HttpResponse(bytes(chunk), status=206 if header else 200, content_type="video/mp4")
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    if header:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    return response
