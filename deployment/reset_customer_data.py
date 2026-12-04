"""Authorized production reset. Password is supplied over stdin, never logged.

Run through the local private launcher after reviewing this operation.
Preserves configuration/catalog models; removes customer and demo content.
"""
def reset_customer_data(initial_password):
    from django.apps import apps
    from django.contrib.auth import get_user_model, authenticate
    from django.contrib.sessions.models import Session
    from django.contrib.admin.models import LogEntry
    from django.db import connection, transaction
    from django.db.models import signals
    import importlib.util

    assert connection.vendor == 'postgresql'
    assert not MARKER.exists()
    assert (ROOT / 'core/database_cutover_gate.py').exists()
    original = SETTINGS.read_text()
    assert 'core.database_cutover_gate.MaintenanceGate' not in original
    preserved = {'category', 'tag', 'advertisingplan'}
    models = list(apps.get_app_config('core').get_models())
    before = {model._meta.model_name: model.objects.count() for model in models}
    User = get_user_model()
    directory = Path(tempfile.mkdtemp(prefix='initial-team-reset-', dir=HOME / 'deploy-backups'))
    os.chmod(directory, 0o700)
    (directory / 'settings.py').write_text(original)
    locks = []
    committed = False
    try:
        for name in ['email.lock', 'billing.lock']:
            lock = (HOME / 'operations' / name).open('a')
            fcntl.flock(lock, fcntl.LOCK_EX)
            locks.append(lock)
        MARKER.write_text('Initial data preparation\n')
        SETTINGS.write_text(original + '\nMIDDLEWARE = ["core.database_cutover_gate.MaintenanceGate"] + MIDDLEWARE\n')
        reload_workers()
        health(True, 'postgresql')
        time.sleep(3)
        spec = importlib.util.spec_from_file_location('gca_backup', HOME / 'operations/backup_postgresql.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        backup = module.backup(ROOT, directory)
        emit('backup_ready', **backup)
        # Suppress customer notifications/email side effects in this process only.
        for name in ['pre_save', 'post_save', 'pre_delete', 'post_delete', 'm2m_changed']:
            event = getattr(signals, name)
            event.receivers.clear()
            event.sender_receivers_cache.clear()
        with transaction.atomic():
            for name in ['CouponVoucher', 'Invoice', 'AdvertisingSubscription', 'AdvertisementMedia', 'Advertisement', 'Review', 'Coupon', 'BusinessDailyMetric', 'BusinessImage', 'Business', 'Advertiser', 'Event', 'UsefulNumber', 'TransactionalEmail', 'BackofficeNotification', 'PushSubscription']:
                apps.get_model('core', name).objects.all().delete()
            LogEntry.objects.all().delete()
            Session.objects.all().delete()
            User.objects.exclude(username__in=['admin', 'backoffice', 'ti']).delete()
            for username in ['admin', 'backoffice', 'ti']:
                user, _ = User.objects.get_or_create(username=username)
                user.is_active = True
                user.is_staff = True
                user.is_superuser = username == 'admin'
                user.set_password(initial_password)
                user.save()
                user.groups.clear()
                user.user_permissions.clear()
            assert set(User.objects.values_list('username', flat=True)) == {'admin', 'backoffice', 'ti'}
            for model in models:
                expected = before[model._meta.model_name] if model._meta.model_name in preserved else 0
                assert model.objects.count() == expected, 'Unexpected remaining records: ' + model._meta.label
            for username in ['admin', 'backoffice', 'ti']:
                assert authenticate(username=username, password=initial_password) is not None
            connection.check_constraints()
        committed = True
        after = {model._meta.model_name: model.objects.count() for model in models}
        result = {'database': connection.vendor, 'before': before, 'after': after, 'users': list(User.objects.order_by('username').values('username', 'is_staff', 'is_superuser', 'is_active')), 'previous_sessions_revoked': True, 'backup': backup}
        (directory / 'result.json').write_text(json.dumps(result, indent=2))
        emit('reset_complete', **result)
    finally:
        SETTINGS.write_text(original)
        MARKER.unlink(missing_ok=True)
        reload_workers()
        health(False)
        for lock in locks:
            lock.close()
        emit('service_reopened', reset_committed=committed)
