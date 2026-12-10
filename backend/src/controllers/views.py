

def snapshot(run, review):
    return {
        'id': run.id, 'dataset_id': run.dataset_id, 'settings': run.settings,
        'status': run.status, 'result': run.result, 'error': run.error,
        'created_at': run.created_at, 'finished_at': run.finished_at,
        'review': None if review is None else {
            'decision': review.decision, 'note': review.note, 'by': review.by, 'created_at': review.created_at,
        },
    }


def release_view(item):
    return {'id': item.id, 'run_id': item.run_id, 'recipient': item.recipient,
            'actions': item.actions, 'by': item.by, 'created_at': item.created_at}


def audit_view(item):
    return {'id': item.id, 'actor': item.actor, 'event': item.event, 'subject': item.subject, 'at': item.created_at}
