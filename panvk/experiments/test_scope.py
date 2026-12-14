"""Model check for the kept barrier scope experiment (6g-scope.patch, PANVK_RP4_CMPFRAG2).

This is a model of the driver's bookkeeping for waits on the compute slot, written from
panvk_vX_cmd_buffer.c, panvk_vX_cmd_query.c and panvk_queue_submit_batch() with the patch
applied. It does not compile the driver: it checks the rule, not the C code.

A barrier whose first scope has compute or transfer stages orders the slot 2 jobs recorded
before it ahead of later work named by its second scope:

  cmp   compute and transfer only: nothing off slot 2 has to wait
  frag  fragment-side stages too: later fragment jobs wait
  keep  exactly the fragment-side, compute and transfer stages: as frag, and the one mask
        for which the patch keeps the scope past the batch the barrier was recorded into
  vtx   pre-rasterization stages too: later vertex jobs and fragment jobs wait

Random command streams (barriers, slot 2 batches, render passes, work that continues in the
open batch, passes without a vertex job, framebuffer batches with no job, query resets, empty
open batches, command buffer ends) run through the model with the 6g rules, with the patch
on, and with deliberately wrong versions of the patch. Two checks:

  * By the barriers' own words: for every frag, keep or vtx barrier and every render pass
    submitted after it, the jobs that must wait have the newest slot 2 job from before the
    barrier among their ancestors.
  * Against 6g: on streams with no keep barrier, no job loses a slot 2 ancestor it has under
    the 6g rules. Applications leave pre-rasterization stages out of barriers after work a
    vertex shader can still read (Eden does after texture uploads), and 6g orders the vertex
    job behind that work whenever the barrier was recorded between batches. Fragment jobs
    never lose one, on any stream.

What the model leaves out: fragment waits (rp4_wait_frag), timestamps, the first batches of
a queue, serial (not overlapped) submission, the direct dependency path, the heap dependency
of vertex jobs, dispatch merging and compute batches that do not go to slot 2. The op
'compute-in' is slot 2 work that lands in the open batch. A dispatch never does that (it
closes the open batch first); it stands in for an event or query batch, which the model does
not tell apart otherwise. Every render pass in it meets the conditions rule 6f has besides
the wait itself. It models the driver only: when Eden records which barrier is checked by
review, not here.

Two of the wrong versions ('wrong-fox-carry', 'wrong-fox-6h') are rare in the random streams
(11 and 4 jobs in 5,000). Each also has a fixed stream below, so that seeing them does not
depend on the weights in OPS.
"""
import random
import unittest

WRONG = ('wrong-open', 'wrong-carry', 'wrong-tail', 'wrong-nofix', 'wrong-mask', 'wrong-dep',
         'wrong-close', 'wrong-reset', 'wrong-fox-carry', 'wrong-fox-6h', 'wrong-jobless')
MODES = ('6g', 'kept') + WRONG
KEYS = ('cmp', 'gfx', 'fo', 'nfo')


def flags():
    return dict(cmp=False, gfx=False, fo=False, nfo=False, fox=False)


