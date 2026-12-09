"""Notifications, feedback and interface preferences (every role).

Notices    GET     /api/auth/notifications                 newest 50 in-app notices, unread count, newest id
                                                           (?since=<id>: empty when nothing is newer)
           GET     /api/auth/notifications/summary         unread count and newest id (polled every 15 s)
           POST    /api/auth/notifications/read            {"ids": [...]}, {"all": true} or {"up_to": id}
           DELETE  /api/auth/notifications/<id>
Prefs      GET/PUT /api/auth/preferences                   theme (light | dark | system), first-visit guide seen
Feedback   POST    /api/auth/feedback/ask                  {"trigger": ...}: whether to show the rating prompt now
           POST    /api/auth/feedback/dismiss              "Not now" (asks less often; stops after 3 refusals)
           POST    /api/auth/feedback                      {"rating": 1-5, "comment", "context", "page"}
Admin      GET     /api/auth/admin/feedback                ratings summary and the latest comments
           PATCH   /api/auth/admin/feedback/<id>           {"status": "new" | "read" | "done"}
Services   POST    /api/auth/internal/notice               in-app notice only (another service, internal key)

The rating prompt is deliberately rare (design guidance on survey fatigue): it is shown only at a natural pause
(after a finished assessment, or after several visits), never twice within 14 days, not for 60 days after a rating,
and it stops for 180 days after three "Not now" answers. Feedback is always possible from Settings.
"""
import datetime

from flask import Blueprint, jsonify, request

from app.models import (Feedback, NOTICE_KINDS, Notification, THEMES, UI_PREF_DEFAULTS, User, add_notice, db)
from app.utils.auth_check import internal_only

engagement_bp = Blueprint('engagement', __name__)

KEEP_DAYS = 90
SHOW = 50
ASK_GAP_DAYS = 14          # at most one prompt in this many days
AFTER_RATING_DAYS = 60     # no prompt for this long after a rating
STOP_AFTER_DISMISSALS = 3  # then no prompt for STOP_DAYS
STOP_DAYS = 180
MIN_ACCOUNT_DAYS = 2       # a brand-new account is not asked on its first visits
FEEDBACK_PER_DAY = 5
TRIGGERS = ("after_assessment", "visits", "settings")


def _me():
    from app.routes.auth_routes import _token_user
    return _token_user()


def _now():
    return datetime.datetime.utcnow()


def _iso(d):
    return d.isoformat() + "Z"


def _parse(value):
    try:
        return datetime.datetime.fromisoformat(str(value).rstrip("Z")) if value else None
    except ValueError:
        return None


def _set_prefs(user, **changes):
    prefs = {**user.ui_preferences, **changes}
    user.ui_prefs = {k: prefs[k] for k in UI_PREF_DEFAULTS}


# --- notifications ----------------------------------------------------------------------------------------------

_cleaned = {}  # user id -> when old notices were last removed (at most once an hour, not on every poll)


def _clean_old(user):
    now = _now()
    if _cleaned.get(user.id) and now - _cleaned[user.id] < datetime.timedelta(hours=1):
        return
    _cleaned[user.id] = now
    Notification.query.filter(Notification.user_id == user.id,
                              Notification.created_at < now - datetime.timedelta(days=KEEP_DAYS)).delete()
    db.session.commit()


def _counts(user):
    latest = (db.session.query(db.func.max(Notification.id)).filter(Notification.user_id == user.id).scalar()) or 0
    unread = Notification.query.filter_by(user_id=user.id, read_at=None).count()
    return latest, unread


