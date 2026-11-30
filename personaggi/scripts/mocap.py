# -*- coding: utf-8 -*-
"""
Retarget di animazioni (Mixamo FBX «Without Skin», oppure BVH CMU) sullo scheletro MakeHuman «game_engine» delle
figure HD (gg_human.HFigure).  Metodo: rotazioni nel mondo relative alla posa di riposo di ciascuno scheletro.
  Rt(b, t) = [Rs(s, t) · Rs_riposo(s)^-1] · Swing(b) · Rt_riposo(b)
Swing(b) allinea la direzione a riposo dell'osso di arrivo a quella dell'osso di partenza (posa a T di Mixamo contro
posa ad A di MakeHuman), solo per gli arti; tronco, collo e testa usano la differenza pura.  Le posizioni si ricavano
per catena cinematica dalle lunghezze delle ossa di arrivo; il bacino riceve il sobbalzo verticale scalato.
Le camminate «In Place» avanzano alla velocità misurata sul piede d'appoggio (nessuno scivolamento).
"""
import math, os
import bpy
from mathutils import Vector, Matrix, Quaternion

SIDES = (('l', 'Left'), ('r', 'Right'))
MAP_MIXAMO = {'pelvis': 'Hips', 'spine_01': 'Spine', 'spine_02': 'Spine1', 'spine_03': 'Spine2', 'neck_01': 'Neck', 'head': 'Head'}
MAP_CMU = {'pelvis': 'Hips', 'spine_01': 'LowerBack', 'spine_02': 'Spine', 'spine_03': 'Spine1', 'neck_01': 'Neck', 'head': 'Head'}
for s, S in SIDES:
    for d in (MAP_MIXAMO, MAP_CMU):
        d.update({'clavicle_' + s: S + 'Shoulder', 'upperarm_' + s: S + 'Arm', 'lowerarm_' + s: S + 'ForeArm', 'hand_' + s: S + 'Hand',
                  'thigh_' + s: S + 'UpLeg', 'calf_' + s: S + 'Leg', 'foot_' + s: S + 'Foot', 'ball_' + s: S + 'ToeBase'})
    for f, F in (('index', 'Index'), ('middle', 'Middle'), ('ring', 'Ring'), ('pinky', 'Pinky'), ('thumb', 'Thumb')):
        for k in (1, 2, 3):
            MAP_MIXAMO['%s_0%d_%s' % (f, k, s)] = '%sHand%s%d' % (S, F, k)
SWING = {b for b in MAP_MIXAMO if not b.startswith(('pelvis', 'spine', 'neck', 'head', 'clavicle'))}


def yaw(a, b):
    """rotazione attorno all'asse verticale che porta la direzione orizzontale a su b (anche per 180°)"""
    return Quaternion((0, 0, 1), math.atan2(b.y, b.x) - math.atan2(a.y, a.x))


def _q(m):
    return m.to_3x3().normalized().to_quaternion()


