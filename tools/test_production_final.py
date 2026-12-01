"""Local authority, exact delivery and resumable PR boundaries."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools import production_remote_steps as steps
from tools.production_workspace import final, final_writer as fw
from tests.puzzle_production.current_fixtures import brief_job

JOB = 'pz-final-unit'
MAIN, WORK, PRODUCT, ORIGIN = (c * 40 for c in 'abcd')


def operation(scope):
    job = brief_job(JOB, MAIN)
    job = fw.current.upgrade(job)
    job.update(format=fw.current.findings.PUBLISHED, work_release={'id': 42, 'anchor': MAIN},
               state='background_review', qualification={'facts': {}}, test_only=False)
    return fw.decision(JOB, job, MAIN, WORK, '1' * 64, 'none', scope, 'gh', {})


class FinalTests(unittest.TestCase):
    def test_explicit_decision_reuses_bound_declarations(self):
        req = operation('draft')['request']
        self.assertEqual([d['scope'] for d in req['input']['decisions']], ['background', 'final', 'integration'])
        with self.assertRaises(ValueError):
            operation('merge if green')
        approved = fw.current.upgrade(brief_job(JOB, MAIN))
        approved.update(format=fw.current.findings.PUBLISHED, state='editorially_approved',
                        qualification={'facts': {}}, test_only=False)
        approved['selected']['background'] = 'none'
        approved['decisions'] = req['input']['decisions']
        def repeat():
            return fw.decision(JOB, approved, MAIN, WORK, '1'*64, 'none', 'integrate', 'env', {})
        self.assertEqual(repeat()['request']['input']['decisions'], [])
        self.assertEqual(repeat()['execution']['scope'], 'integrate')
        approved['title'] += ' neu'
        with self.assertRaisesRegex(ValueError, 'Veraltete Erklärung'):
            repeat()

    def test_substituted_committed_bytes_block_before_completion(self):
        with patch('tools.ci_production_plan.changed_metadata', return_value={'game/file': ('000000','100644','A')}), \
             patch.object(fw.git, 'git', return_value=b'other'):
            with self.assertRaisesRegex(ValueError, 'bytes differ'):
                steps.verify_delivery(Path('.'), JOB, MAIN, PRODUCT, {'game/file': fw.io.checksum(b'approved')})

    def test_pr_scope_and_ci_gate(self):
        for scope in ('draft', 'integrate'):
            with self.subTest(scope=scope):
                op = operation(scope)
                op.update(origin=ORIGIN, step='pull', work=WORK, product=PRODUCT)
                req = op['request']
                repo = {'full_name': fw.pw.REPO, 'id': fw.reader.REPOSITORIES[fw.pw.REPO]}
                pr = {'number': 7, 'state': 'open', 'draft': True, 'merged': False,
                      'head': {'ref': fw.prs.product_branch(JOB), 'sha': PRODUCT, 'repo': repo},
                      'base': {'ref': 'main', 'sha': MAIN, 'repo': repo},
                      'body': fw.reader.marker(JOB, fw.reader.digest(req))}
                origin = {'sha': ORIGIN, 'parents': [{'sha': MAIN}],
                          'message': fw.origin_message(req, op['execution'])}
                def read(path, *args):
                    self.assertFalse(args, 'Unexpected remote mutation')
                    return origin if path == 'git/commits/'+ORIGIN else deepcopy(pr)
                with patch.object(fw.pw, 'api', side_effect=read), patch.object(fw.prs, 'lookup', return_value=pr), \
                     patch.object(fw.git, 'remote_head', side_effect=lambda _, ref: MAIN if ref.endswith('main')
                                  else PRODUCT if 'integrate-' in ref else WORK), \
                     patch.object(fw.remote, 'workflow', return_value=17), \
                     patch.object(fw.prs, 'ci_status', return_value={'status':'checks-incomplete'}):
                    writer = fw.Writer(Path('.'))
                    writer._advance(op, Mock(), Path('.'), None)
                    self.assertEqual(op['step'], 'draft' if scope == 'draft' else 'ci')
                    with self.assertRaisesRegex(ValueError, 'Befugnis' if scope == 'draft' else 'Pflichtprüfung'):
                        writer._advance(op, Mock(), Path('.'), None)
                    pr['head']['sha'] = 'e'*40
                    with self.assertRaisesRegex(ValueError, 'Foreign product PR'):
                        writer._advance(op, Mock(), Path('.'), None)

    def test_retirement_survives_restart_without_catalog(self):
        op = operation('integrate')
        op.update(step='retire', work=WORK, product=PRODUCT, merge='f'*40, pr=7, origin=ORIGIN)
        with tempfile.TemporaryDirectory() as tmp:
            service = Mock()
            service.repository.state = Path(tmp)
            fw.current._atomic(Path(tmp), final.STATE, fw.current.encoded({JOB:op}))
            controller = final.Final(service)
            row, = controller.view
            self.assertTrue(row['resume'])
            self.assertIn('Integriert',row['label'])
            origin = dict(sha=ORIGIN, parents=[dict(sha=MAIN)], message=fw.origin_message(op['request'], op['execution']))
            with patch.object(fw.git, 'remote_head', return_value=MAIN), patch.object(fw.pw, 'api', return_value=origin), \
                 patch.object(fw.remote, 'retire', side_effect=[OSError('offline'), 'closed']) as retire:
                with self.assertRaises(OSError):
                    controller.writer._advance(controller.orders[JOB], controller.save, Path(tmp), None)
                restored = final.Final(service)
                restored.writer._advance(restored.orders[JOB], restored.save, Path(tmp), None)
                self.assertEqual(restored.orders[JOB]['step'], 'done')
                self.assertEqual(retire.call_count, 2)