class Driver:
    def __init__(self, mode):
        assert mode in MODES
        self.mode = mode
        self.on = mode != '6g'  # PANVK_RP4_CMPFRAG2
        self.anc = [0]  # ancestors of each job as a bit set; job 0 is "none"
        # queue
        self.last_vtc = self.last_frag = self.last_cmp = self.last_any = 0
        self.vtc_ahead = self.cmp_ahead = False
        self.force = self.force_fo = False
        self.carry, self.carry_fo = 0, False
        # command buffer
        self.pend = flags()
        self.cur = None
        # counts
        self.vertex_jobs = self.vertex_free = self.on_frag = 0

    def job(self, *deps):
        bits = 0
        for d in deps:
            if d:
                bits |= self.anc[d] | (1 << d)
        self.anc.append(bits)
        return len(self.anc) - 1

    # --- command buffer -------------------------------------------------------------------
    def open_batch(self):
        b = flags()
        if self.pend['cmp']:
            b['cmp'] = True
            keep = self.on and self.pend['fo'] and not self.pend['nfo']
            if self.mode == 'wrong-open':
                keep = self.pend['fo']
            b['fo' if keep else 'nfo'] = True
            b['gfx'] = self.pend['gfx']
            self.pend = flags()
        self.cur = b
        return b

    def drop_batch(self):
        """Close an open batch that has no jobs."""
        b, self.cur = self.cur, None
        self.pend['cmp'] |= b['cmp']
        self.pend['gfx'] |= b['gfx']
        self.pend['fo'] |= b['fo']
        self.pend['nfo'] |= b['nfo'] or (b['fox'] and self.mode != 'wrong-close')

    def barrier(self, dst):
        """A barrier from compute or transfer stages to `dst`."""
        plain = dst == 'frag' and self.mode != 'wrong-mask'
        if self.cur is not None:
            self.drop_batch()
            f = self.open_batch()
            f['cmp'] = True
            if dst != 'cmp':
                f['gfx'] = True
                f['nfo' if dst == 'vtx' else 'fo'] = True
                f['fox'] |= plain
        else:
            f = self.pend
            f['cmp'] = True
            if dst != 'cmp':
                f['gfx'] = True
                f['nfo' if dst == 'vtx' or plain else 'fo'] = True

    def take_batch(self, in_open=False):
        """The batch a job lands in. Passes and dispatches close the open batch and open their
        own; in_open is for work that continues in the open batch (a barrier inside a pass)."""
        if self.cur is not None and not in_open:
            self.drop_batch()
        b = self.cur if self.cur is not None else self.open_batch()
        self.cur = None
        return b

    def end_command_buffer(self):
        if self.cur is not None:
            self.drop_batch()
        tail, self.pend = self.pend, flags()
        if tail['cmp']:
            tail_fo = self.on and tail['fo'] and not tail['nfo']
            if self.mode == 'wrong-tail':
                self.force_fo = tail_fo
            else:
                self.force_fo = tail_fo and (not self.force or self.force_fo)
            self.force = True

    def reset_queries(self):
        """A query reset gets a batch of its own; pending waits pass over it."""
        if self.cur is not None:
            self.drop_batch()
        saved, self.pend = self.pend, flags()
        self.submit_reset()
        for k in KEYS:
            if not (k == 'nfo' and self.mode == 'wrong-reset'):
                self.pend[k] |= saved[k]

    # --- queue ----------------------------------------------------------------------------
    def begin_submit(self, b):
        s = dict(forced=self.force, forced_fo=self.force and self.force_fo,
                 carry=self.carry, carry_fo=bool(self.carry) and self.carry_fo)
        self.force = self.force_fo = False
        self.carry, self.carry_fo = 0, False
        s['wcmp'] = b['cmp'] or s['forced']
        s['wcmp_gfx'] = b['gfx'] or s['forced']
        own_fo = b['cmp'] and b['fo'] and not b['nfo']
        s['own_fo'] = own_fo
        s['wait_fo'] = (s['forced_fo'] and (not b['cmp'] or own_fo)) if s['forced'] else own_fo
        fox = b['fox'] and self.mode != 'wrong-fox-carry'
        s['gfx_fo'] = (not s['forced'] or s['forced_fo']) and \
            (not b['gfx'] or (own_fo and not fox))
        need = self.last_cmp if s['wcmp'] else s['carry']
        s['dep'] = need if (need and self.cmp_ahead) else 0
        s['joined'] = bool(s['dep']) and need == self.last_cmp
        return s

    def submit_compute(self, b):
        s = self.begin_submit(b)
        atom = self.job(self.last_cmp, self.last_vtc)
        if s['wcmp_gfx'] and self.last_cmp:
            self.carry = self.last_cmp
            self.carry_fo = self.on and s['gfx_fo'] and (not s['carry'] or s['carry_fo'])
            if self.mode == 'wrong-carry':
                self.carry_fo = self.on and s['gfx_fo']
        else:
            self.carry, self.carry_fo = s['carry'], s['carry_fo']
        self.last_cmp = atom
        self.cmp_ahead = True
        return atom

    def submit_empty(self, b):
        """A framebuffer batch with no job: nothing takes the wait. The 6g rules end it here."""
        s = self.begin_submit(b)
        if self.on and self.mode != 'wrong-jobless':
            if s['wcmp_gfx'] and self.last_cmp:
                self.carry = self.last_cmp
                self.carry_fo = s['gfx_fo'] and (not s['carry'] or s['carry_fo'])
            else:
                self.carry, self.carry_fo = s['carry'], s['carry_fo']

    def submit_reset(self):
        """A query reset batch of its own: a job on the vertex chain, not a render pass."""
        s = self.begin_submit(flags())
        self.last_vtc = self.job(self.last_vtc, s['dep'])
        self.vtc_ahead = True

    def submit_render(self, b, has_vertex):
        s = self.begin_submit(b)
        vtx = cmp_frag = 0
        if has_vertex:
            dep, joined = s['dep'], s['joined']
            rule_6f = s['own_fo'] and not s['forced'] and not s['carry']
            rule_6h = self.on and not (b['fox'] and self.mode != 'wrong-fox-6h') and \
                (s['wait_fo'] if s['wcmp'] else s['carry_fo'])
            if dep and (rule_6f or rule_6h):
                self.on_frag += 1
                cmp_frag = dep
                dep = s['carry'] if (s['wcmp'] and not s['carry_fo']) else 0
                if self.mode == 'wrong-dep':
                    dep = 0
                joined = False
            self.vertex_jobs += 1
            if self.last_cmp and dep != self.last_cmp and \
                    not self.anc[self.last_vtc] >> self.last_cmp & 1:
                self.vertex_free += 1
            vtx = self.job(self.last_vtc, dep)
            self.last_vtc = self.last_any = vtx
            self.vtc_ahead = False
            if joined:
                self.cmp_ahead = False
            frag = self.job(vtx, self.last_frag, cmp_frag)
        else:
            if self.vtc_ahead or ((s['wcmp'] or s['carry']) and self.cmp_ahead):
                self.last_any = self.job(self.last_any,
                                         self.last_vtc if self.vtc_ahead else 0,
                                         self.last_cmp if self.cmp_ahead else 0)
                self.vtc_ahead = False
            if self.on and self.mode != 'wrong-nofix' and self.cmp_ahead:
                if s['wcmp'] and not s['gfx_fo']:
                    self.carry, self.carry_fo = self.last_cmp, False
                elif s['carry'] and not s['carry_fo']:
                    self.carry, self.carry_fo = s['carry'], False
            frag = self.job(self.last_any)
        self.last_frag = self.last_any = frag
        return vtx, frag