@engagement_bp.route('/notifications', methods=['GET'])
def list_notifications():
    """The newest notices. ?since=<id> answers quickly with nothing when no newer notice exists (polling)."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    _clean_old(user)
    latest, unread = _counts(user)
    since = request.args.get('since', type=int)
    if since is not None and since >= latest:
        return jsonify({"items": None, "unread": unread, "latest_id": latest}), 200
    items = (Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc(),
                                                                    Notification.id.desc()).limit(SHOW).all())
    return jsonify({"items": [n.to_dict() for n in items], "unread": unread, "latest_id": latest}), 200


@engagement_bp.route('/notifications/summary', methods=['GET'])
def notifications_summary():
    """Unread count and the newest notice id: a cheap call the bell makes every few seconds."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    latest, unread = _counts(user)
    return jsonify({"unread": unread, "latest_id": latest}), 200


@engagement_bp.route('/notifications/read', methods=['POST'])
def read_notifications():
    """{"ids": [...]}, {"all": true} or {"up_to": id} (opening the panel: everything shown is now seen)."""
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    q = Notification.query.filter_by(user_id=user.id, read_at=None)
    if data.get('up_to') is not None:
        try:
            q = q.filter(Notification.id <= int(data['up_to']))
        except (TypeError, ValueError):
            return jsonify({"error": "up_to must be a number"}), 400
    elif not data.get('all'):
        ids = [int(i) for i in (data.get('ids') or []) if str(i).isdigit()][:200]
        q = q.filter(Notification.id.in_(ids or [-1]))
    q.update({Notification.read_at: _now()}, synchronize_session=False)
    db.session.commit()
    return jsonify({"unread": Notification.query.filter_by(user_id=user.id, read_at=None).count()}), 200


@engagement_bp.route('/notifications/<int:notice_id>', methods=['DELETE'])
def delete_notification(notice_id):
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    Notification.query.filter_by(user_id=user.id, id=notice_id).delete()
    db.session.commit()
    return jsonify({"unread": Notification.query.filter_by(user_id=user.id, read_at=None).count()}), 200


@engagement_bp.route('/internal/notice', methods=['POST'])
@internal_only
def internal_notice():
    """Another service adds an in-app notice (results ready, a teacher's reply...). No e-mail is sent."""
    data = request.get_json() or {}
    user = User.query.get(data.get('user_id') or '')
    if not user or user.status != 'active':
        return jsonify({"added": False}), 200
    kind = data.get('kind') if data.get('kind') in NOTICE_KINDS else 'account'
    add_notice(user.id, kind, data.get('title') or 'Linguify', data.get('body'), data.get('path'))
    db.session.commit()
    return jsonify({"added": True}), 200


# --- interface preferences --------------------------------------------------------------------------------------

@engagement_bp.route('/preferences', methods=['GET', 'PUT'])
def preferences():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    if request.method == 'PUT':
        data = request.get_json() or {}
        changes = {}
        if data.get('theme') in THEMES:
            changes['theme'] = data['theme']
        if 'guide_done' in data:
            changes['guide_done'] = bool(data['guide_done'])
        _set_prefs(user, **changes)
        db.session.commit()
    return jsonify({"ui_prefs": user.ui_preferences}), 200


# --- feedback ---------------------------------------------------------------------------------------------------

def _should_ask(user, trigger):
    """The rules that keep the rating prompt rare (see the module notes)."""
    if user.role == 'Admin' or trigger not in TRIGGERS or trigger == 'settings':
        return False
    p, now = user.ui_preferences, _now()
    if user.created_at and now - user.created_at < datetime.timedelta(days=MIN_ACCOUNT_DAYS) \
            and trigger != 'after_assessment':
        return False
    given, asked = _parse(p.get('feedback_last_given')), _parse(p.get('feedback_last_asked'))
    if given and now - given < datetime.timedelta(days=AFTER_RATING_DAYS):
        return False
    if asked and now - asked < datetime.timedelta(days=ASK_GAP_DAYS):
        return False
    if (p.get('feedback_dismissals') or 0) >= STOP_AFTER_DISMISSALS:
        if asked and now - asked < datetime.timedelta(days=STOP_DAYS):
            return False
        _set_prefs(user, feedback_dismissals=0)  # after the long pause, one more chance
    return True


