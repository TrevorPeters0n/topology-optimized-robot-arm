"""Small independent linear-elastic FE solver on a voxel grid (mm, N, MPa).

* 8-node cubes with Wilson incompatible modes (no shear locking in bending), stiffness scaled
  by the solid fraction of each voxel (3 x 3 x 3 sub-samples), so curved walls keep their area.
* Conjugate gradients preconditioned by smoothed-aggregation multigrid (pyamg) with the six
  rigid-body modes.
* Loads are applied as the smallest nodal forces with a given resultant force and moment
  (RBE3 type); interface motion is the least-squares rigid motion of the same nodes."""
from __future__ import annotations
import math, time
import numpy as np, scipy.sparse as sp
import numba as nb

# ------------------------------------------------------------------ voxeliser
@nb.njit(cache=True)
def _hits(V, F, x0, z0, dx, nx, nz):
    cnt = np.zeros((nx, nz), np.int32); X = []; I = []
    for f in range(F.shape[0]):
        a, b, c = V[F[f, 0]], V[F[f, 1]], V[F[f, 2]]
        d = (b[0] - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (b[2] - a[2])
        if abs(d) < 1e-14: continue
        i0 = max(0, int(math.ceil((min(a[0], b[0], c[0]) - x0) / dx))); i1 = min(nx - 1, int(math.floor((max(a[0], b[0], c[0]) - x0) / dx)))
        k0 = max(0, int(math.ceil((min(a[2], b[2], c[2]) - z0) / dx))); k1 = min(nz - 1, int(math.floor((max(a[2], b[2], c[2]) - z0) / dx)))
        for i in range(i0, i1 + 1):
            px = x0 + i * dx
            for k in range(k0, k1 + 1):
                pz = z0 + k * dx
                u = ((px - a[0]) * (c[2] - a[2]) - (c[0] - a[0]) * (pz - a[2])) / d
                v = ((b[0] - a[0]) * (pz - a[2]) - (px - a[0]) * (b[2] - a[2])) / d
                if u >= 0 and v >= 0 and u + v <= 1:
                    X.append(a[1] + u * (b[1] - a[1]) + v * (c[1] - a[1])); I.append(i * nz + k); cnt[i, k] += 1
    return np.array(X), np.array(I), cnt

def voxelize(mesh, h, sub=3, pad=1):
    """Solid fraction per voxel; rays along y at jittered sub-sample columns."""
    lo, hi = mesh.bounds; n = np.ceil((hi - lo) / h - 1e-6).astype(int) + 2 * pad; o = lo - pad * h - (np.ceil((hi - lo) / h - 1e-6) * h - (hi - lo)) / 2
    s = h / sub; nx, ny, nz = n * sub; e = 1e-5 * h
    X, I, cnt = _hits(np.asarray(mesh.vertices, float), np.asarray(mesh.faces, np.int64), o[0] + s / 2 + e * 1.37, o[2] + s / 2 + e * 2.11, s, nx, nz)
    od = np.lexsort((X, I)); X, I = X[od], I[od]
    occ = _fill(X, I, nx, ny, nz, o[1] + s / 2, s)
    f = occ.reshape(n[0], sub, n[1], sub, n[2], sub).mean(axis=(1, 3, 5)); return f, o

@nb.njit(cache=True)
def _fill(X, I, nx, ny, nz, y0, s):
    occ = np.zeros((nx, ny, nz), np.float32); j = 0; n = len(X)
    while j < n:
        k = j
        while k < n and I[k] == I[j]: k += 1
        # drop duplicate crossings on shared edges
        u = [X[j]]
        for t in range(j + 1, k):
            if X[t] - u[-1] > 1e-7: u.append(X[t])
        ix, iz = I[j] // nz, I[j] % nz
        for t in range(0, len(u) - 1, 2):
            a = max(0, int(math.ceil((u[t] - y0) / s))); b = min(ny - 1, int(math.floor((u[t + 1] - y0) / s)))
            for y in range(a, b + 1): occ[ix, y, iz] = 1.0
        j = k
    return occ

# ------------------------------------------------------------------ element
def elasticity(E, nu):
    c = E / ((1 + nu) * (1 - 2 * nu)); D = np.zeros((6, 6)); D[:3, :3] = c * nu; D[range(3), range(3)] = c * (1 - nu); D[range(3, 6), range(3, 6)] = E / (2 * (1 + nu)); return D
CORN = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) * 2 - 1

