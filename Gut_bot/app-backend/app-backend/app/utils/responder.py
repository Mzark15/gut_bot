from fastapi import Response, status
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.encoders import jsonable_encoder
from starlette.templating import Jinja2Templates
import os
from datetime import datetime
from bson import ObjectId

templates = Jinja2Templates(directory="templates")


class Responder:

    @staticmethod
    def send_response(res: Response, status: int, body=None):
        if body is None:
            return Response(status_code=status)

        json_compatible = jsonable_encoder(body)
        return JSONResponse(content=json_compatible, status_code=status)

    @staticmethod
    def render_page_response(
        res: Response,
        status: int,
        html_page: str,
        parameters: dict,
        no_cache: bool = False
    ):
        res.status_code = status

        if html_page:
            if no_cache:
                res.headers['Surrogate-Control'] = 'no-store'
                res.headers['Cache-Control'] = (
                    'no-store, no-cache, must-revalidate, proxy-revalidate'
                )
                res.headers['Expires'] = '0'

            return templates.TemplateResponse(
                html_page,
                {"request": res, **parameters}
            )

    @staticmethod
    def success_render(
        res: Response,
        html_page: str,
        parameters: dict,
        no_cache: bool = False
    ):
        return Responder.render_page_response(
            res,
            200,
            html_page,
            {'layout': False, **parameters},
            no_cache
        )

    @staticmethod
    def failure_render(res: Response, parameters: dict):
        if 'production' in os.environ and os.environ['NODE_ENV'] == 'production':
            return Responder.render_page_response(
                res,
                500,
                'errorProd',
                {
                    'layout': False,
                    'description': "We are working on it",
                    **parameters
                }
            )
        else:
            return Responder.render_page_response(
                res,
                500,
                'error',
                {'layout': False, **parameters}
            )

    @staticmethod
    def success(res: Response, message):
        message_string = _handleObject(message)

        return Responder.send_response(
            res,
            200,
            {'success': True, 'data': message_string}
        )

    @staticmethod
    def created(res: Response, object):
        object_string = _handleObject(object)

        return Responder.send_response(
            res,
            201,
            {'success': True, 'data': object_string}
        )

    @staticmethod
    def deleted(res: Response):
        return Responder.send_response(res, 204)

    @staticmethod
    def operation_failed(res: Response, reason: dict):
        error = reason.get('error', 'Unknown error')

        if isinstance(error, dict):
            message = error.get('message', str(error))
        else:
            message = str(error)

        return Responder.send_response(
            res,
            reason.get('status', 500),
            {
                'success': False,
                'error': {
                    'message': message
                }
            }
        )

    @staticmethod
    def not_found(res: Response, message="Not Found"):
        return Responder.send_response(
            res,
            404,
            {
                'success': False,
                'error': {
                    'message': message
                }
            }
        )


def _handleObject(obj):
    if isinstance(obj, dict):
        for key, value in obj.items():
            obj[key] = _handleObject(value)

        if 'id' in obj and isinstance(obj['id'], ObjectId):
            obj['id'] = str(obj['id'])

        if 'created_at' in obj and isinstance(obj['created_at'], datetime):
            obj['created_at'] = obj['created_at'].isoformat()

        if 'updated_at' in obj and isinstance(obj['updated_at'], datetime):
            obj['updated_at'] = obj['updated_at'].isoformat()

    elif isinstance(obj, list):
        obj = [_handleObject(element) for element in obj]

    elif isinstance(obj, ObjectId):
        obj = str(obj)

    elif isinstance(obj, datetime):
        obj = obj.isoformat()

    return obj
