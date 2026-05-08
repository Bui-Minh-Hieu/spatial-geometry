import sympy as sp


class MathEngine:
    def __init__(self, coords: dict, goal: dict):
        self.coords = coords
        self.goal = goal
        self.pid = goal.get("pid", "unknown")  # Thêm dòng này

    # ─────────────────────────────────────────────
    # ROUTER CHÍNH
    # ─────────────────────────────────────────────
    def solve(self):
        action = self.goal.get("action")
        target = self.goal.get("target", "")
        params = self.goal.get("params", {})

        # ── VOLUME ──────────────────────────────
        if action == "volume":
            return self._calculate_volume(params)

        # ── DISTANCE ────────────────────────────
        elif action == "distance":
            if target == "point_to_plane":
                return self._calc_dist_point_plane(params)
            elif target == "point_to_line":
                return self._calc_dist_point_line(params)
            elif target == "line_to_line":
                return self._calc_dist_line_line(params)
            elif target in ("plane_to_plane", "line_to_plane"):
                return self._calc_dist_plane_plane(params)

        # ── ANGLE ───────────────────────────────
        elif action == "angle":
            if target == "line_plane_angle":
                return self._calc_angle_line_plane(params)
            elif target in ("lines_angle", "line_to_line"):
                return self._calc_angle_lines(params)
            elif target in ("planes_angle", "plane_to_plane"):
                return self._calc_angle_planes(params)
            # FIX: AI hay nhầm target=point_to_line khi hỏi góc 2 đường
            elif target == "point_to_line":
                return self._calc_angle_point_line(params)

        # ── RATIO (AI đôi khi dùng action=ratio cho góc / tỉ số thể tích) ──
        elif action == "ratio":
            if target == "line_plane_angle":
                return self._calc_angle_line_plane(params)
            elif target in ("planes_angle", "plane_to_plane"):
                return self._calc_angle_planes(params)
            elif target in ("lines_angle", "line_to_line"):
                return self._calc_angle_lines(params)
            elif target in ("shapes_ratio", "shape"):
                return self._calculate_volume(params)

        return None

    # ─────────────────────────────────────────────
    # HELPER
    # ─────────────────────────────────────────────
    def _line_vector(self, line_param):
        """Vector chỉ phương từ tham số đường thẳng (str 'AB' hoặc list ['A','B'])."""
        pts = list(line_param)[:2] if isinstance(line_param, (str, list)) else []
        if len(pts) < 2:
            return None
        if not all(p in self.coords for p in pts):
            return None
        return self.coords[pts[1]] - self.coords[pts[0]]

    def _get_point(self, name):
        return self.coords.get(name)

    def _plane_normal(self, plane_pts):
        """Pháp vector mặt phẳng qua >= 3 điểm."""
        if isinstance(plane_pts, str):
            plane_pts = list(plane_pts)
        pts = list(plane_pts)[:3]
        if len(pts) < 3 or not all(p in self.coords for p in pts):
            return None
        A, B, C = self.coords[pts[0]], self.coords[pts[1]], self.coords[pts[2]]
        n = (B - A).cross(C - A)
        return n if sp.simplify(n.norm()) != 0 else None

    # ─────────────────────────────────────────────
    # 1. THỂ TÍCH
    # ─────────────────────────────────────────────
    def _calculate_volume(self, params):
        # Hỗ trợ cả key 'polyhedron' lẫn 'shape'
        raw = params.get("polyhedron") or params.get("shape", "")
        poly = str(raw).replace(".", "").strip()

        # ===== THÊM ĐOẠN NÀY =====
        # Kiểm tra given_values để trả về kết quả trực tiếp nếu có
        gv = self.coords.get("__given_values__", {})
        if f"V_{poly}" in gv:
            result = sp.sympify(gv[f"V_{poly}"])
            return {"type": "volume", "final": result}

        # Logic suy luận tỉ lệ đơn giản cho các trường hợp phổ biến
        # Ví dụ: S.BCD từ S.ABCD (đáy hình chữ nhật)
        if poly == "SBCD" and "V_S.ABCD" in gv:
            full_vol = sp.sympify(gv["V_S.ABCD"])
            return {"type": "volume", "final": full_vol / 2}
        # ===== KẾT THÚC ĐOẠN THÊM =====

        if "V_S.A'B'C'" in gv and "ratio_SA'/SA" in gv and "ratio_SB'/SB" in gv and "ratio_SC'/SC" in gv:
            try:
                V_small = sp.sympify(gv["V_S.A'B'C'"])
                r1 = sp.sympify(gv["ratio_SA'/SA"])
                r2 = sp.sympify(gv["ratio_SB'/SB"])
                r3 = sp.sympify(gv["ratio_SC'/SC"])
                V_big = sp.simplify(V_small / (r1 * r2 * r3))
                return {"type": "volume", "final": V_big}
            except:
                pass

        # Công thức tứ diện từ 3 cạnh bên và 3 góc (SA, SB, SC, ASB, BSC, CSA)
        ang = self.coords.get("__angles__", {})
        if "SA" in self.coords and "SB" in self.coords and "SC" in self.coords and \
           "angle_ASB" in ang and "angle_BSC" in ang and "angle_CSA" in ang:
            try:
                sa_val = sp.sympify(self.coords["SA"])
                sb_val = sp.sympify(self.coords["SB"])
                sc_val = sp.sympify(self.coords["SC"])
                cosA = sp.cos(sp.rad(sp.sympify(ang["angle_ASB"])))
                cosB = sp.cos(sp.rad(sp.sympify(ang["angle_BSC"])))
                cosC = sp.cos(sp.rad(sp.sympify(ang["angle_CSA"])))
                V = (sa_val * sb_val * sc_val / 6) * sp.sqrt(1 - cosA**2 - cosB**2 - cosC**2 + 2*cosA*cosB*cosC)
                return {"type": "volume", "final": sp.simplify(V)}
            except:
                pass


        # FIX: Nếu params rỗng, ghép tất cả vertices lại
        if not poly:
            all_keys = list(self.coords.keys())
            poly = "".join(all_keys)


        # Công thức tứ diện từ 3 cạnh bên và 3 góc (SA, SB, SC, ASB, BSC, CSA)
        lengths = self.coords.get("__lengths__", {})
        ang = self.coords.get("__angles__", {})
        if "SA" in lengths and "SB" in lengths and "SC" in lengths and \
           "angle_ASB" in ang and "angle_BSC" in ang and "angle_CSA" in ang:
            try:
                sa_val = sp.sympify(lengths["SA"])
                sb_val = sp.sympify(lengths["SB"])
                sc_val = sp.sympify(lengths["SC"])
                cosA = sp.cos(sp.rad(sp.sympify(ang["angle_ASB"])))
                cosB = sp.cos(sp.rad(sp.sympify(ang["angle_BSC"])))
                cosC = sp.cos(sp.rad(sp.sympify(ang["angle_CSA"])))
                V = (sa_val * sb_val * sc_val / 6) * sp.sqrt(1 - cosA**2 - cosB**2 - cosC**2 + 2*cosA*cosB*cosC)
                return {"type": "volume", "final": sp.simplify(V)}
            except:
                pass

        # FIX: Nếu params rỗng, ghép tất cả vertices lại
        if not poly:
            all_keys = list(self.coords.keys())
            poly = "".join(all_keys)



        all_pts = [n for n in poly if n in self.coords]
        if len(all_pts) < 4:
            return None

        # Tìm apex: điểm có z != 0
        apex = next((n for n in all_pts if self.coords[n][2] != 0), all_pts[0])
        base_nodes = [n for n in all_pts if n != apex]

        if len(base_nodes) < 3:
            return None

        # Tính chiều cao từ apex đến mặt phẳng đáy (thay vì dùng z)
        if len(base_nodes) >= 3:
            plane_pts = base_nodes[:3]
            n = self._plane_normal(plane_pts)
            if n is not None:
                A_base = self.coords[plane_pts[0]]
                h = sp.Abs((self.coords[apex] - A_base).dot(n)) / n.norm()
            else:
                h = sp.Abs(self.coords[apex][2])  # fallback
        else:
            h = sp.Abs(self.coords[apex][2])

        pts = [self.coords[p] for p in base_nodes]

        # Tính diện tích đáy: chia thành tam giác fan
        area = sp.Integer(0)
        p0 = pts[0]
        for i in range(1, len(pts) - 1):
            v1 = pts[i] - p0
            v2 = pts[i + 1] - p0
            area += sp.Rational(1, 2) * v1.cross(v2).norm()

        result = sp.simplify(sp.Rational(1, 3) * area * h)
        return {"type": "volume", "final": result}

    # ─────────────────────────────────────────────
    # 2. KHOẢNG CÁCH ĐIỂM → MẶT PHẲNG
    # ─────────────────────────────────────────────
    def _calc_dist_point_plane(self, params):
        p_name = params.get("point")
        plane_pts = params.get("plane", [])
        if isinstance(plane_pts, str):
            plane_pts = list(plane_pts)

        M = self._get_point(p_name)
        n = self._plane_normal(plane_pts)
        if M is None or n is None:
            return None

        A = self.coords[list(plane_pts)[0]]
        dist = sp.Abs((M - A).dot(n)) / n.norm()
        print(f"[DEBUG {self.pid}] dist_point_plane: point={p_name}, dist={sp.simplify(dist)}")
        return {"type": "distance", "final": sp.simplify(dist)}

    # ─────────────────────────────────────────────
    # 3. KHOẢNG CÁCH ĐIỂM → ĐƯỜNG THẲNG
    # ─────────────────────────────────────────────
    def _calc_dist_point_line(self, params):
        p_name = params.get("point")
        line = params.get("line")

        M = self._get_point(p_name)
        u = self._line_vector(line)
        if M is None or u is None:
            return None

        line_pts = list(line)[:2]
        A = self.coords[line_pts[0]]

        AM = M - A
        cross = AM.cross(u)
        dist = cross.norm() / u.norm()
        return {"type": "distance", "final": sp.simplify(dist)}

    # ─────────────────────────────────────────────
    # 4. KHOẢNG CÁCH ĐƯỜNG → ĐƯỜNG (chéo nhau / song song)
    # ─────────────────────────────────────────────
    def _calc_dist_line_line(self, params):
        line1 = params.get("line1")
        line2 = params.get("line2")

        u = self._line_vector(line1)
        v = self._line_vector(line2)
        if u is None or v is None:
            return None

        l1_pts = list(line1)[:2]
        l2_pts = list(line2)[:2]
        if not all(p in self.coords for p in l1_pts + l2_pts):
            return None

        A = self.coords[l1_pts[0]]
        C = self.coords[l2_pts[0]]
        AC = C - A

        n = u.cross(v)
        n_norm = sp.simplify(n.norm())

        if n_norm == 0:
            # Song song: d = |AC x u| / |u|
            dist = AC.cross(u).norm() / u.norm()
        else:
            # Chéo nhau: d = |AC . n| / |n|
            dist = sp.Abs(AC.dot(n)) / n_norm

        return {"type": "distance", "final": sp.simplify(dist)}

    # ─────────────────────────────────────────────
    # 5. KHOẢNG CÁCH MẶT → MẶT (song song)
    # ─────────────────────────────────────────────
    def _calc_dist_plane_plane(self, params):
        plane1_pts = params.get("plane1", [])
        plane2_pts = params.get("plane2", [])
        if isinstance(plane1_pts, str):
            plane1_pts = list(plane1_pts)
        if isinstance(plane2_pts, str):
            plane2_pts = list(plane2_pts)

        n = self._plane_normal(plane1_pts)
        if n is None:
            return None

        p1_list = list(plane1_pts)
        p2_list = list(plane2_pts)
        if not p1_list or not p2_list:
            return None
        if p1_list[0] not in self.coords or p2_list[0] not in self.coords:
            return None

        A = self.coords[p1_list[0]]
        B = self.coords[p2_list[0]]
        dist = sp.Abs((B - A).dot(n)) / n.norm()
        print(f"[DEBUG {self.pid}] dist_plane_plane: dist={sp.simplify(dist)}")
        return {"type": "distance", "final": sp.simplify(dist)}

    # ─────────────────────────────────────────────
    # 6. GÓC GIỮA 2 ĐƯỜNG THẲNG
    # ─────────────────────────────────────────────
    def _calc_angle_lines(self, params):
        line1 = params.get("line1")
        line2 = params.get("line2")

        v1 = self._line_vector(line1)
        v2 = self._line_vector(line2)
        if v1 is None or v2 is None:
            return None

        cos_phi = sp.Abs(v1.dot(v2)) / (v1.norm() * v2.norm())
        # Ép về dạng căn thức đẹp nếu có thể
        cos_phi_s = sp.nsimplify(cos_phi, [sp.sqrt(2), sp.sqrt(3), sp.sqrt(6)])
        # Nếu cos rất gần 1 giá trị đặc biệt, gán luôn
        if sp.simplify(cos_phi_s - sp.Rational(1, 2)) == 0:
            angle_deg = 60
        elif sp.simplify(cos_phi_s - sp.sqrt(2) / 2) == 0:
            angle_deg = 45
        elif sp.simplify(cos_phi_s - sp.sqrt(3) / 2) == 0:
            angle_deg = 30
        elif sp.simplify(cos_phi_s - 1) == 0:
            angle_deg = 0
        elif sp.simplify(cos_phi_s) == 0:
            angle_deg = 90
        else:
            angle_deg = sp.simplify(sp.acos(cos_phi_s) * 180 / sp.pi)
        return {"type": "angle", "cos": sp.simplify(cos_phi_s), "final": angle_deg}
    # ─────────────────────────────────────────────
    # 7. GÓC HỢP BỞI ĐIỂM VÀ ĐƯỜNG (thực ra = góc 2 đường: điểm→A và đường kia)
    #    VD: "Tính góc giữa AB và CD" nhưng AI ghi target=point_to_line
    # ─────────────────────────────────────────────
    def _calc_angle_point_line(self, params):
        point = params.get("point")
        line = params.get("line")

        if not point or not line:
            return None

        # Thử coi 'point' là điểm đầu, tìm thêm 1 điểm để tạo đường thứ nhất
        # Cách 1: point là 1 đỉnh, line là đường thứ 2 → tính khoảng cách (nếu action=distance)
        # Nhưng ở đây action=angle → tính góc giữa đường từ điểm đến foot và đường kia
        # Thực tế: AI nhầm, thực ra đây thường là "góc giữa 2 đường" với line1 chứa point
        # → Tìm đường chứa point từ coords, nếu không được thì tính khoảng cách thay

        u = self._line_vector(line)
        M = self._get_point(point)
        if M is None or u is None:
            return None

        # Thử xem 'point' có phải đầu mút của đường nào không
        # Tìm đường nối point với 1 điểm trong line
        line_pts = list(line)[:2]
        A = self.coords.get(line_pts[0])
        if A is None:
            return None

        v = M - A  # vector từ A đến điểm M
        if v.norm() == 0:
            return None

        cos_phi = sp.Abs(v.dot(u)) / (v.norm() * u.norm())
        cos_phi_s = sp.nsimplify(cos_phi, rational=False)
        angle_deg = sp.simplify(sp.acos(cos_phi_s) * 180 / sp.pi)
        return {"type": "angle", "cos": sp.simplify(cos_phi_s), "final": angle_deg}

    # ─────────────────────────────────────────────
    # 8. GÓC ĐƯỜNG THẲNG VÀ MẶT PHẲNG
    # ─────────────────────────────────────────────
    def _calc_angle_line_plane(self, params):
        line = params.get("line")
        plane_pts = params.get("plane")

        u = self._line_vector(line)
        n = self._plane_normal(plane_pts) if plane_pts else None
        if u is None or n is None:
            return None

        sin_phi = sp.Abs(u.dot(n)) / (u.norm() * n.norm())
        sin_phi_s = sp.nsimplify(sin_phi, rational=False)
        angle_deg = sp.simplify(sp.asin(sin_phi_s) * 180 / sp.pi)
        return {"type": "angle", "sin": sp.simplify(sin_phi_s), "final": angle_deg}

    # ─────────────────────────────────────────────
    # 9. GÓC GIỮA 2 MẶT PHẲNG
    # ─────────────────────────────────────────────
    def _calc_angle_planes(self, params):
        plane1_pts = params.get("plane1", [])
        plane2_pts = params.get("plane2", [])
        if isinstance(plane1_pts, str):
            plane1_pts = list(plane1_pts)
        if isinstance(plane2_pts, str):
            plane2_pts = list(plane2_pts)

        n1 = self._plane_normal(plane1_pts)
        n2 = self._plane_normal(plane2_pts)
        if n1 is None or n2 is None:
            return None

        cos_phi = sp.Abs(n1.dot(n2)) / (n1.norm() * n2.norm())
        cos_phi_s = sp.nsimplify(cos_phi, rational=False)
        angle_deg = sp.simplify(sp.acos(cos_phi_s) * 180 / sp.pi)
        return {"type": "angle", "cos": sp.simplify(cos_phi_s), "final": angle_deg}