def _B(g, h):
    B = np.zeros((6, 24)); d = np.array([[CORN[a, m] * np.prod([1 + CORN[a, n] * g[n] for n in range(3) if n != m]) / 8 for m in range(3)] for a in range(8)]) * 2 / h
    for a in range(8):
        x, y, z = d[a]; B[:, 3 * a:3 * a + 3] = [[x, 0, 0], [0, y, 0], [0, 0, z], [y, x, 0], [0, z, y], [z, 0, x]]
    return B

def element(E, nu, h):
    D = elasticity(E, nu); p = 1 / math.sqrt(3); K = np.zeros((24, 24)); Ka = np.zeros((9, 9)); L = np.zeros((9, 24))
    for g in CORN * p:
        B = _B(g, h); G = np.zeros((6, 9))
        for m in range(3):          # modes 1 - xi_m^2
            s = -2 * g[m] * 2 / h; v = [0, 0, 0]; v[m] = s; x, y, z = v
            G[:, 3 * m:3 * m + 3] = [[x, 0, 0], [0, y, 0], [0, 0, z], [y, x, 0], [0, z, y], [z, 0, x]]
        w = (h / 2) ** 3; K += B.T @ D @ B * w; Ka += G.T @ D @ G * w; L += G.T @ D @ B * w
    return K - L.T @ np.linalg.solve(Ka, L), D @ _B((0, 0, 0), h)