@engagement_bp.route('/feedback/ask', methods=['POST'])
def feedback_ask():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    trigger = (request.get_json() or {}).get('trigger')
    ask = _should_ask(user, trigger)
    if ask:
        _set_prefs(user, feedback_last_asked=_iso(_now()))
    db.session.commit()
    return jsonify({"ask": ask}), 200


@engagement_bp.route('/feedback/dismiss', methods=['POST'])
def feedback_dismiss():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    _set_prefs(user, feedback_dismissals=(user.ui_preferences.get('feedback_dismissals') or 0) + 1,
               feedback_last_asked=_iso(_now()))
    db.session.commit()
    return jsonify({"ok": True}), 200


@engagement_bp.route('/feedback', methods=['POST'])
def give_feedback():
    user = _me()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json() or {}
    try:
        rating = int(data.get('rating'))
    except (TypeError, ValueError):
        rating = 0
    if not 1 <= rating <= 5:
        return jsonify({"error": "Choose from 1 to 5 stars."}), 400
    today = Feedback.query.filter(Feedback.user_id == user.id,
                                  Feedback.created_at >= _now() - datetime.timedelta(days=1)).count()
    if today >= FEEDBACK_PER_DAY:
        return jsonify({"error": "Thank you! You have sent a lot of feedback today. Please try again tomorrow."}), 429
    context = data.get('context') if data.get('context') in TRIGGERS else 'settings'
    db.session.add(Feedback(user_id=user.id, role=user.role, rating=rating,
                            comment=(str(data.get('comment') or '').strip()[:1000] or None), context=context,
                            page=str(data.get('page') or '')[:120] or None))
    _set_prefs(user, feedback_last_given=_iso(_now()), feedback_dismissals=0)
    db.session.commit()
    return jsonify({"ok": True, "message": "Thank you for your feedback."}), 201


@engagement_bp.route('/admin/feedback', methods=['GET'])
def admin_feedback():
    user = _me()
    if not user or user.role != 'Admin' or user.status != 'active':
        return jsonify({"error": "Not found"}), 404
    rows = Feedback.query.order_by(Feedback.created_at.desc())
    status = request.args.get('status')
    if status in ('new', 'read', 'done'):
        rows = rows.filter_by(status=status)
    rows = rows.limit(300).all()
    every = Feedback.query.with_entities(Feedback.rating, Feedback.role, Feedback.created_at).all()
    dist = {str(i): 0 for i in range(1, 6)}
    by_role = {}
    for r, role, _ in every:
        dist[str(r)] += 1
        by_role.setdefault(role or 'Unknown', []).append(r)
    recent = [r for r, _, at in every if at and at >= _now() - datetime.timedelta(days=30)]
    users = {u.id: u for u in User.query.filter(User.id.in_({f.user_id for f in rows if f.user_id} or {''})).all()}
    return jsonify({
        "summary": {"count": len(every), "average": round(sum(r for r, _, _ in every) / len(every), 2) if every else None,
                    "average_30d": round(sum(recent) / len(recent), 2) if recent else None, "count_30d": len(recent),
                    "distribution": dist,
                    "by_role": {k: {"count": len(v), "average": round(sum(v) / len(v), 2)} for k, v in by_role.items()},
                    "new": Feedback.query.filter_by(status='new').count()},
        "items": [f.to_dict({"id": f.user_id, "name": users[f.user_id].full_name, "email": users[f.user_id].email}
                            if f.user_id in users else None) for f in rows],
    }), 200


@engagement_bp.route('/admin/feedback/<int:feedback_id>', methods=['PATCH'])
def admin_feedback_status(feedback_id):
    user = _me()
    if not user or user.role != 'Admin' or user.status != 'active':
        return jsonify({"error": "Not found"}), 404
    item = Feedback.query.get(feedback_id)
    status = (request.get_json() or {}).get('status')
    if not item or status not in ('new', 'read', 'done'):
        return jsonify({"error": "Not found"}), 404
    item.status = status
    db.session.commit()
    return jsonify({"item": item.to_dict()}), 200
