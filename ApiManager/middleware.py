"""
Compatible WebSocket middleware for Django 2.0+
Based on dwebsocket.middleware.WebSocketMiddleware
"""
import logging
import importlib
from django.conf import settings
from django.http import HttpResponseBadRequest
from dwebsocket.factory import WebSocketFactory


logger = logging.getLogger(__name__)

WEBSOCKET_ACCEPT_ALL = getattr(settings, 'WEBSOCKET_ACCEPT_ALL', False)
WEBSOCKET_FACTORY_CLASS = getattr(
    settings,
    'WEBSOCKET_FACTORY_CLASS',
    'dwebsocket.backends.default.factory.WebSocketFactory',
)


class CompatibleWebSocketMiddleware:
    """
    Django 2.0+ compatible WebSocket middleware
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Process the request (equivalent to process_request)
        try:
            offset = WEBSOCKET_FACTORY_CLASS.rindex(".")
            factory_cls = getattr(
                importlib.import_module(WEBSOCKET_FACTORY_CLASS[:offset]),
                WEBSOCKET_FACTORY_CLASS[offset+1:]
            )
            request.websocket = factory_cls(request).create_websocket()
        except ValueError as e:
            logger.debug(e)
            request.websocket = None
            request.is_websocket = lambda: False
            return HttpResponseBadRequest()

        if request.websocket is None:
            request.is_websocket = lambda: False
        else:
            request.is_websocket = lambda: True

        # Get the response from the view
        response = self.get_response(request)

        # Process the response (equivalent to process_response)
        if hasattr(request, 'is_websocket') and request.is_websocket():
            request.websocket.close()

        return response

    def process_view(self, request, view_func, view_args, view_kwargs):
        """Process view - called by Django's middleware system"""
        # open websocket if its an accepted request
        if hasattr(request, 'is_websocket') and request.is_websocket():
            # deny websocket request if view can't handle websocket
            if not WEBSOCKET_ACCEPT_ALL and \
                not getattr(view_func, 'accept_websocket', False):
                return HttpResponseBadRequest()
            # everything is fine .. so prepare connection by sending handshake
            request.websocket.accept_connection()
        elif getattr(view_func, 'require_websocket', False):
            # websocket was required but not provided
            return HttpResponseBadRequest()

        return None