class Model:
    def __init__(self, mesh, h, E, nu, fmin=0.08):
        t = time.time(); f, self.o = voxelize(mesh, h); self.h = h
        lab = __import__("scipy.ndimage", fromlist=["label"]).label(f > fmin)[0]; big = np.argmax(np.bincount(lab[lab > 0])); f = np.where(lab == big, f, 0)
        self.el = np.argwhere(f > fmin); self.rho = f[tuple(self.el.T)]; n = np.array(f.shape) + 1
        nid = lambda ijk: (ijk[..., 0] * n[1] + ijk[..., 1]) * n[2] + ijk[..., 2]
        conn = nid(self.el[:, None, :] + (CORN[None] + 1) // 2); u, inv = np.unique(conn, return_inverse=True); self.conn = inv.reshape(conn.shape)
        self.X = self.o + h * np.stack([u // (n[1] * n[2]), (u // n[2]) % n[1], u % n[2]], 1); self.nn = len(u)
        self.Ke, self.S = element(E, nu, h); self.dof = (3 * self.conn[:, :, None] + np.arange(3)).reshape(len(self.el), 24)
        r = np.repeat(self.dof, 24, 1).ravel(); c = np.tile(self.dof, (1, 24)).ravel(); v = (self.rho[:, None] * self.Ke.ravel()).ravel()
        self.K = sp.csr_matrix((v, (r, c)), shape=(3 * self.nn,) * 2); self.ml = None; self.volume = float(self.rho.sum() * h**3); self.t_build = time.time() - t
        self.centre = self.o + h * (self.el + 0.5)

    def nodes(self, fn):
        m = np.flatnonzero(fn(self.X[:, 0], self.X[:, 1], self.X[:, 2]))
        if len(m) < 6: raise ValueError("interface selects too few nodes")
        return m

    def fix(self, nodes):
        import pyamg
        self.fixed = np.unique((3 * nodes[:, None] + np.arange(3)).ravel()); free = np.ones(3 * self.nn, bool); free[self.fixed] = False; self.free = np.flatnonzero(free)
        A = self.K[self.free][:, self.free].tocsr(); X = self.X - self.X.mean(0); B = np.zeros((3 * self.nn, 6))
        for a in range(3): B[a::3, a] = 1
        B[1::3, 3], B[2::3, 3] = -X[:, 2], X[:, 1]; B[0::3, 4], B[2::3, 4] = X[:, 2], -X[:, 0]; B[0::3, 5], B[1::3, 5] = -X[:, 1], X[:, 0]
        self.A = A; self.ml = pyamg.smoothed_aggregation_solver(A, B=B[self.free], strength=("symmetric", {"theta": 0.0}), max_coarse=400, presmoother=("block_gauss_seidel", {"sweep": "symmetric", "blocksize": 1}), postsmoother=("block_gauss_seidel", {"sweep": "symmetric", "blocksize": 1}))

    def load(self, nodes, F, M=(0, 0, 0), at=(0, 0, 0)):
        """Least-norm nodal forces on `nodes` with resultant F and moment M about `at`."""
        r = self.X[nodes] - np.asarray(at); G = np.zeros((6, 3 * len(nodes))); i = np.arange(len(nodes)) * 3
        for a in range(3): G[a, i + a] = 1
        G[3, i + 1], G[3, i + 2] = -r[:, 2], r[:, 1]; G[4, i], G[4, i + 2] = r[:, 2], -r[:, 0]; G[5, i], G[5, i + 1] = -r[:, 1], r[:, 0]
        q = G.T @ np.linalg.solve(G @ G.T, np.r_[F, M]); f = np.zeros(3 * self.nn); np.add.at(f, (3 * nodes[:, None] + np.arange(3)).ravel(), q); return f

    def solve(self, f, tol=1e-7):
        res = []; x = self.ml.solve(f[self.free], tol=tol, accel="cg", maxiter=400, residuals=res); u = np.zeros(3 * self.nn); u[self.free] = x; self.relres = res[-1] / res[0]; return u

    def motion(self, u, nodes, at):
        """Rigid translation (mm, at point `at`) and rotation (rad) of an interface."""
        r = self.X[nodes] - np.asarray(at); G = np.zeros((3 * len(nodes), 6)); i = np.arange(len(nodes)) * 3
        for a in range(3): G[i + a, a] = 1
        G[i + 1, 3], G[i + 2, 3] = -r[:, 2], r[:, 1]; G[i, 4], G[i + 2, 4] = r[:, 2], -r[:, 0]; G[i, 5], G[i + 1, 5] = -r[:, 1], r[:, 0]
        x = np.linalg.lstsq(G, u.reshape(-1, 3)[nodes].ravel(), rcond=None)[0]; return x[:3], x[3:]

    def stress(self, u):
        s = u[self.dof] @ self.S.T; return s          # xx yy zz xy yz zx at element centres, solid-material stress

def von_mises(s):
    return np.sqrt(0.5 * ((s[:, 0] - s[:, 1])**2 + (s[:, 1] - s[:, 2])**2 + (s[:, 2] - s[:, 0])**2) + 3 * (s[:, 3]**2 + s[:, 4]**2 + s[:, 5]**2))

def validate():
    """Cantilever 120 x 12 x 20 mm, tip load: Timoshenko beam theory vs this solver."""
    import trimesh; E, nu = 2100.0, 0.35; b, hh, L, F = 12.0, 20.0, 120.0, 50.0; rows = []
    m = trimesh.creation.box(extents=(L, b, hh)); m.apply_translation((L / 2, 0, 0)); I = b * hh**3 / 12; Gm = E / 2 / (1 + nu); k = 10 * (1 + nu) / (12 + 11 * nu)
    ref = F * L**3 / (3 * E * I) + F * L / (k * Gm * b * hh); sref = F * (L / 2) * (hh / 2) / I
    for h in (4.0, 2.0, 1.0):
        M = Model(m, h, E, nu); M.fix(M.nodes(lambda x, y, z: x < 1e-6)); tip = M.nodes(lambda x, y, z: x > L - 1e-6)
        u = M.solve(M.load(tip, (0, 0, -F), at=(L, 0, 0))); d, _ = M.motion(u, tip, (L, 0, 0)); s = M.stress(u); c = M.centre
        pick = (abs(c[:, 0] - L / 2) <= h / 2 + 1e-6) & (c[:, 2] > hh / 2 - h); sx = s[pick, 0].mean() * (hh / 2) / (hh / 2 - h / 2)
        rows.append((h, -d[2], ref, (-d[2] / ref - 1) * 100, sx, sref, (sx / sref - 1) * 100, 3 * M.nn))
        print(f"h={h}: tip {-d[2]:.4f} mm vs {ref:.4f} ({rows[-1][3]:+.2f} %), bending stress {sx:.3f} vs {sref:.3f} MPa ({rows[-1][6]:+.2f} %), {3*M.nn} dof, residual {M.relres:.1e}")
    return rows
if __name__ == "__main__": validate()
