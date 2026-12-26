"""Forward kinematics for position-bearing motion capture channels."""
import numpy as np
from scipy.spatial.transform import Rotation


def read_bvh(path):
    header, motion = path.read_text().split('MOTION')
    names, parents, stack = [], [], []
    for line in header.splitlines():
        row = line.strip().split()
        if not row:
            continue
        if row[0] in ('ROOT', 'JOINT'):
            names.append(row[1])
            parents.append(stack[-1] if stack else -1)
        elif row[0] == '{':
            stack.append(len(names)-1)
        elif row[0] == '}':
            stack.pop()
        elif row[0] == 'CHANNELS':
            if row[1:] != '6 Xposition Yposition Zposition Zrotation Xrotation Yrotation'.split():
                raise ValueError('Required transform convention differs')
    if stack or len(set(names)) != len(names) or parents.count(-1) != 1:
        raise ValueError('Invalid hierarchy')
    size, step, text = motion.strip().split('\n', 2)
    dt = float(step.split(':')[1])
    count = int(size.split(':')[1])
    m = np.fromstring(text, sep=' ').reshape(count,len(names),6)
    if not np.isfinite(m).all() or dt <= 0:
        raise ValueError('Invalid frame or clock')
    # Every joint supplies local position on each frame. OFFSET is the bind pose.
    p = m[:,:,:3].copy()
    r = Rotation.from_euler('ZXY',m[:,:,3:].reshape(-1,3),degrees=True).as_matrix().reshape(count,len(names),3,3)
    for j, parent in enumerate(parents):
        if parent < 0:
            continue
        p[:,j] = p[:,parent] + np.einsum('nij,nj->ni',r[:,parent],p[:,j])
        r[:,j] = r[:,parent] @ r[:,j]
    return dt, dict(zip(names,p.transpose(1,0,2)))


def extract_capture(path, c):
    dt, joints = read_bvh(path)
    skip = round(1/(dt*c['rate']))
    if skip < 1 or abs(dt*skip*c['rate']-1)>c['rate_tolerance']:
        raise ValueError('Expected an integral downsample')
    h,s,head = (joints[c[k]][::skip] for k in ['root','chest','head'])
    paws = np.stack([joints[k][::skip] for k in c['paws']],1)
    up = c['up']
    axis = s-h
    axis[:,up] = 0
    length = np.linalg.norm(axis,axis=1)
    if np.min(length)<c['min_axis']:
        raise ValueError('Indeterminate facing axis')
    axis /= length[:,None]
    d = c['reference_length']
    along = np.einsum('nki,ni->nk',paws-np.stack((s,s,h,h),1),axis)/d
    target = np.concatenate((along,paws[:,:,up]/d),1)
    body = (h+s)/2
    speeds = np.einsum('ni,ni->n',np.gradient(body,axis=0),axis)*c['rate']/d
    foot_speed = np.linalg.norm(np.gradient(paws,axis=0),axis=2)*c['rate']/d
    return dict(target=target,root=h/d,chest=s/d,head=head/d,speeds=speeds,foot_speed=foot_speed,
                frames=len(joints[c['root']]),frequency=1/dt,min_axis=min(length),median_axis=np.median(length))


