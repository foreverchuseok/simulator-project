"""균형체인(보상체인) 체결부 · 카 하부 주 횡빔/독립 보조 프레임 · 실사 체인 링크 GLB 생성기.

참고 자료:
- 현장사진 (Resized_20261108_101219_1794100362976.jpeg):
  균형추 하부 프레임 아래 용접 브라켓 + U-볼트 주 체결 +
  프레임 빔 웹 관통홀을 지나는 안전 와이어로프 + 클립 이중체결.
- KoELSA 검사기준 [별표22] 엘리베이터 안전기준 9.6.3 / 9.6.4 (2024-3-1 종전 표준화):
  추가적인 보호조치는 체인 연결부(주 고정부)와 다른 부재(별도 프레임)에 연결. 완충기 충돌판 연결 불가.

이중체결 구조 (contractVersion 3 — 카 하부 독립 보조 프레임 분리 & 와이어로프 꼬임 UV 적용):
- 균형추 하부 (HitchAssembly_Cwt):
  주 체결(노란 용접 브라켓 + U-볼트 → 1번 링크)과 균형추 본체 하부 프레임(196mm 빔 웹 관통홀)을
  지나는 안전 와이어로프 + 클립 2개. 파단 시 2번 링크가 팽팽한 V(셰이프 키 Taut)에 걸린다.
- 카 하부 (CarCrossBeam + CarSafetyBeam + HitchAssembly_Car):
  주 횡빔(CarCrossBeam)은 구멍 없이 주 체결(노란 브라켓 + U-볼트)만 담당한다.
  카 하부 플랫폼 종통 채널의 뒤쪽(-Z 300mm)에 완전히 별도로 볼트 체결된 독립 보조 프레임(CarSafetyBeam)과
  전용 U-볼트 앵커를 설치해, 주 횡빔 자체가 탈락하더라도 독립 보조 프레임에 연결된 안전 와이어로프가
  2번 링크를 붙잡아 체인 추락을 방지한다.
- 와이어로프 외형:
  모든 안전 와이어로프 튜브에 호길이 기반 연속 UV(u=길이/피치, v=둘레 0..1)를 굽고,
  JS(js/comp-chain.js)에서 6연선 아연도금 와이어로프 텍스처 + 노멀맵을 적용한다.

좌표: 앱 Three.js Y-up → T(x, y, z) = (x, -z, y) 로 Blender 변환.
체결부 원점 = 주 프레임(빔) 하면 · 체인 X · 주 빔 깊이 중심 Z.
내보내기: models/gltf/comp_chain_hitch.glb (루트 CompChainRoot, extras 치수 계약 포함).
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_guide_shoe as common  # T, box, cylinder, subtract, join, material, finish
import bpy
import bmesh
from mathutils import Vector

T = common.T
box = common.box
cylinder = common.cylinder
subtract = common.subtract
join = common.join
material = common.material
finish = common.finish

ROOT = common.ROOT
OUTPUT_PATH = ROOT / "models/gltf/comp_chain_hitch.glb"

# ── 공용 치수 계약 (js/comp-chain.js 가 GLB extras 에서 읽어 대조) ──
CONTRACT_VERSION = 3
CHAIN_X_OFFSET = 0.34        # 좌/우 2본 균형체인 X (±0.34m, 완충기 충돌판 ±0.12m 회피)
CAR_BEAM_LEN = 1.12          # 카 하부 보상체인 주 횡빔 폭 (플랫폼 stringer ±0.51m 커버)
CAR_BEAM_H = 0.080           # 주 횡빔 높이
CAR_BEAM_D = 0.110           # 주 횡빔 깊이 (Z)
CAR_BEAM_T = 0.007           # C채널 판 두께
# 카 하부 이중체결 전용 독립 보조 프레임 (주 횡빔 뒤쪽 -Z 300mm, 플랫폼 종통 채널에 별도 볼트 체결)
CAR_SEC_Z_OFFSET = -0.300    # 주 횡빔(-0.78) 대비 -Z 오프셋 → 카 로컬 z = -1.08m
CAR_SEC_BEAM_H = 0.056       # 보조 프레임 높이 (하면은 주 횡빔 하면보다 +24mm 위)
CAR_SEC_BEAM_D = 0.068       # 보조 프레임 깊이 (z ∈ [-1.114, -1.046], 종통 채널 후단 -1.225 안쪽)
CAR_SEC_BEAM_T = 0.006       # 보조 프레임 판 두께
CAR_SEC_BOT_Y = CAR_BEAM_H - CAR_SEC_BEAM_H   # 주 횡빔 하면 기준 보조 프레임 하면 Y (+0.024m)
CAR_SEC_UBOLT_HALF_X = 0.016
CAR_SEC_ANCHOR_Y = CAR_SEC_BOT_Y - 0.036      # 보조 프레임 전용 U-볼트 바닥 봉 중심 Y (-0.012m)
CWT_BEAM_D = 0.196           # counterweight.py Bottom beam 깊이(CWT_D - 0.004) — JS 가 S.CWT_D 와 대조

# 주 고정 브라켓 + U-볼트 (원점 = 프레임 하면 y=0)
BRK_W = 0.096
BRK_D = 0.074
BRK_H = 0.042
UBOLT_HALF_X = 0.019         # U-볼트 두 다리 중심 간격의 절반 (폭 38mm)
UBOLT_WIRE_R = 0.0052        # U-볼트 봉 반지름 (Ø10.4mm)
UBOLT_BOTTOM_Y = -0.092      # U-볼트 바닥 봉 중심 Y (X 방향 봉 → 1번 링크 YZ 면)

# 실사 균형체인 링크 유닛 (외장 56mm × 외폭 29mm × 선경 8.4mm → 피치 40mm)
LINK_WIRE_R = 0.0042
LINK_OUTER_L = 0.056
LINK_OUTER_W = 0.029
LINK_PITCH = LINK_OUTER_L - 4.0 * LINK_WIRE_R + 0.0008   # 맞물린 인접 링크 중심 간 거리 (≈ 0.040m)
LINK_INNER_HALF = LINK_OUTER_L / 2 - 2 * LINK_WIRE_R     # 링크 중심 → 안쪽 끝 (0.0196)
LINK_BEND_C = LINK_OUTER_L / 2 - LINK_WIRE_R             # 링크 중심 → 굽힘부 선 중심 (0.0238)
LINK1_Y = UBOLT_BOTTOM_Y + UBOLT_WIRE_R - LINK_INNER_HALF  # 1번 링크 안쪽 위끝이 U-볼트 봉 위에 얹힘
LINK2_Y = LINK1_Y - LINK_PITCH                             # 2번 링크 중심 (와이어 통과)

# 이중체결 안전 와이어로프 (Ø8.4mm 6×19 연선)
WIRE_R = 0.0042              # 안전 와이어로프 반지름 (Ø8.4mm)
WIRE_UV_PITCH = 0.046        # 6연선 1피치 길이(≈ 5.5d) — UV 타일링 기준
WIRE_HOLE_UP = 0.034         # 균형추 관통홀 중심: 빔 하면 위 34mm (빔 웹)
WIRE_HOLE_R = 0.011          # 관통홀 반지름 (Ø22)
SLEEVE_T = 0.002             # 구멍 테 보강 링 두께 (빔 면 위 돌출)
SLEEVE_R = 0.018             # 보강 링 바깥 반지름
SLACK_BEND_R = 0.022         # 균형추 느슨한 고리: 구멍 출구에서 아래로 꺾이는 반경(부드러운 와이어 곡률)
SLACK_BOT_R = 0.046          # 균형추 느슨한 고리 바닥 원호 반경(1번 링크와 여유)
EDGE_R = 0.003               # 팽팽한 V 가 감싸는 빔 하단 모서리 라운드
WIRE_SLACK_BOT_Y = LINK2_Y - 0.005   # 느슨한 고리 최하단 선 중심: 2번 링크 개구 하부(무하중)
TAIL_GAP = 2 * WIRE_R + 0.0012       # 클립에 같이 물린 꼬리 가닥 간격(X)
CLIP_FRACS = (0.25, 0.62)            # 직선 가닥 위 클립 위치 비율
TAIL_FRACS = (0.08, 0.82)            # 꼬리 가닥 범위 비율

# 경로 구간별 점 개수 — 느슨/팽팽 두 상태가 같은 토폴로지여야 셰이프 키가 성립한다
N_HOLE, N_EXIT, N_FACE, N_CORNER, N_SIDE, N_BOT = 6, 8, 4, 6, 10, 14
N_CAR_ANC, N_CAR_UP, N_CAR_TURN, N_CAR_LOW = 10, 18, 16, 20
N_TAIL = 9
TUBE_SEGS = 12


# ─────────────────────────────── 균형추 와이어 경로 ───────────────────────────────
def _arc(cz, cy, r, a0, a1, n, include_end=False):
    """(z, y) 평면 원호 — a0→a1 (라디안), n 점(끝점 제외가 기본)."""
    m = n if not include_end else n - 1
    return [(cz + r * math.cos(a0 + (a1 - a0) * k / m), cy + r * math.sin(a0 + (a1 - a0) * k / m)) for k in range(n)]


def _line(p0, p1, n, include_end=False):
    m = n if not include_end else n - 1
    return [(p0[0] + (p1[0] - p0[0]) * k / m, p0[1] + (p1[1] - p0[1]) * k / m) for k in range(n)]


def _bezier(ctrl, n, include_end=False):
    """3D 베지어 곡선(2차/3차 지원) 균일 파라미터 샘플링."""
    pts = [Vector(p) for p in ctrl]
    m = n if not include_end else n - 1
    out = []
    for k in range(n):
        t = k / m
        q = list(pts)
        while len(q) > 1:
            q = [q[i].lerp(q[i + 1], t) for i in range(len(q) - 1)]
        out.append((q[0].x, q[0].y, q[0].z))
    return out


def _tangent_point(e, c, r):
    """점 e 에서 원(c, r)에 긋는 접선의 접점 — 와이어가 원을 시계 방향(바깥→바닥)으로 감는 쪽."""
    dz, dy = e[0] - c[0], e[1] - c[1]
    beta = math.atan2(dy, dz)
    ac = math.acos(max(-1.0, min(1.0, r / math.hypot(dz, dy))))
    for a in (beta + ac, beta - ac):
        t = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
        if (t[0] - e[0]) * math.sin(a) - (t[1] - e[1]) * math.cos(a) > 0:
            return t
    raise ValueError("tangent point not found")


def _hole_y():
    """구멍 안 와이어 선 중심 — 고리 무게로 구멍 바닥에 얹힌다(두 상태 공통)."""
    return WIRE_HOLE_UP - WIRE_HOLE_R + WIRE_R


def _front_half(state, half_d, ybot):
    """균형추 앞쪽 반 고리 (z,y) 점열: 구멍 중심 → 앞면 출구 굽힘 → 면 → 모서리 → 직선 → 바닥(최하단 포함).
    반환: (점열, 직선 구간 시작/끝 (z,y))."""
    yw = _hole_y()
    z_exit = half_d + SLEEVE_T
    pts = _line((0.0, yw), (z_exit, yw), N_HOLE)
    if state == "slack":
        rb = SLACK_BEND_R
        c2 = (0.0, ybot + SLACK_BOT_R)
        delta = 0.0
        for _ in range(8):
            e = (z_exit + rb * math.cos(-delta), yw - rb + rb * math.sin(-delta))
            tp = _tangent_point(e, c2, SLACK_BOT_R)
            delta = math.atan2(e[0] - tp[0], e[1] - tp[1])
        pts += _arc(z_exit, yw - rb, rb, math.pi / 2, -delta, N_EXIT)
        pts += _line(e, tp, N_FACE + N_CORNER + N_SIDE)
        a_t = math.atan2(tp[1] - c2[1], tp[0] - c2[0])
        pts += _arc(c2[0], c2[1], SLACK_BOT_R, a_t, -math.pi / 2, N_BOT, include_end=True)
        return pts, e, tp
    lip_y = WIRE_HOLE_UP - WIRE_HOLE_R
    pts += _arc(z_exit, lip_y, WIRE_R, math.pi / 2, 0.0, N_EXIT)
    z_face = z_exit + WIRE_R
    c1 = (half_d - 0.001, EDGE_R)
    r1 = z_face - c1[0]
    c2 = (0.0, ybot + LINK_WIRE_R + WIRE_R)
    r2 = LINK_WIRE_R + WIRE_R
    pts += _line((z_face, lip_y), (z_face, c1[1]), N_FACE)
    dz, dy = c2[0] - c1[0], c2[1] - c1[1]
    L = math.hypot(dz, dy)
    phi = math.atan2(dy, dz)
    ac = math.acos(max(-1.0, min(1.0, (r1 - r2) / L)))
    alpha = None
    for cand in (phi + ac, phi - ac):
        if math.sin(cand) * dz - math.cos(cand) * dy > 0:
            alpha = cand
    while alpha > 0:
        alpha -= 2 * math.pi
    pts += _arc(c1[0], c1[1], r1, 0.0, alpha, N_CORNER)
    p_from = (c1[0] + r1 * math.cos(alpha), c1[1] + r1 * math.sin(alpha))
    p_to = (c2[0] + r2 * math.cos(alpha), c2[1] + r2 * math.sin(alpha))
    pts += _line(p_from, p_to, N_SIDE)
    pts += _arc(c2[0], c2[1], r2, alpha, -math.pi / 2, N_BOT, include_end=True)
    return pts, p_from, p_to


def wire_loop_cwt(state, half_d, ybot):
    """균형추 닫힌 고리 (x,y,z) 점열 + 앞쪽 직선 가닥 양끝(x,y,z)."""
    front, s0, s1 = _front_half(state, half_d, ybot)
    back = [(-z, y) for (z, y) in reversed(front[1:-1])]
    loop = [(0.0, y, z) for (z, y) in front + back]
    return loop, (0.0, s0[1], s0[0]), (0.0, s1[1], s1[0])


def loop_length(pts):
    return sum((Vector(pts[i]) - Vector(pts[i - 1])).length for i in range(len(pts)))


def solve_taut_bottom_cwt(half_d):
    """균형추 느슨한 고리와 와이어 길이가 같아지는 팽팽한 V 최하단 선 중심 Y (이분법)."""
    target = loop_length(wire_loop_cwt("slack", half_d, WIRE_SLACK_BOT_Y)[0])
    lo, hi = -0.40, WIRE_SLACK_BOT_Y
    for _ in range(60):
        mid = (lo + hi) / 2
        if loop_length(wire_loop_cwt("taut", half_d, mid)[0]) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ─────────────────────────────── 카 하부 독립 보조 프레임 와이어 경로 ───────────────────────────────
def wire_loop_car(state, ybot_taut=None):
    """카 하부 독립 보조 프레임(z=-0.300, U-볼트 봉 y=-0.012) ↔ 체인 2번 링크(z=0, y=-0.1464) 3D 안전 와이어 고리.
    - 주 횡빔(CarCrossBeam)과 주 브라켓을 완전히 비켜 가고, 2번 링크 개구를 -Z→+Z로 통과한 뒤
      바깥쪽(+X)으로 2·3번 링크를 여유 있게 감고 돌아 자연스러운 현수선 처짐으로 보조 프레임 U-볼트에 복귀한다.
    - 반환: (닫힌 루프 점열, 클립 배치용 3D 베지어 제어점 리스트).
    """
    zc = CAR_SEC_Z_OFFSET
    yc = CAR_SEC_ANCHOR_Y
    r_anc = UBOLT_WIRE_R + WIRE_R + 0.0008  # 보조 프레임 U-볼트 바닥 봉을 감는 반경 (10.2mm)

    if state == "slack":
        # 1. 보조 프레임 U-볼트 봉 뒤·위쪽 반원 감김 (체인 방향 -25°의 정반대 155° 중심, C1 접선 일치)
        a_bot = math.radians(-115.0)   # 하단 뒤쪽 (-115°), 접선 (+0.91, -0.42) 반대로 진입
        a_top = math.radians(65.0)     # 상단 앞쪽 (+65°), 접선 (+0.91, -0.42) 방향 출발
        anc_pts = []
        for k in range(N_CAR_ANC):
            t = k / N_CAR_ANC
            ang = a_bot - math.pi * t  # -115° → -205°(=155°) → -295°(=+65°) 정확히 180° 반원
            x = 0.005 * (1 - t) + (-0.004) * t
            anc_pts.append((x, yc + r_anc * math.sin(ang), zc + r_anc * math.cos(ang)))
        p_top = (-0.004, yc + r_anc * math.sin(a_top), zc + r_anc * math.cos(a_top))
        p_bot = (0.005, yc + r_anc * math.sin(a_bot), zc + r_anc * math.cos(a_bot))

        # 2. 윗가닥: U-볼트 상단 접선(+0.91, -0.42)으로 매끄럽게 출발 → 완만하게 처지며 2번 링크 개구 진입
        p_link_in = (0.0, LINK2_Y - 0.0036, 0.0)   # 2번 링크 개구 한가운데 (위 11.4mm, 아래 11.8mm 여유)
        up_ctrl = [
            p_top,
            (-0.002, p_top[1] - 0.042, p_top[2] + 0.091),
            (-0.001, -0.118, -0.095),
            p_link_in,
        ]
        up_pts = _bezier(up_ctrl, N_CAR_UP, include_end=False)

        # 3. 앞쪽 2번 링크 통과 + 바깥쪽(+X)으로 2·3번 링크 비간섭 턴
        p_turn_end = (0.025, LINK2_Y - 0.036, -0.028)
        turn_ctrl = [
            p_link_in,
            (0.005, LINK2_Y - 0.007, 0.030),    # 2번 링크 앞쪽 통과
            (0.029, LINK2_Y - 0.022, 0.016),    # 2번 링크 바깥(+X) 우회 (2번 링크 외곽 14.5mm와 10mm+ 여유)
            p_turn_end,
        ]
        turn_pts = _bezier(turn_ctrl, N_CAR_TURN, include_end=False)

        # 4. 아랫가닥: 체인 아래로 자연스럽게 배가 처진 현수선 곡선 → U-볼트 하단 접선(-0.91, +0.42)으로 복귀
        low_ctrl = [
            p_turn_end,
            (0.022, LINK2_Y - 0.056, -0.115),   # 자연스러운 자중 처짐(배가 아래로 둥글게 늘어짐)
            (0.012, p_bot[1] - 0.048, p_bot[2] + 0.088),  # U-볼트 하단 접선 정렬 (클립 2개 체결 구간)
            p_bot,
        ]
        low_pts = _bezier(low_ctrl, N_CAR_LOW, include_end=False)

        loop = anc_pts + up_pts + turn_pts + low_pts
        return loop, low_ctrl

    # taut — 주 횡빔/브라켓 탈락 시 보조 프레임 U-볼트 아래로 수직 팽팽하게 매달림 (길이 보존)
    yb = ybot_taut if ybot_taut is not None else -0.34
    r_bot = LINK_WIRE_R + WIRE_R
    # 상단 U-볼트 봉 위 반원(0 → π)
    anc_pts = []
    for k in range(N_CAR_ANC):
        t = k / N_CAR_ANC
        ang = math.pi * t
        x = 0.004 * (1 - t) + (-0.004) * t
        anc_pts.append((x, yc + r_anc * math.sin(ang), zc - r_anc * math.cos(ang)))
    p_top = (-0.004, yc, zc + r_anc)
    p_bot = (0.004, yc, zc - r_anc)
    p_b1 = (-0.004, yb + r_bot, zc + r_bot)
    p_b2 = (0.004, yb + r_bot, zc - r_bot)
    up_pts = _bezier([p_top, p_top, p_b1, p_b1], N_CAR_UP, include_end=False)
    turn_pts = []
    for k in range(N_CAR_TURN):
        t = k / N_CAR_TURN
        ang = -math.pi * t
        x = -0.004 * (1 - t) + 0.004 * t
        turn_pts.append((x, yb + r_bot + r_bot * math.sin(ang), zc + r_bot * math.cos(ang)))
    low_ctrl = [p_b2, (0.004, yb + (yc - yb) * 0.33, zc - r_anc * 0.8),
                (0.004, yb + (yc - yb) * 0.67, zc - r_anc * 0.9), p_bot]
    low_pts = _bezier(low_ctrl, N_CAR_LOW, include_end=False)
    return anc_pts + up_pts + turn_pts + low_pts, low_ctrl


def solve_taut_bottom_car():
    """카 하부 느슨한 고리와 길이가 같아지는 팽팽한 상태 최하단 Y."""
    target = loop_length(wire_loop_car("slack")[0])
    lo, hi = -0.55, -0.10
    for _ in range(60):
        mid = (lo + hi) / 2
        if loop_length(wire_loop_car("taut", mid)[0]) > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _eval_bezier(ctrl, t):
    q = [Vector(p) for p in ctrl]
    while len(q) > 1:
        q = [q[i].lerp(q[i + 1], t) for i in range(len(q) - 1)]
    return q[0]


def _eval_bezier_tangent(ctrl, t):
    eps = 1e-4
    p0 = _eval_bezier(ctrl, max(0.0, t - eps))
    p1 = _eval_bezier(ctrl, min(1.0, t + eps))
    return (p1 - p0).normalized()


# ─────────────────────────── 메시 조립 (셰이프 키 + UV) ───────────────────────────
class MeshData:
    """정점(앱 좌표)·UV·면·면 재질 인덱스·스무스 여부를 모은다. 같은 호출 순서 = 같은 토폴로지."""

    def __init__(self):
        self.verts, self.uvs, self.faces, self.mats, self.smooth = [], [], [], [], []

    def add(self, verts, faces, mat, smooth, uvs=None):
        base = len(self.verts)
        self.verts.extend(verts)
        if uvs is not None:
            self.uvs.extend(uvs)
        else:
            self.uvs.extend([(0.0, 0.0)] * len(verts))
        for f in faces:
            self.faces.append(tuple(base + i for i in f))
            self.mats.append(mat)
            self.smooth.append(smooth)


def _ortho_basis(t):
    """접선 t 에 수직인 일관된 직교 기저 (e1, e2). 모든 와이어 구간이 |t.x| < 0.85 이므로 X 투영이 안정적이다."""
    ex = Vector((1.0, 0.0, 0.0))
    e1 = ex - t * ex.dot(t)
    if e1.length < 1e-5:
        e1 = Vector((0.0, 0.0, 1.0))
        e1 = e1 - t * e1.dot(t)
    e1.normalize()
    e2 = t.cross(e1).normalized()
    return e1, e2


def tube_uv(md, pts, radius, mat, closed):
    """연속 UV(u = 호길이/피치, v = 둘레 0..1)를 굽는 튜브 메시.
    단면 링을 TUBE_SEGS+1 정점으로 열어 UV seam 뒤감김을 없애고, 닫힌 루프는 끝 링을 복제해 u 도 연속 유지한다.
    """
    P = [Vector(p) for p in pts]
    n = len(P)
    # 누적 호길이 계산
    cum = [0.0]
    for i in range(1, n):
        cum.append(cum[-1] + (P[i] - P[i - 1]).length)
    total = cum[-1] + ((P[0] - P[-1]).length if closed else 0.0)
    # 닫힌 루프는 정수 피치 배수로 정규화해 이음매에서 꼬임 무늬가 완벽히 이어지게 한다
    if closed and total > 1e-5:
        cycles = max(1, round(total / WIRE_UV_PITCH))
        u_scale = cycles / total
    else:
        u_scale = 1.0 / WIRE_UV_PITCH

    rings_n = n + 1 if closed else n
    stride = TUBE_SEGS + 1
    verts, uvs = [], []
    for ri in range(rings_n):
        i = ri % n
        if closed:
            t = P[(i + 1) % n] - P[(i - 1) % n]
        else:
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        t.normalize()
        e1, e2 = _ortho_basis(t)
        u = (total if (closed and ri == n) else cum[i]) * u_scale
        for s in range(stride):
            a = 2.0 * math.pi * s / TUBE_SEGS
            verts.append(tuple(P[i] + (e1 * math.cos(a) + e2 * math.sin(a)) * radius))
            uvs.append((u, s / TUBE_SEGS))

    faces = []
    for ri in range(rings_n - 1):
        r0, r1 = ri * stride, (ri + 1) * stride
        for s in range(TUBE_SEGS):
            faces.append((r0 + s, r0 + s + 1, r1 + s + 1, r1 + s))
    if not closed:
        faces.append(tuple(range(TUBE_SEGS - 1, -1, -1)))
        last = (rings_n - 1) * stride
        faces.append(tuple(last + s for s in range(TUBE_SEGS)))
    md.add(verts, faces, mat, True, uvs)


def _frame_point(origin, ex, et, en, a, b, c):
    return tuple(origin + ex * a + et * b + en * c)


def local_box(md, frame, center, half, mat):
    o, ex, et, en = frame
    a0, b0, c0 = center
    ha, hb, hc = half
    verts = [_frame_point(o, ex, et, en, a0 + sa * ha, b0 + sb * hb, c0 + sc * hc)
             for sa in (-1, 1) for sb in (-1, 1) for sc in (-1, 1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    md.add(verts, faces, mat, False)


def local_cyl_c(md, frame, center, radius, half_h, sides, mat):
    """로컬 c 축(가닥 법선) 방향 원통."""
    o, ex, et, en = frame
    a0, b0, c0 = center
    verts = []
    for sc in (-1, 1):
        for k in range(sides):
            ang = 2 * math.pi * k / sides
            verts.append(_frame_point(o, ex, et, en, a0 + radius * math.cos(ang), b0 + radius * math.sin(ang), c0 + sc * half_h))
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    faces.append(tuple(range(sides - 1, -1, -1)))
    faces.append(tuple(sides + k for k in range(sides)))
    md.add(verts, faces, mat, False)


def wire_clip(md, origin, tangent, offset_sign=1.0):
    """크로스비 와이어 클립: 안장(바깥) + U-볼트 다리 2 + 아래 굽힘 + 너트 2. 로프 2가닥을 문다."""
    et = Vector(tangent).normalized()
    e1, en = _ortho_basis(et)
    ex = e1 * offset_sign
    if offset_sign < 0:
        en = -en
    frame = (Vector(origin), ex, et, en)
    mid = TAIL_GAP / 2
    local_box(md, frame, (mid, 0.0, 0.0090), (0.0125, 0.0095, 0.0042), 1)            # 주물 안장
    for a in (-0.0068, TAIL_GAP + 0.0068):
        local_cyl_c(md, frame, (a, 0.0, 0.0040), 0.0024, 0.0115, 8, 2)                # U-볼트 다리
        local_cyl_c(md, frame, (a, 0.0, 0.0150), 0.0043, 0.0021, 6, 2)                # 육각 너트
    local_box(md, frame, (mid, 0.0, -0.0072), (0.0092, 0.0024, 0.0024), 2)           # U-볼트 아래 굽힘


def build_wire_mesh_cwt(state, half_d, ybot):
    loop, s0, s1 = wire_loop_cwt(state, half_d, ybot)
    md = MeshData()
    tube_uv(md, loop, WIRE_R, 0, closed=True)
    v0, v1 = Vector(s0), Vector(s1)
    tail = [tuple(v0.lerp(v1, TAIL_FRACS[0] + (TAIL_FRACS[1] - TAIL_FRACS[0]) * k / (N_TAIL - 1)) + Vector((TAIL_GAP, 0, 0)))
            for k in range(N_TAIL)]
    tube_uv(md, tail, WIRE_R * 0.96, 0, closed=False)
    for f in CLIP_FRACS:
        wire_clip(md, v0.lerp(v1, f), v1 - v0)
    return md


def build_wire_mesh_car(state, ybot_taut=None):
    loop, low_ctrl = wire_loop_car(state, ybot_taut)
    md = MeshData()
    tube_uv(md, loop, WIRE_R, 0, closed=True)
    # 아랫가닥의 보조 프레임 ~ 중간 상승 구간(t ∈ [0.36, 0.88])에 꼬리 가닥 + 클립 2개 체결
    tail_t0, tail_t1 = 0.36, 0.88
    tail = []
    for k in range(N_TAIL):
        t = tail_t0 + (tail_t1 - tail_t0) * k / (N_TAIL - 1)
        p = _eval_bezier(low_ctrl, t)
        tan = _eval_bezier_tangent(low_ctrl, t)
        e1, _ = _ortho_basis(tan)
        tail.append(tuple(p + e1 * TAIL_GAP))
    tube_uv(md, tail, WIRE_R * 0.96, 0, closed=False)
    for f in (0.48, 0.74):
        p = _eval_bezier(low_ctrl, f)
        tan = _eval_bezier_tangent(low_ctrl, f)
        wire_clip(md, p, tan)
    return md


def _make_morph_wire_obj(name, slack, taut, mats, parent):
    assert len(slack.verts) == len(taut.verts) and slack.faces == taut.faces
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([T(*v) for v in slack.verts], [], slack.faces)
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            uv_layer.data[li].uv = slack.uvs[vi]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    for m in (mats["wireRope"], mats["clip"], mats["zinc"]):
        mesh.materials.append(m)
    for poly, mi, sm in zip(mesh.polygons, slack.mats, slack.smooth):
        poly.material_index = mi
        poly.use_smooth = sm
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.shape_key_add(name="Basis", from_mix=False)
    key = obj.shape_key_add(name="Taut", from_mix=False)
    key.value = 0.0
    for i, v in enumerate(taut.verts):
        key.data[i].co = T(*v)
    obj.parent = parent
    return obj


# ─────────────────────────────── 부품 ───────────────────────────────
def ring(name, loc, r_out, r_in, thick, mat):
    """Z 축 원형 링 (보강 링·구멍 테)."""
    outer = cylinder(name, r_out, thick, loc, axis='z', sides=24, bevel=0)
    subtract(outer, cylinder(name + "Bore", r_in, thick + 0.01, loc, axis='z', sides=24, bevel=0))
    finish(outer, mat, 0)
    return outer


def _make_ubolt_parts(prefix, half_x, wire_r, bottom_y, top_y, z_c, nut_base_y, mats):
    """XY 평면 U-볼트(바닥 봉 X 방향) + 와셔/더블너트 조각 리스트."""
    parts = []
    u_pts = []
    u_arc_cy = bottom_y + half_x
    u_pts.append((-half_x, top_y, z_c))
    u_pts.append((-half_x, u_arc_cy, z_c))
    for i in range(1, 15):
        a = math.pi + math.pi * i / 15.0
        u_pts.append((half_x * math.cos(a), u_arc_cy + half_x * math.sin(a), z_c))
    u_pts.append((half_x, u_arc_cy, z_c))
    u_pts.append((half_x, top_y, z_c))
    parts.append(sweep_tube(prefix + "Rod", u_pts, wire_r, mats["zinc"], segs=12, closed=False))
    for sx in (-1, 1):
        ux = sx * half_x
        parts.append(cylinder(prefix + "Washer", 0.0115, 0.0025, (ux, nut_base_y + 0.001, z_c), mats["zinc"], sides=16))
        parts.append(cylinder(prefix + "Nut1", 0.0095, 0.007, (ux, nut_base_y + 0.006, z_c), mats["zinc"], sides=6))
        parts.append(cylinder(prefix + "Nut2", 0.0095, 0.006, (ux, nut_base_y + 0.013, z_c), mats["boltGold"], sides=6))
        parts.append(cylinder(prefix + "BotWasher", 0.0115, 0.0025, (ux, nut_base_y - 0.010, z_c), mats["zinc"], sides=16))
    return parts


def build_hitch_assembly(root, mats, suffix, kind):
    """체결부 어셈블리 (원점 = 주 빔 하면 · 체인 X · 주 빔 깊이 중심).
    노드 분리 (이름 뒤 `_Cwt`/`_Car` — JS 는 접두어로 찾는다):
      - MountPlate: 주 프레임 하면에 남는 용접 패드 (고정)
      - BreakBracket: 별도 용접 브라켓 + U-볼트 + 너트 (용접부 파단 시 1번 링크와 함께 이탈)
      - WireSleeves:
          · Cwt: 빔 앞·뒷면 관통홀 보강 링
          · Car: 독립 보조 프레임(CarSafetyBeam) 하면에 직결된 안전와이어 전용 U-볼트 앵커
      - SafetyWire: 안전 와이어로프 고리 + 꼬리 + 클립 2 (UV + 셰이프 키 Taut)
    """
    hitch = bpy.data.objects.new("HitchAssembly" + suffix, None)
    bpy.context.collection.objects.link(hitch)
    hitch.parent = root

    # 1. MountPlate — 주 브라켓을 받던 프레임 하면 용접 패드
    join("MountPlate" + suffix, [box("FrameWeldPad", (BRK_W + 0.016, 0.006, BRK_D + 0.014),
                            (0, -0.003, 0), mats["frame"], bevel=0.0008)], hitch)

    # 2. BreakBracket (용접 절곡 브라켓 + U-볼트 + 너트 2개 + 와셔)
    brk_parts = []
    for sx in (-1, 1):
        brk_parts.append(box("WeldBead", (0.006, 0.005, BRK_D + 0.004),
                             (sx * (BRK_W / 2 + 0.001), -0.008, 0), mats["weld"], bevel=0.0012))
    brk_parts.append(box("BracketFloor", (BRK_W, 0.009, BRK_D),
                         (0, -BRK_H + 0.0045, 0), mats["bracket"], bevel=0.001))
    for sx in (-1, 1):
        brk_parts.append(box("BracketSide", (0.009, BRK_H - 0.006, BRK_D),
                             (sx * (BRK_W / 2 - 0.0045), -BRK_H / 2 - 0.003, 0), mats["bracket"], bevel=0.001))
        brk_parts.append(box("BracketGusset", (0.014, 0.022, 0.006),
                             (sx * (BRK_W / 2 - 0.014), -0.018, 0), mats["bracket"], bevel=0.0008))
    brk_parts += _make_ubolt_parts("UBolt", UBOLT_HALF_X, UBOLT_WIRE_R, UBOLT_BOTTOM_Y,
                                   -BRK_H + 0.028, 0.0, -BRK_H + 0.009, mats)
    join("BreakBracket" + suffix, brk_parts, hitch)

    if kind == "cwt":
        half_d = CWT_BEAM_D / 2
        # 3. WireSleeves — 균형추 본체 프레임 앞·뒷면 관통홀 보강 링
        sleeves = []
        for sz in (-1, 1):
            sleeves.append(ring("WireSleeve", (0, WIRE_HOLE_UP, sz * (half_d + SLEEVE_T / 2)),
                                SLEEVE_R, WIRE_HOLE_R, SLEEVE_T, mats["zinc"]))
            sleeves.append(cylinder("WireHoleShadow", WIRE_HOLE_R, 0.0008,
                                    (0, WIRE_HOLE_UP, sz * (half_d + 0.0004)), mats["holeDark"], axis='z', sides=24, bevel=0))
        join("WireSleeves" + suffix, sleeves, hitch)

        # 4. SafetyWire — 느슨한 U ↔ 팽팽한 V (UV + 셰이프 키)
        taut_bot = solve_taut_bottom_cwt(half_d)
        slack = build_wire_mesh_cwt("slack", half_d, WIRE_SLACK_BOT_Y)
        taut = build_wire_mesh_cwt("taut", half_d, taut_bot)
        _make_morph_wire_obj("SafetyWire" + suffix, slack, taut, mats, hitch)
        return taut_bot

    # kind == "car": 주 횡빔 구멍 없음! 독립 보조 프레임(CarSafetyBeam, z=-0.300) 하면 직결 U-볼트 앵커 + 3D 안전 와이어
    anc_parts = []
    # 보조 프레임 하면 보강 플레이트 + 직결 U-볼트 + 하부/상부 와셔·더블너트
    anc_parts.append(box("SecAnchorPlate", (0.068, 0.006, 0.048),
                         (0, CAR_SEC_BOT_Y - 0.003, CAR_SEC_Z_OFFSET), mats["frame"], bevel=0.0008))
    anc_parts += _make_ubolt_parts("SecUBolt", CAR_SEC_UBOLT_HALF_X, UBOLT_WIRE_R, CAR_SEC_ANCHOR_Y,
                                   CAR_SEC_BOT_Y + 0.022, CAR_SEC_Z_OFFSET, CAR_SEC_BOT_Y + 0.006, mats)
    join("WireSleeves" + suffix, anc_parts, hitch)

    taut_bot = solve_taut_bottom_car()
    slack = build_wire_mesh_car("slack")
    taut = build_wire_mesh_car("taut", taut_bot)
    _make_morph_wire_obj("SafetyWire" + suffix, slack, taut, mats, hitch)
    return taut_bot


def sweep_tube(name, points_app, radius, mat, segs=10, closed=False):
    """Three.js Y-up 좌표 리스트를 따라 원형 단면을 스윕해 매끄러운 튜브 메시를 만든다."""
    pts = [Vector(T(*p)) for p in points_app]
    n = len(pts)
    bm = bmesh.new()
    rings = []
    prev_norm = None
    for i in range(n):
        if closed:
            t_vec = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            t_vec = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t_vec = (pts[n - 1] - pts[n - 2]).normalized()
        else:
            t_vec = (pts[i + 1] - pts[i - 1]).normalized()
        if prev_norm is None:
            ref = Vector((0, 0, 1)) if abs(t_vec.z) < 0.9 else Vector((1, 0, 0))
            n_vec = t_vec.cross(ref).normalized()
        else:
            n_vec = (prev_norm - t_vec * prev_norm.dot(t_vec))
            if n_vec.length < 1e-6:
                ref = Vector((0, 0, 1)) if abs(t_vec.z) < 0.9 else Vector((1, 0, 0))
                n_vec = t_vec.cross(ref).normalized()
            else:
                n_vec.normalize()
        b_vec = t_vec.cross(n_vec).normalized()
        prev_norm = n_vec
        ring_v = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring_v.append(bm.verts.new(pts[i] + (n_vec * math.cos(a) + b_vec * math.sin(a)) * radius))
        rings.append(ring_v)
    for i in range(n if closed else n - 1):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _build_box_beam(name, length, height, depth, thick, root, mats):
    """카 하부 플랫폼 종통 보강 채널(±0.51, ±0.17) 하면에 볼트 체결되는 구멍 없는 박스형 횡빔."""
    beam_parts = [
        box(name + "TopFlange", (length, thick, depth), (0, -thick / 2, 0), mats["carBeam"], bevel=0.001),
        box(name + "BotFlange", (length, thick, depth), (0, -height + thick / 2, 0), mats["carBeam"], bevel=0.001),
    ]
    for sz in (-1, 1):
        beam_parts.append(box(name + "Web", (length, height - 2 * thick, thick),
                              (0, -height / 2, sz * (depth / 2 - thick / 2)), mats["carBeam"], bevel=0.0008))
    for sx in (-1, 1):
        beam_parts.append(box(name + "EndCap", (thick, height, depth),
                              (sx * (length / 2 - thick / 2), -height / 2, 0), mats["carBeam"], bevel=0.0008))
    for stx in (-0.51, -0.17, 0.17, 0.51):
        beam_parts.append(box(name + "MountPad", (0.072, 0.008, depth + 0.036),
                              (stx, -0.004, 0), mats["frame"], bevel=0.0008))
        for sz in (-1, 1):
            bz = sz * (depth / 2 + 0.009)
            beam_parts.append(cylinder(name + "BoltHead", 0.0085, 0.007, (stx, 0.0035, bz), mats["zinc"], sides=6))
            beam_parts.append(cylinder(name + "BoltNut", 0.0085, 0.007, (stx, -0.0115, bz), mats["boltGold"], sides=6))
    join(name, beam_parts, root)


def build_car_cross_beam(root, mats):
    """카 하부 주 체결 전용 횡빔 (구멍 없음 — 안전 와이어는 뒤쪽 독립 보조 프레임에 연결)."""
    _build_box_beam("CarCrossBeam", CAR_BEAM_LEN, CAR_BEAM_H, CAR_BEAM_D, CAR_BEAM_T, root, mats)


def build_car_safety_beam(root, mats):
    """카 하부 이중체결 안전 와이어로프 전용 독립 보조 프레임 (주 횡빔 뒤쪽 -Z 300mm, 별도 볼트 체결)."""
    _build_box_beam("CarSafetyBeam", CAR_BEAM_LEN, CAR_SEC_BEAM_H, CAR_SEC_BEAM_D, CAR_SEC_BEAM_T, root, mats)


def build_chain_link_unit(root, mats):
    """실사 강철 균형체인 단일 링크 (원점 = 중심, 장축 = Three.js Y축, 링크 면 = XY).
    Three.js 에서 InstancedMesh 1개로 700여 링크를 90도 교차 배치한다(드로우콜 +1회).
    """
    r_bend = LINK_OUTER_W / 2.0 - LINK_WIRE_R
    half_straight = (LINK_OUTER_L - LINK_OUTER_W) / 2.0
    pts = []
    arc_steps = 8
    for i in range(arc_steps + 1):
        a = math.pi * i / arc_steps
        pts.append((r_bend * math.cos(a), half_straight + r_bend * math.sin(a), 0.0))
    for i in range(arc_steps + 1):
        a = math.pi + math.pi * i / arc_steps
        pts.append((r_bend * math.cos(a), -half_straight + r_bend * math.sin(a), 0.0))
    clean_pts = []
    for p in pts:
        if not clean_pts or (Vector(p) - Vector(clean_pts[-1])).length > 1e-4:
            clean_pts.append(p)
    if (Vector(clean_pts[0]) - Vector(clean_pts[-1])).length < 1e-4:
        clean_pts.pop()
    link = sweep_tube("ChainLinkUnit", clean_pts, LINK_WIRE_R, mats["chainBlack"], segs=8, closed=True)
    weld = cylinder("LinkWeldSeam", LINK_WIRE_R * 1.14, 0.0045,
                    (r_bend, 0.0, 0.0), mats["chainBlack"], axis='y', sides=8, bevel=0)
    join("ChainLinkUnit", [link, weld], root)


def build():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    mats = {
        "frame": material("CompChain_Frame", (0.28, 0.35, 0.39), 0.30, 0.52),
        "carBeam": material("CompChain_CarBeam", (0.14, 0.21, 0.27), 0.28, 0.50),
        "bracket": material("CompChain_BracketYellow", (0.86, 0.64, 0.04), 0.18, 0.42),
        "weld": material("CompChain_WeldBead", (0.42, 0.38, 0.30), 0.55, 0.55),
        "zinc": material("CompChain_ZincSteel", (0.68, 0.72, 0.76), 0.85, 0.28),
        "boltGold": material("CompChain_BoltGold", (0.72, 0.56, 0.16), 0.82, 0.32),
        "wireRope": material("CompChain_SafetyWire", (0.76, 0.79, 0.83), 0.72, 0.38),
        "clip": material("CompChain_WireClip", (0.58, 0.62, 0.66), 0.82, 0.34),
        "chainBlack": material("CompChain_LinkBlack", (0.032, 0.035, 0.042), 0.76, 0.34),
        "holeDark": material("CompChain_HoleDark", (0.012, 0.012, 0.014), 0.0, 0.9),
    }

    root = bpy.data.objects.new("CompChainRoot", None)
    bpy.context.collection.objects.link(root)

    taut_cwt = build_hitch_assembly(root, mats, "_Cwt", "cwt")
    taut_car = build_hitch_assembly(root, mats, "_Car", "car")
    build_car_cross_beam(root, mats)
    build_car_safety_beam(root, mats)
    build_chain_link_unit(root, mats)

    caught = lambda yb: yb + LINK_WIRE_R + WIRE_R - LINK_BEND_C   # 2번 링크 윗 굽힘부가 V 바닥에 걸린 링크 중심
    for k, v in {
        "contractVersion": CONTRACT_VERSION,
        "chainXOffset": CHAIN_X_OFFSET,
        "carBeamLen": CAR_BEAM_LEN,
        "carBeamH": CAR_BEAM_H,
        "carBeamD": CAR_BEAM_D,
        "carSecZOffset": CAR_SEC_Z_OFFSET,
        "carSecBeamH": CAR_SEC_BEAM_H,
        "carSecBeamD": CAR_SEC_BEAM_D,
        "carSecBotY": CAR_SEC_BOT_Y,
        "carSecAnchorY": CAR_SEC_ANCHOR_Y,
        "cwtBeamD": CWT_BEAM_D,
        "uboltBottomY": UBOLT_BOTTOM_Y,
        "uboltWireR": UBOLT_WIRE_R,
        "wireR": WIRE_R,
        "wireUvPitch": WIRE_UV_PITCH,
        "wireHoleUp": WIRE_HOLE_UP,
        "wireHoleR": WIRE_HOLE_R,
        "wireSlackBotY": WIRE_SLACK_BOT_Y,
        "wireTautBotYCwt": taut_cwt,
        "wireTautBotYCar": taut_car,
        "link1Y": LINK1_Y,
        "link2Y": LINK2_Y,
        "link2CaughtYCwt": caught(taut_cwt),
        "link2CaughtYCar": caught(taut_car),
        "linkOuterL": LINK_OUTER_L,
        "linkOuterW": LINK_OUTER_W,
        "linkWireR": LINK_WIRE_R,
        "linkPitch": LINK_PITCH,
        "linkInnerHalf": LINK_INNER_HALF,
        "linkBendC": LINK_BEND_C,
    }.items():
        root[k] = v

    bpy.ops.export_scene.gltf(
        filepath=str(OUTPUT_PATH),
        export_format='GLB',
        export_extras=True,
        export_apply=True,
        export_animations=False,
        export_morph=True,
    )
    print(f"Compensating chain hitch exported: {OUTPUT_PATH}")
    print(f"link1Y={LINK1_Y:.4f} link2Y={LINK2_Y:.4f} slackBot={WIRE_SLACK_BOT_Y:.4f} "
          f"tautCwt={taut_cwt:.4f} tautCar={taut_car:.4f} linkPitch={LINK_PITCH:.4f}")


if __name__ == "__main__":
    build()