OPS = ('barrier', 'barrier', 'barrier', 'barrier', 'barrier', 'compute', 'compute',
       'compute-in', 'render', 'render', 'render', 'render-in', 'fragonly', 'empty-fb', 'open',
       'reset', 'end', 'end')
NO_VERTEX = ('fragonly', 'empty-fb')  # batches that receive a wait and have no vertex job
DSTS = ('cmp', 'frag', 'keep', 'keep', 'vtx')


def stream(seed, length, ops=OPS, dsts=DSTS):
    rng = random.Random(seed)
    out = []
    for _ in range(length):
        op = rng.choice(ops)
        out.append((op, rng.choice(dsts) if op == 'barrier' else None))
    return out


class Run:
    """One stream through one version of the rules."""

    def __init__(self, mode, ops):
        d = self.d = Driver(mode)
        barriers, self.renders, computes = [], [], []
        for i, (op, dst) in enumerate(ops):
            if op == 'barrier':
                if dst != 'cmp' and d.last_cmp:
                    barriers.append((i, dst, d.last_cmp))
                d.barrier(dst)
            elif op in ('compute', 'compute-in'):
                computes.append((i, d.submit_compute(d.take_batch(op == 'compute-in'))))
            elif op == 'empty-fb':
                d.submit_empty(d.take_batch(True))
            elif op in ('render', 'render-in'):
                self.renders.append((i,) + d.submit_render(d.take_batch(op == 'render-in'),
                                                           True))
            elif op == 'fragonly':
                self.renders.append((i,) + d.submit_render(d.take_batch(), False))
            elif op == 'open':
                if d.cur is None:
                    d.open_batch()
            elif op == 'reset':
                d.reset_queries()
            elif op == 'end':
                d.end_command_buffer()
        # By the barriers' own words.
        self.missing = set()
        for at, dst, cmp_job in barriers:
            for i, vtx, frag in self.renders:
                if i < at:
                    continue
                if not d.anc[frag] >> cmp_job & 1:
                    self.missing.add((at, i, 'f'))
                if dst == 'vtx' and vtx and not d.anc[vtx] >> cmp_job & 1:
                    self.missing.add((at, i, 'v'))
        # The slot 2 batches each job follows, by position in the stream.
        self.behind = {}
        for i, vtx, frag in self.renders:
            self.behind[i, 'v'] = {c for c, job in computes if vtx and d.anc[vtx] >> job & 1}
            self.behind[i, 'f'] = {c for c, job in computes if d.anc[frag] >> job & 1}

    def lost_against(self, base, kinds):
        """Jobs that follow fewer slot 2 batches here than in `base`."""
        return sum(1 for key, jobs in base.behind.items()
                   if key[1] in kinds and not jobs <= self.behind[key])


SEEDS, LENGTH = 5000, 40
NO_KEEP = tuple(d for d in DSTS if d != 'keep')