class Clip:
    """azione campionata: per ogni osso matrici nel mondo a ogni fotogramma, più la posa di riposo"""
    def __init__(self, path):
        self.path = path
        self.name = os.path.splitext(os.path.basename(path))[0]
        before = set(bpy.data.objects.keys())
        if path.lower().endswith('.bvh'):
            bpy.ops.import_anim.bvh(filepath=path, frame_start=1, use_fps_scale=False, rotate_mode='NATIVE')
            self.fps = None
            with open(path) as fh:
                for line in fh:
                    if line.strip().startswith('Frame Time'):
                        self.fps = 1.0 / float(line.split()[2])
                        break
            self.map = MAP_CMU
            first = 2                          # il fotogramma 1 è la posa a T aggiunta dalla conversione
        else:
            bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False, ignore_leaf_bones=False)
            self.fps = 30.0
            self.map = MAP_MIXAMO
            first = None
        new = [o for o in bpy.data.objects if o.name not in before]
        arm = next(o for o in new if o.type == 'ARMATURE')
        self.arm = arm
        pre = ''
        for b in arm.data.bones:
            if b.name.endswith('Hips'):
                pre = b.name[:-4]
                break
        self.pre = pre
        act = arm.animation_data.action if arm.animation_data else None
        f0, f1 = (int(act.frame_range[0]), int(act.frame_range[1])) if act else (1, 1)
        if first is not None:
            f0 = max(f0, first)
        if act is not None and self.fps == 30.0:
            try:
                fps_scene = bpy.context.scene.render.fps
                self.fps = float(fps_scene) if fps_scene else 30.0
            except Exception:
                pass
        self.frames = list(range(f0, f1 + 1))
        names = set(self.map.values())
        bones = [b for b in arm.data.bones if b.name[len(pre):] in names]
        self.rest = {b.name[len(pre):]: arm.matrix_world @ b.matrix_local for b in bones}
        self.rest_tail = {b.name[len(pre):]: arm.matrix_world @ b.tail_local for b in bones}
        sc = bpy.context.scene
        self.M = {n: [] for n in self.rest}
        for f in self.frames:
            sc.frame_set(f)
            for b in bones:
                n = b.name[len(pre):]
                self.M[n].append(arm.matrix_world @ arm.pose.bones[b.name].matrix)
        self.n = len(self.frames)
        self.duration = (self.n - 1) / self.fps
        # orientamento: sinistra = anca sinistra - anca destra; avanti = sinistra x alto
        l = self.rest['LeftUpLeg'].translation - self.rest['RightUpLeg'].translation
        l.z = 0
        self.fwd = l.normalized().cross(Vector((0, 0, 1)))
        self.fwd0 = self.fwd.copy()          # avanti della posa di riposo
        toes = [k for k in ('LeftToeBase', 'RightToeBase') if k in self.M] or ['LeftFoot', 'RightFoot']
        self.floor = min(m.translation.z for k in toes for m in self.M[k])
        hz = sorted(m.translation.z for m in self.M['Hips'])
        self.hip_h = hz[len(hz) // 2] - self.floor
        # radice: toglie l'avanzamento orizzontale (le BVH CMU camminano davvero), lascia il sobbalzo
        hp = [m.translation for m in self.M['Hips']]
        self.drift = (hp[-1] - hp[0]) / max(1, self.n - 1)
        self.drift.z = 0
        if self.drift.length * self.fps > 1e-3 * self.hip_h * 10:
            self.fwd = self.drift.normalized()       # BVH che cammina davvero: avanti = direzione di marcia
        # chi resta con la stessa matrice di bpy: si eliminano gli oggetti importati alla fine (vedi drop)

    def window(self, t0, t1):
        """tratto rettilineo di una clip che cammina davvero: deriva e direzione di marcia misurate lì"""
        i0, i1 = int(t0 * self.fps), min(self.n - 1, int(t1 * self.fps))
        hp = [m.translation for m in self.M['Hips']]
        d = (hp[i1] - hp[i0]); d.z = 0
        self.drift = d / max(1, i1 - i0)
        self.fwd = d.normalized()
        self.base = hp[i0] - self.drift * i0

    def sample(self, t, loop=True):
        """matrici (Quaternion rotazione, Vector posizione) di ogni osso al tempo t (s) del ciclo"""
        x = t * self.fps
        if loop:
            x = x % (self.n - 1)
        x = max(0.0, min(self.n - 1.0001, x))
        i = int(x); a = x - i
        out = {}
        for n, L in self.M.items():
            m0, m1 = L[i], L[i + 1]
            q = _q(m0).slerp(_q(m1), a)
            p = m0.translation.lerp(m1.translation, a) - self.drift * (i + a)
            out[n] = (q, p)
        return out

    def drop(self):
        for o in list(self.arm.children) + [self.arm]:
            bpy.data.objects.remove(o, do_unlink=True)


class Retarget:
    """applica una Clip a una HFigure (scheletro game_engine) e restituisce, per un tempo t, le matrici di posa"""
    def __init__(self, fig, clip):
        self.fig, self.clip = fig, clip
        ad = fig.arm.data
        self.A = {b.name: b.matrix_local.copy() for b in ad.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in ad.bones}
        self.order = [b.name for b in ad.bones]                 # i genitori vengono prima dei figli
        # allineamento: avanti della clip -> avanti della figura (+Y)
        l = fig.heads['thigh_l'] - fig.heads['thigh_r']; l.z = 0
        ftgt = l.normalized().cross(Vector((0, 0, 1)))
        self.Q = yaw(clip.fwd0, ftgt)             # riposo -> riposo
        self.G = yaw(self.Q @ clip.fwd, ftgt)     # direzione di marcia -> +Y
        self.scale = (fig.heads['pelvis'].z) / clip.hip_h
        self.map = {b: s for b, s in clip.map.items() if b in self.A and s in clip.rest}
        self.S = {}
        for b, s in self.map.items():
            if b in SWING:
                dt = (fig.tails[b] - fig.heads[b]) if b in fig.tails else (Vector(self.A[b].col[1][:3]))
                ds = self.Q @ (clip.rest_tail[s] - clip.rest[s].translation)
                if dt.length > 1e-6 and ds.length > 1e-6:
                    self.S[b] = dt.normalized().rotation_difference(ds.normalized())
        self.hips0 = getattr(clip, 'base', clip.M['Hips'][0].translation).copy()

    def solve(self, t, root_off=Vector((0, 0, 0)), loop=True, extra=None):
        """matrici di posa (spazio dell'armatura) di tutte le ossa"""
        smp = self.clip.sample(t, loop)
        Q = self.Q
        R = {}
        for b, s in self.map.items():
            qs, ps = smp[s]
            q0 = _q(self.clip.rest[s])
            d = Q @ qs @ q0.inverted() @ Q.inverted()
            sw = self.S.get(b, Quaternion())
            R[b] = self.G @ d @ sw @ _q(self.A[b])
        if extra:
            extra(R, smp, t)
        return self.fk(R, smp, root_off)

    def fk(self, R, smp, root_off=Vector((0, 0, 0))):
        Q = self.Q
        M = {}
        for b in self.order:
            p = self.parent[b]
            if b == 'pelvis' and b in R:
                qs, ps = smp['Hips']
                off = self.G @ (Q @ (ps - self.hips0)) * self.scale
                off.z = (ps.z - self.clip.floor) * self.scale - self.A['pelvis'].translation.z
                head = self.A['pelvis'].translation + Vector((off.x, off.y, off.z)) + root_off
                M[b] = Matrix.Translation(head) @ R[b].to_matrix().to_4x4()
                continue
            if p is None:
                M[b] = self.A[b].copy()
                continue
            loc = M[p] @ (self.A[p].inverted() @ self.A[b].translation)
            if b in R:
                M[b] = Matrix.Translation(loc) @ R[b].to_matrix().to_4x4()
            else:
                M[b] = M[p] @ self.A[p].inverted() @ self.A[b]
        self.last = (R, smp, root_off)
        return M

    def ik_leg(self, M, side, want):
        """sposta la caviglia in «want» (spazio dell'armatura) ruotando coscia e tibia nel piano del ginocchio;
        il piede conserva la sua rotazione nel mondo.  Restituisce le nuove matrici."""
        R, smp, root_off = self.last
        th, ca = 'thigh_' + side, 'calf_' + side
        H = M[th].translation; K = M[ca].translation; A = M['foot_' + side].translation
        L1 = (K - H).length; L2 = (A - K).length
        d = want - H
        dl = max(1e-4, min(d.length, L1 + L2 - 1e-4))
        u = d.normalized()
        n = d.cross(K - H)
        if n.length < 1e-6:
            n = Vector((1, 0, 0))
        n.normalize()
        w = n.cross(u)
        if w.dot(K - H) < 0:
            w = -w
        ca_ = max(-1.0, min(1.0, (L1 * L1 + dl * dl - L2 * L2) / (2 * L1 * dl)))
        al = math.acos(ca_)
        K2 = H + u * (math.cos(al) * L1) + w * (math.sin(al) * L1)
        A2 = H + u * dl
        q1 = (K - H).normalized().rotation_difference((K2 - H).normalized())
        R = dict(R)
        R[th] = q1 @ R[th]
        q2 = (q1 @ (A - K)).normalized().rotation_difference((A2 - K2).normalized())
        R[ca] = q2 @ q1 @ R[ca]
        return self.fk(R, smp, root_off)

    def apply(self, M):
        """imposta matrix_basis di ogni osso dalle matrici di posa, senza aggiornare la scena"""
        pb = self.fig.arm.pose.bones
        for b in self.order:
            p = self.parent[b]
            if p is None:
                basis = self.A[b].inverted() @ M[b]
            else:
                basis = (self.A[p].inverted() @ self.A[b]).inverted() @ M[p].inverted() @ M[b]
            pb[b].matrix_basis = basis

    def canon(self, M):
        """sistemi dei giunti di gg_human (per le parti rigide: elmi, armi, scudi, suole)"""
        import gg_human as GH
        fig = self.fig
        J = {b: M[b] @ self.A[b].inverted() @ fig.Jrest[b] for b in M if b in fig.Jrest}
        c = {}
        for b, jn in GH.JOINT_OF.items():
            if b in ('hand_r', 'hand_l'):
                c[jn] = J[b] @ fig.Jrest[b].to_3x3().to_4x4().inverted()
            else:
                c[jn] = J[b]
        c['torso'] = J['spine_02']
        c['root'] = Matrix.Identity(4)
        return c


def stance_speed(rt, samples=60):
    """velocità di avanzamento che tiene fermo il piede d'appoggio: media della velocità all'indietro dei piedi
    nei campioni in cui il piede è più basso (contatto con il terreno)"""
    T = rt.clip.duration
    pts = {'foot_l': [], 'foot_r': []}
    for k in range(samples + 1):
        t = T * k / samples
        M = rt.solve(t)
        for f in pts:
            pts[f].append((t, M[f].translation.copy()))
    vs = []
    for f, L in pts.items():
        zs = sorted(p.z for _, p in L)
        zc = zs[int(len(zs) * 0.35)]
        for (t0, p0), (t1, p1) in zip(L, L[1:]):
            if p0.z <= zc and p1.z <= zc and t1 > t0:
                vs.append(-(p1.y - p0.y) / (t1 - t0))
    vs.sort()
    return vs[len(vs) // 2] if vs else 0.0