class KeptScope(unittest.TestCase):
    def test_by_the_barriers_own_words(self):
        res = {}
        for mode in MODES:
            missing = free = vertex = on_frag = 0
            for seed in range(SEEDS):
                r = Run(mode, stream(seed, LENGTH))
                missing += len(r.missing)
                free += r.d.vertex_free
                vertex += r.d.vertex_jobs
                on_frag += r.d.on_frag
            res[mode] = missing
            print(f"{mode:12} missing waits {missing:6}, vertex job freed by rule 6f "
                  f"{on_frag:6}, vertex jobs that do not wait for the newest slot 2 job "
                  f"{free} of {vertex}")
        self.assertEqual(res['kept'], 0)
        # 6g misses waits only after a batch without a vertex job, which ends the wait.
        self.assertGreater(res['6g'], 0)
        with_vertex = tuple(op for op in OPS if op not in NO_VERTEX)
        self.assertEqual(sum(len(Run('6g', stream(seed, LENGTH, with_vertex)).missing)
                             for seed in range(SEEDS)), 0)

    def test_against_6g(self):
        lost = dict.fromkeys(MODES[1:], 0)
        lost_frag = dict.fromkeys(MODES[1:], 0)
        for seed in range(SEEDS):
            plain = stream(seed, LENGTH, dsts=NO_KEEP)
            mixed = stream(seed, LENGTH)
            base_plain, base_mixed = Run('6g', plain), Run('6g', mixed)
            for mode in MODES[1:]:
                lost[mode] += Run(mode, plain).lost_against(base_plain, 'vf')
                lost_frag[mode] += Run(mode, mixed).lost_against(base_mixed, 'f')
        for mode in MODES[1:]:
            print(f"{mode:12} jobs with a slot 2 ancestor lost against 6g: {lost[mode]:6} on "
                  f"streams with no keep barrier, {lost_frag[mode]:6} fragment jobs on any")
        self.assertEqual(lost['kept'], 0)
        self.assertEqual(lost_frag['kept'], 0)
        for mode in ('wrong-mask', 'wrong-close', 'wrong-fox-carry', 'wrong-fox-6h'):
            self.assertGreater(lost[mode], 0, mode)

    def test_each_mistake_is_seen(self):
        for mode in WRONG:
            seen = 0
            for seed in range(SEEDS):
                ops = stream(seed, LENGTH)
                plain = stream(seed, LENGTH, dsts=NO_KEEP)
                seen += len(Run(mode, ops).missing)
                seen += Run(mode, plain).lost_against(Run('6g', plain), 'vf')
            self.assertGreater(seen, 0, mode)

    def jobs(self, mode, ops):
        d = Driver(mode)
        out = []
        for op, arg in ops:
            if op == 'barrier':
                d.barrier(arg)
            elif op == 'compute':
                out.append(d.submit_compute(d.take_batch()))
            elif op == 'render':
                out.append(d.submit_render(d.take_batch(), True))
            elif op == 'fragonly':
                out.append(d.submit_render(d.take_batch(), False))
            elif op == 'end':
                d.end_command_buffer()
        return d, out

    # Eden's stream around an image download. Every submission is two command buffers: the
    # early uploads, which end with a barrier, then the main one.
    DOWNLOAD = [('barrier', 'vtx'),   # np156: every stage, for the slot 2 work before the copy
                ('barrier', 'cmp'),   # the image to transfer source
                ('compute', None),    # the copy
                ('barrier', 'keep'),  # np156: the narrow barrier
                ('end', None)]        # the fence flushes the submission

    def test_eden_download_then_pass(self):
        for tail, waits in (('keep', False), ('vtx', True)):
            ops = [('compute', None), ('render', None)] + self.DOWNLOAD + \
                  [('barrier', tail), ('end', None), ('render', None)]
            d, (older, _, copy, (vtx, frag)) = self.jobs('kept', ops)
            self.assertEqual(bool(d.anc[vtx] >> copy & 1), waits, tail)
            self.assertTrue(d.anc[vtx] >> older & 1, tail)  # slot 2 work before the copy
            self.assertTrue(d.anc[frag] >> copy & 1, tail)
            d, (older, _, copy, (vtx, frag)) = self.jobs('6g', ops)
            self.assertTrue(d.anc[vtx] >> copy & 1, tail)

    def test_eden_download_then_an_empty_submission(self):
        """After a fence Eden flushes twice. The second submission has no commands, and np157
        narrows the barrier of that one and of the one after it."""
        ops = [('render', None)] + self.DOWNLOAD + \
              [('barrier', 'keep'), ('end', None), ('end', None),
               ('barrier', 'keep'), ('end', None), ('render', None)]
        d, (_, copy, (vtx, frag)) = self.jobs('kept', ops)
        self.assertFalse(d.anc[vtx] >> copy & 1)
        self.assertTrue(d.anc[frag] >> copy & 1)

    def test_a_batch_with_no_job_passes_the_whole_wait_on(self):
        for mode, waits in (('kept', True), ('wrong-jobless', False)):
            d = Driver(mode)
            d.submit_render(d.take_batch(), True)
            copy = d.submit_compute(d.take_batch())
            d.barrier('keep')
            d.end_command_buffer()
            d.submit_empty(d.take_batch())
            vtx, frag = d.submit_render(d.take_batch(), True)
            self.assertEqual(bool(d.anc[frag] >> copy & 1), waits, mode)
            self.assertFalse(d.anc[vtx] >> copy & 1, mode)

    def test_eden_download_then_early_upload(self):
        """An early upload in the next submission: its barrier names every stage, the vertex
        job waits for the upload and so for the download ahead of it on slot 2."""
        ops = [('render', None)] + self.DOWNLOAD + \
              [('compute', None), ('barrier', 'vtx'), ('end', None), ('render', None)]
        d, (_, copy, upload, (vtx, frag)) = self.jobs('kept', ops)
        self.assertTrue(d.anc[vtx] >> upload & 1)
        self.assertTrue(d.anc[vtx] >> copy & 1)

    def test_eden_texture_upload_then_pass(self):
        """Eden's barrier after a texture upload leaves the vertex stages out but does not have
        the keep mask: the vertex job waits as it does under 6g."""
        ops = [('render', None), ('barrier', 'cmp'), ('compute', None), ('barrier', 'frag'),
               ('render', None)]
        for mode, waits in (('6g', True), ('kept', True), ('wrong-mask', False)):
            d, (_, upload, (vtx, frag)) = self.jobs(mode, ops)
            self.assertEqual(bool(d.anc[vtx] >> upload & 1), waits, mode)
            self.assertTrue(d.anc[frag] >> upload & 1, mode)

    def test_an_older_vertex_wait_is_kept(self):
        """Upload, barrier to every stage, download, keep barrier."""
        ops = [('render', None), ('compute', None), ('barrier', 'vtx'), ('compute', None),
               ('barrier', 'keep'), ('render', None)]
        d, (_, upload, copy, (vtx, frag)) = self.jobs('kept', ops)
        self.assertTrue(d.anc[vtx] >> upload & 1)
        self.assertFalse(d.anc[vtx] >> copy & 1)
        self.assertTrue(d.anc[frag] >> copy & 1)

    def test_a_plain_barrier_in_the_open_batch_does_not_free_a_later_vertex_job(self):
        """A barrier without the keep mask recorded into an open batch, then slot 2 work in
        that batch. The wait it passes on must hold the next pass's vertex job as under 6g."""
        for mode, waits in (('6g', True), ('kept', True), ('wrong-fox-carry', False)):
            d = Driver(mode)
            upload = d.submit_compute(d.take_batch())
            d.open_batch()
            d.barrier('frag')
            d.submit_compute(d.take_batch(True))
            vtx, frag = d.submit_render(d.take_batch(), True)
            self.assertEqual(bool(d.anc[vtx] >> upload & 1), waits, mode)
            self.assertTrue(d.anc[frag] >> upload & 1, mode)

    def test_a_plain_barrier_in_a_pass_with_an_older_wait_holds_its_vertex_job(self):
        """An older wait is carried (so rule 6f is off), then a barrier without the keep mask
        is recorded into the batch the pass uses. Its vertex job waits as under 6g."""
        for mode, waits in (('6g', True), ('kept', True), ('wrong-fox-6h', False)):
            d = Driver(mode)
            d.submit_compute(d.take_batch())
            d.barrier('vtx')
            upload = d.submit_compute(d.take_batch())
            d.open_batch()
            d.barrier('frag')
            vtx, frag = d.submit_render(d.take_batch(True), True)
            self.assertEqual(bool(d.anc[vtx] >> upload & 1), waits, mode)
            self.assertTrue(d.anc[frag] >> upload & 1, mode)

    def test_a_clear_only_pass_passes_a_vertex_wait_on(self):
        ops = [('compute', None), ('barrier', 'vtx'), ('fragonly', None), ('barrier', 'keep'),
               ('render', None)]
        d, (upload, _, (vtx, frag)) = self.jobs('kept', ops)
        self.assertTrue(d.anc[vtx] >> upload & 1)
        d, (upload, _, (vtx, frag)) = self.jobs('wrong-nofix', ops)
        self.assertFalse(d.anc[vtx] >> upload & 1)


if __name__ == '__main__':
    unittest.main()
