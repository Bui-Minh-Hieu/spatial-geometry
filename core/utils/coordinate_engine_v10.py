import sympy as sp
import re


class CoordinateEngine:
    def __init__(self, parsed_data: dict):
        self.data = parsed_data
        self.coords = {}
        self.a = sp.Symbol('a', positive=True)
        self.local_dict = {'a': self.a, 'sqrt': sp.sqrt}

    def _parse_length(self, expr_str: str):
        try:
            return sp.parsing.sympy_parser.parse_expr(str(expr_str), local_dict=self.local_dict)
        except Exception:
            return self.a

    def build_system(self):
        self._preprocess()
        h_info = self._determine_H()
        self._build_base_relative_to_H(h_info)
        self._build_apex(h_info)
        self._build_special_points()
        return self.coords

    def _debug_log(self, pid, msg):
        if self.data.get("problem_id") == pid:
            print(f"[DEBUG {pid}] {msg}")


    # ─────────────────────────────────────────────
    # TIỀN XỬ LÝ
    # ─────────────────────────────────────────────
    def _preprocess(self):
        shape = self.data.get("shape_type", "")
        lengths = self.data.setdefault("lengths", {})
        if shape in ("square_pyramid", "regular_square_pyramid"):
            if "AB" in lengths:
                val = lengths["AB"]
                for key in ["BC", "CD", "AD", "DA"]:
                    lengths.setdefault(key, val)
        elif shape == "rectangular_pyramid":
            if "AB" in lengths and "AD" in lengths:
                lengths.setdefault("BC", lengths["AD"])
                lengths.setdefault("CD", lengths["AB"])

        self._fix_missing_parentheses()

        perps = self.data.get("perpendiculars", [])
        projs = self.data.get("projections", [])
        specials = self.data.setdefault("special_points", {})
        new_projs = []
        for proj in projs:
            if "is(" not in proj:
                new_projs.append(proj)
                continue
            match = re.search(r'is\(([^)]+)\)', proj)
            if not match:
                new_projs.append(proj)
                continue
            content = match.group(1).strip()

            # Nếu đã là tên đặc biệt, giữ nguyên
            if content.startswith("H_mp_") or content.startswith("H_ct_") or content in specials:
                new_projs.append(proj)
                continue

            # Bắt trường hợp midpoint_of(tên_hình) dài hơn 2 ký tự -> centroid
            m_mid = re.search(r'midpoint_of\(([^)]+)\)', content)
            if m_mid:
                edge = m_mid.group(1).strip()
                if len(edge) > 2 and ',' not in edge:  # ví dụ: midpoint_of(ABCD)
                    pt_name = f"H_ct_{edge}"
                    specials[pt_name] = f"centroid_of({edge})"
                    new_projs.append(f"projection_of(S, is({pt_name}))")
                    continue

            # Xử lý midpoint_of(...)
            m = re.search(r'midpoint_of\(([^)]+)\)', content)
            if m:
                edge = m.group(1).strip()
                pt_name = f"H_mp_{edge}"
                if pt_name not in specials:
                    specials[pt_name] = f"midpoint_of({edge})"
                new_projs.append(f"projection_of(S, is({pt_name}))")
                continue

            # Xử lý centroid_of(...)
            m = re.search(r'centroid_of\(([^)]+)\)', content)
            if m:
                face = m.group(1).strip()
                pt_name = f"H_ct_{face}"
                if pt_name not in specials:
                    specials[pt_name] = f"centroid_of({face})"
                new_projs.append(f"projection_of(S, is({pt_name}))")
                continue

            # Các trường hợp khác (tên điểm trực tiếp) giữ nguyên
            new_projs.append(proj)

        self.data["projections"] = new_projs

        # 4. Kiểm tra tứ diện vuông
        apex = self.data.get("apex", "S")
        perp_lines_at_apex = []
        for perp in perps:
            if "perpendicular_line_line" in perp and apex in perp:
                content = perp.split("(")[1].split(")")[0]
                l1, l2 = [s.strip() for s in content.split(",")]
                perp_lines_at_apex.append((l1, l2))
        is_trirectangular = (len(perp_lines_at_apex) >= 2)

        # 5. Tự thêm centroid nếu SA=SB=SC và chưa có projection
        base = self.data.get("base_pts", [])
        if len(base) == 3 and not new_projs and not is_trirectangular:
            sa = lengths.get(f"{apex}{base[0]}") or lengths.get(f"{base[0]}{apex}")
            sb = lengths.get(f"{apex}{base[1]}") or lengths.get(f"{base[1]}{apex}")
            sc = lengths.get(f"{apex}{base[2]}") or lengths.get(f"{base[2]}{apex}")
            if sa and sb and sc and sa == sb == sc:
                face = "".join(base)
                pt_name = f"H_ct_{face}"
                if pt_name not in specials:
                    specials[pt_name] = f"centroid_of({face})"
                self.data["projections"] = [f"projection_of(S, is({pt_name}))"]

        # 6. Bổ sung đường chéo
        if shape in ("square_pyramid", "regular_square_pyramid", "rectangular_pyramid"):
            if "AB" in lengths and "BC" in lengths:
                ab = self._parse_length(lengths["AB"])
                bc = self._parse_length(lengths["BC"])
                if ab is not None and bc is not None:
                    diag = sp.simplify(sp.sqrt(ab ** 2 + bc ** 2))
                    lengths.setdefault("AC", str(diag))
                    lengths.setdefault("BD", str(diag))

        pid = self.data.get("problem_id", "unknown")
        print(f"[DEBUG {pid}] projs after preprocess = {self.data.get('projections', [])}")
        print(f"[DEBUG {pid}] specials keys = {list(self.data.get('special_points', {}).keys())}")

        # 8. Nếu là tứ diện vuông, tính cạnh đáy tự động
        if is_trirectangular:
            # Lấy độ dài 3 cạnh bên SA, SB, SC
            sa = self._parse_length(lengths.get(f"{apex}{base[0]}", lengths.get(f"{base[0]}{apex}")))
            sb = self._parse_length(lengths.get(f"{apex}{base[1]}", lengths.get(f"{base[1]}{apex}")))
            sc = self._parse_length(lengths.get(f"{apex}{base[2]}", lengths.get(f"{base[2]}{apex}")))
            if sa and sb and sc:
                ab = sp.sqrt(sa ** 2 + sb ** 2)
                bc = sp.sqrt(sb ** 2 + sc ** 2)
                ac = sp.sqrt(sa ** 2 + sc ** 2)
                lengths.setdefault(f"{base[0]}{base[1]}", str(sp.simplify(ab)))
                lengths.setdefault(f"{base[1]}{base[0]}", str(sp.simplify(ab)))
                lengths.setdefault(f"{base[1]}{base[2]}", str(sp.simplify(bc)))
                lengths.setdefault(f"{base[2]}{base[1]}", str(sp.simplify(bc)))
                lengths.setdefault(f"{base[0]}{base[2]}", str(sp.simplify(ac)))
                lengths.setdefault(f"{base[2]}{base[0]}", str(sp.simplify(ac)))

        # 7. Suy góc đáy
        self._add_angles_from_sides()

    def _fix_missing_parentheses(self):
        """Sửa lỗi thiếu dấu ) trong special_points và projections."""
        specials = self.data.get('special_points', {})
        for key, val in specials.items():
            if isinstance(val, str):
                if val.startswith('midpoint_of(') and not val.endswith(')'):
                    specials[key] = val + ')'
                elif val.startswith('centroid_of(') and not val.endswith(')'):
                    specials[key] = val + ')'

        projs = self.data.get('projections', [])
        for i, proj in enumerate(projs):
            if 'is(' in proj:
                start = proj.find('is(') + 3
                end = proj.rfind(')')
                if end == -1 or end < start:
                    projs[i] = proj + ')'

    def _add_angles_from_sides(self):
        """Tính góc đáy từ độ dài 3 cạnh, chỉ thêm nếu là góc đặc biệt."""
        lengths = self.data.get("lengths", {})
        base_pts = self.data.get("base_pts", [])
        if len(base_pts) != 3:
            return
        a = self._parse_length(lengths.get(f"{base_pts[0]}{base_pts[1]}", lengths.get(f"{base_pts[1]}{base_pts[0]}")))
        b = self._parse_length(lengths.get(f"{base_pts[1]}{base_pts[2]}", lengths.get(f"{base_pts[2]}{base_pts[1]}")))
        c = self._parse_length(lengths.get(f"{base_pts[0]}{base_pts[2]}", lengths.get(f"{base_pts[2]}{base_pts[0]}")))
        if not (a and b and c):
            return
        angles = self.data.setdefault("angles", {})
        cos_A = (a ** 2 + c ** 2 - b ** 2) / (2 * a * c)
        self._add_angle_if_special(angles, base_pts[1], base_pts[0], base_pts[2], cos_A)
        cos_B = (a ** 2 + b ** 2 - c ** 2) / (2 * a * b)
        self._add_angle_if_special(angles, base_pts[0], base_pts[1], base_pts[2], cos_B)
        cos_C = (b ** 2 + c ** 2 - a ** 2) / (2 * b * c)
        self._add_angle_if_special(angles, base_pts[0], base_pts[2], base_pts[1], cos_C)

    def _add_angle_if_special(self, angles, p1, p2, p3, cos_val):
        """Chỉ thêm góc nếu cos_val dẫn đến góc đẹp (0, 30, 45, 60, 90, 120, 135, 150, 180)."""
        key = f"angle_{p1}{p2}{p3}"
        if key in angles:
            return
        special_cos = {
            0: 1, 180: -1, 90: 0,
            60: sp.Rational(1, 2), 120: -sp.Rational(1, 2),
            45: sp.sqrt(2) / 2, 135: -sp.sqrt(2) / 2,
            30: sp.sqrt(3) / 2, 150: -sp.sqrt(3) / 2
        }
        cos_simplified = sp.nsimplify(cos_val, [sp.sqrt(2), sp.sqrt(3), sp.sqrt(5)])
        for deg, cos_ref in special_cos.items():
            if sp.simplify(cos_simplified - cos_ref) == 0:
                angles[key] = str(deg)
                return

    # ─────────────────────────────────────────────
    # BƯỚC 1: XÁC ĐỊNH CHÂN ĐƯỜNG CAO (H)
    # ─────────────────────────────────────────────
    def _determine_H(self):
        apex = self.data.get("apex")
        perps = self.data.get("perpendiculars", [])
        projs = self.data.get("projections", [])
        specials = self.data.get("special_points", {})
        shape = self.data.get("shape_type")
        base_pts = self.data.get("base_pts", [])
        lengths = self.data.get("lengths", {})
        pid = self.data.get("problem_id", "unknown")  # lấy pid một lần

        if not apex:
            apex = self._infer_apex()
            if apex:
                self.data["apex"] = apex
        if not apex:
            raise ValueError("Không thể xác định đỉnh chóp (apex)!")

        # 1. SA vuông góc đáy -> H là giao điểm
        for perp in perps:
            if "perpendicular_line_plane" in perp and apex in perp:
                content = perp.split("(")[1].split(")")[0]
                parts = [s.strip() for s in content.split(",")]
                line, plane = parts[0], parts[1]
                intersect = [p for p in line if p in plane]
                if intersect:
                    print(f"[DEBUG {pid}] H info: SA vuong goc day -> H={intersect[0]} (vertex)")
                    return {'name': intersect[0], 'type': 'vertex', 'ref': None}

        # Hàm con trích xuất nội dung is(...) bằng cân bằng ngoặc
        def extract_is_content(s):
            start = s.find("is(")
            if start == -1:
                return None
            start += 3
            depth = 1
            i = start
            while i < len(s) and depth > 0:
                if s[i] == '(':
                    depth += 1
                elif s[i] == ')':
                    depth -= 1
                i += 1
            return s[start:i - 1] if depth == 0 else None

        # 1.5 Kiểm tra tứ diện vuông (3 cạnh vuông góc tại apex) – ưu tiên cao hơn projection
        perp_lines_at_apex = []
        for perp in perps:
            if "perpendicular_line_line" in perp and apex in perp:
                content = perp.split("(")[1].split(")")[0]
                l1, l2 = [s.strip() for s in content.split(",")]
                perp_lines_at_apex.append((l1, l2))
        if len(perp_lines_at_apex) >= 2:
            if projs:
                pid = self.data.get("problem_id", "unknown")
                print(f"[DEBUG {pid}] H info: trirectangular vuot projection -> H={apex}")
            return {'name': apex, 'type': 'trirectangular', 'ref': base_pts}

        # 2. Duyệt projections
        for proj in projs:
            content = extract_is_content(proj)
            if content is None:
                continue

            # 🔹 ƯU TIÊN 1: Nếu content có trong specials
            if content in specials:
                desc = specials[content]
                if "midpoint_of" in desc:
                    m = re.search(r'midpoint_of\(([^)]+)\)', desc)
                    if m:
                        edge = m.group(1).strip()
                        # Nếu là hình chóp đều, mọi midpoint đều trở thành centroid
                        if shape in ["regular_square_pyramid", "regular_triangular_pyramid"]:
                            face = "".join(base_pts)
                            return {'name': f'H_ct_{face}', 'type': 'centroid', 'ref': face}
                        # Kiểm tra đường chéo tứ giác
                        if len(base_pts) == 4 and len(edge) == 2:
                            if edge[0] in base_pts and edge[1] in base_pts:
                                idx1 = base_pts.index(edge[0])
                                idx2 = base_pts.index(edge[1])
                                if abs(idx1 - idx2) != 1 and abs(idx1 - idx2) != len(base_pts) - 1:
                                    return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}
                        if ',' in edge:
                            if len(base_pts) == 4:
                                return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}
                            else:
                                return {'name': content, 'type': 'midpoint', 'ref': edge}
                        return {'name': content, 'type': 'midpoint', 'ref': edge}
                elif "centroid_of" in desc:
                    m = re.search(r'centroid_of\(([^)]+)\)', desc)
                    if m:
                        face = m.group(1).strip()
                        print(f"[DEBUG {pid}] H info: centroid_of({face}) -> H={content} (centroid, ref={face})")
                        return {'name': content, 'type': 'centroid', 'ref': face}
                elif "center_of" in desc:
                    m = re.search(r'center_of\(([^)]+)\)', desc)
                    if m:
                        face = m.group(1).strip()
                        return {'name': content, 'type': 'centroid', 'ref': face}
                else:
                    if content in base_pts:
                        print(f"[DEBUG {pid}] H info: specials[{content}] -> vertex")
                        return {'name': content, 'type': 'vertex', 'ref': None}
                    print(f"[DEBUG {pid}] H info: specials[{content}] -> unknown")
                    return {'name': content, 'type': 'unknown', 'ref': None}

            # 🔹 ƯU TIÊN 2: Parse trực tiếp
            m = re.search(r'midpoint_of\(([^)]+)\)', content)
            if m:
                edge = m.group(1).strip()
                # Nếu là hình chóp đều, mọi midpoint đều trở thành centroid
                if shape in ["regular_square_pyramid", "regular_triangular_pyramid"]:
                    face = "".join(base_pts)
                    return {'name': f'H_ct_{face}', 'type': 'centroid', 'ref': face}
                # Kiểm tra đường chéo tứ giác
                if len(base_pts) == 4 and len(edge) == 2:
                    if edge[0] in base_pts and edge[1] in base_pts:
                        idx1 = base_pts.index(edge[0])
                        idx2 = base_pts.index(edge[1])
                        if abs(idx1 - idx2) != 1 and abs(idx1 - idx2) != len(base_pts) - 1:
                            return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}
                if ',' in edge and len(base_pts) == 4:
                    return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}
                return {'name': f'H_mp_{edge}', 'type': 'midpoint', 'ref': edge}

            m = re.search(r'centroid_of\(([^)]+)\)', content)
            if m:
                face = m.group(1).strip()
                print(f"[DEBUG {pid}] H info: centroid_of({face}) truc tiep -> centroid")
                return {'name': f'H_ct_{face}', 'type': 'centroid', 'ref': face}
            if content.startswith("center_of("):
                m = re.search(r'center_of\(([^)]+)\)', content)
                if m:
                    face = m.group(1).strip()
                    return {'name': f'H_ct_{face}', 'type': 'centroid', 'ref': face}

            if content in base_pts:
                print(f"[DEBUG {pid}] H info: {content} trong base_pts -> vertex")
                return {'name': content, 'type': 'vertex', 'ref': None}

        # 3. Fallback theo shape
        if shape in ["regular_square_pyramid", "regular_triangular_pyramid"]:
            print(f"[DEBUG {pid}] H info: fallback shape {shape} -> centroid")
            return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}
        if shape == "regular_tetrahedron":
            if base_pts:
                print(f"[DEBUG {pid}] H info: fallback regular_tetrahedron -> centroid")
                return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}

        # 5. SA=SB=SC
        if apex and len(base_pts) == 3:
            side_lengths = []
            for bp in base_pts:
                val = lengths.get(f"{apex}{bp}") or lengths.get(f"{bp}{apex}")
                side_lengths.append(val)
            if all(sl is not None for sl in side_lengths):
                sym_lengths = [self._parse_length(sl) for sl in side_lengths]
                if sym_lengths[0] == sym_lengths[1] == sym_lengths[2]:
                    a = self._parse_length(
                        lengths.get(f"{base_pts[0]}{base_pts[1]}", lengths.get(f"{base_pts[1]}{base_pts[0]}")))
                    b = self._parse_length(
                        lengths.get(f"{base_pts[1]}{base_pts[2]}", lengths.get(f"{base_pts[2]}{base_pts[1]}")))
                    c = self._parse_length(
                        lengths.get(f"{base_pts[0]}{base_pts[2]}", lengths.get(f"{base_pts[2]}{base_pts[0]}")))
                    if a and b and c:
                        if sp.simplify(a ** 2 + b ** 2 - c ** 2) == 0:
                            hypo = f"{base_pts[0]}{base_pts[2]}"
                            print(f"[DEBUG {pid}] H info: SA=SB=SC, vuong tai B -> midpoint({hypo})")
                            return {'name': f'H_mp_{hypo}', 'type': 'midpoint', 'ref': hypo}
                        elif sp.simplify(a ** 2 + c ** 2 - b ** 2) == 0:
                            hypo = f"{base_pts[1]}{base_pts[2]}"
                            print(f"[DEBUG {pid}] H info: SA=SB=SC, vuong tai A -> midpoint({hypo})")
                            return {'name': f'H_mp_{hypo}', 'type': 'midpoint', 'ref': hypo}
                        elif sp.simplify(b ** 2 + c ** 2 - a ** 2) == 0:
                            hypo = f"{base_pts[0]}{base_pts[1]}"
                            print(f"[DEBUG {pid}] H info: SA=SB=SC, vuong tai C -> midpoint({hypo})")
                            return {'name': f'H_mp_{hypo}', 'type': 'midpoint', 'ref': hypo}
                    print(f"[DEBUG {pid}] H info: SA=SB=SC, khong vuong -> centroid")
                    return {'name': 'H_center', 'type': 'centroid', 'ref': "".join(base_pts)}

        # 5.5 Suy H từ góc giữa mặt bên và đáy nếu chưa có projection
        angles = self.data.get("angles", {})
        if not projs:
            for key, val in angles.items():
                if "angle_plane_plane" in key:
                    try:
                        content = key.split("(")[1].split(")")[0]
                        parts = [p.strip() for p in content.split(",")]
                        if len(parts) >= 2:
                            side_face = parts[0]
                            base_face = parts[1]
                            common = [p for p in side_face if p in base_face and p in base_pts]
                            if len(common) == 2:
                                edge = "".join(sorted(common))
                                pid = self.data.get("problem_id", "unknown")
                                print(f"[DEBUG {pid}] H info: suy tu goc mat ben -> midpoint({edge})")
                                return {'name': f'H_mp_{edge}', 'type': 'midpoint', 'ref': edge}
                    except:
                        pass

        # 6. Fallback cuối
        if base_pts:
            print(f"[DEBUG {pid}] H info: fallback cuoi -> vertex {base_pts[0]}")
            return {'name': base_pts[0], 'type': 'vertex', 'ref': None}
        raise ValueError("Không thể xác định chiến lược dựng hình!")

    def _infer_apex(self):
        vertices = self.data.get("vertices", [])
        base_pts = self.data.get("base_pts", [])
        if base_pts and vertices:
            remaining = [v for v in vertices if v not in base_pts]
            if remaining:
                self.data["base_pts"] = base_pts
                return remaining[0]
        if len(vertices) == 4 and not base_pts:
            self.data["base_pts"] = vertices[1:]
            return vertices[0]
        return None

    # ─────────────────────────────────────────────
    # BƯỚC 2: DỰNG ĐÁY
    # ─────────────────────────────────────────────
    def _build_base_relative_to_H(self, h_info):
        h_name = h_info['name']
        h_type = h_info['type']
        base_pts = self.data.get("base_pts", [])
        if not base_pts:
            base_pts = ["A", "B", "C"]
        lengths = self.data.get("lengths", {})
        shape = self.data.get("shape_type", "")

        if h_type == 'trirectangular':
            self._build_trirectangular(h_name, base_pts, lengths)
            return

        self.coords[h_name] = sp.Matrix([0, 0, 0])

        if h_type == 'vertex':
            self._build_vertex_base_v2(h_name, base_pts, lengths, shape)
        elif h_type == 'midpoint':
            self._build_midpoint_base_v2(h_info['ref'], base_pts, lengths, shape)
        elif h_type == 'centroid':
            self._build_centroid_base_v2(base_pts, lengths, shape, h_info['ref'])
        else:
            self._build_fallback_base_v2(base_pts, lengths)

        self._auto_compute_height(h_info)
        pid = self.data.get("problem_id", "unknown")
        print(f"[DEBUG {pid}] Coords after base:")
        for k, v in self.coords.items():
            print(f"  {k}: {v}")


    def _auto_compute_height(self, h_info):
        h_name = h_info['name']
        h_type = h_info['type']
        apex = self.data.get("apex")
        lengths = self.data.get("lengths", {})
        base_pts = self.data.get("base_pts", [])

        for k in (f"{apex}{h_name}", f"{h_name}{apex}"):
            if k in lengths:
                return

        if h_type == 'trirectangular':
            return

        for bp in base_pts:
            if bp not in self.coords or h_name not in self.coords:
                continue
            edge_key = f"{apex}{bp}"
            if edge_key not in lengths and f"{bp}{apex}" not in lengths:
                continue
            edge_val = self._parse_length(lengths.get(edge_key, lengths.get(f"{bp}{apex}")))
            if edge_val is None:
                continue
            dist_h = (self.coords[bp] - self.coords[h_name]).norm()
            sq = edge_val ** 2 - dist_h ** 2
            if sq.is_positive:
                h_val = sp.sqrt(sq)
                lengths[f"{apex}{h_name}"] = str(sp.simplify(h_val))
                return

    def _build_vertex_base_v2(self, h_name, base_pts, lengths, shape):
        apex = self.data.get("apex", "S")
        h_len_str = lengths.get(f"{apex}{h_name}", lengths.get(f"{h_name}{apex}"))
        h_val = self._parse_length(h_len_str) if h_len_str else None

        if h_val:
            for v in base_pts:
                if v != h_name:
                    edge = f"{h_name}{v}"
                    if edge not in lengths and f"{v}{h_name}" not in lengths:
                        hypo = lengths.get(f"{apex}{v}", lengths.get(f"{v}{apex}"))
                        if hypo:
                            hypo_val = self._parse_length(hypo)
                            comp = sp.simplify(hypo_val ** 2 - h_val ** 2)
                            if comp > 0:
                                lengths[edge] = str(sp.simplify(sp.sqrt(comp)))

        v_others = [v for v in base_pts if v != h_name]
        v_next = v_others[0] if len(v_others) > 0 else 'X'
        v_prev = v_others[1] if len(v_others) > 1 else 'Y'

        d_next = self._parse_length(lengths.get(f"{h_name}{v_next}", lengths.get(f"{v_next}{h_name}", "a")))
        self.coords[v_next] = sp.Matrix([d_next, 0, 0])

        if v_prev != 'Y':
            d_prev = self._parse_length(lengths.get(f"{h_name}{v_prev}", lengths.get(f"{v_prev}{h_name}", "a")))
            angle_key1 = f"angle_{v_next}{h_name}{v_prev}"
            angle_key2 = f"angle_{v_prev}{h_name}{v_next}"
            angles = self.data.get("angles", {})
            angle_val = angles.get(angle_key1) or angles.get(angle_key2)

            if angle_val is not None:
                angle_rad = sp.rad(sp.sympify(angle_val))
                x = d_prev * sp.cos(angle_rad)
                y = d_prev * sp.sin(angle_rad)
                self.coords[v_prev] = sp.Matrix([x, y, 0])
            else:
                perps_str = str(self.data.get("perpendiculars", []))
                is_right = (f"{h_name}{v_next}" in perps_str or f"{v_next}{h_name}" in perps_str) and \
                           (f"{v_next}{v_prev}" in perps_str or f"{v_prev}{v_next}" in perps_str)
                if is_right:
                    d_edge = self._parse_length(lengths.get(f"{v_next}{v_prev}", lengths.get(f"{v_prev}{v_next}", "a")))
                    self.coords[v_prev] = sp.Matrix([d_next, d_edge, 0])
                else:
                    self.coords[v_prev] = sp.Matrix([0, d_prev, 0])

        if shape in ["rectangular_pyramid", "square_pyramid", "rhombus_pyramid", "polygon_pyramid"] and len(
                v_others) >= 3:
            v_opp_list = [v for v in v_others if v not in [v_next, v_prev]]
            if v_opp_list:
                opp_pt = v_opp_list[0]
                # Lấy độ dài cạnh từ H đến điểm đối diện (ví dụ AD)
                opp_len = self._parse_length(lengths.get(f"{h_name}{opp_pt}", lengths.get(f"{opp_pt}{h_name}", "a")))
                # Đặt điểm đối diện trên trục Oy (giả sử Oy hướng từ H đến v_prev, nhưng với hình vuông, điểm đối diện nằm trên Oy)
                self.coords[opp_pt] = sp.Matrix([0, opp_len, 0])

    def _build_midpoint_base_v2(self, edge_str, base_pts, lengths, shape):
        p1, p2 = edge_str[0], edge_str[1]
        c = self._parse_length(lengths.get(f"{p1}{p2}", lengths.get(f"{p2}{p1}", "a")))
        half = c / 2
        self.coords[p1] = sp.Matrix([-half, 0, 0])
        self.coords[p2] = sp.Matrix([half, 0, 0])
        if shape in ["square_pyramid", "regular_square_pyramid", "rectangular_pyramid"]:
            other_pts = [v for v in base_pts if v not in (p1, p2)]

            # Tạo tập hợp các cạnh đáy hợp lệ: chỉ những cặp đỉnh liền kề trong base_pts
            valid_edges = set()
            n = len(base_pts)
            for i in range(n):
                j = (i + 1) % n
                valid_edges.add(f"{base_pts[i]}{base_pts[j]}")
                valid_edges.add(f"{base_pts[j]}{base_pts[i]}")

            for pt in other_pts:
                placed = False
                # Thử nối với p1
                edge1 = f"{p1}{pt}"
                if edge1 in lengths and edge1 in valid_edges:
                    l = self._parse_length(lengths[edge1])
                    self.coords[pt] = sp.Matrix([-half, l, 0])
                    placed = True
                elif f"{pt}{p1}" in lengths and f"{pt}{p1}" in valid_edges:
                    l = self._parse_length(lengths[f"{pt}{p1}"])
                    self.coords[pt] = sp.Matrix([-half, l, 0])
                    placed = True

                # Nếu chưa đặt, thử nối với p2
                if not placed:
                    edge2 = f"{p2}{pt}"
                    if edge2 in lengths and edge2 in valid_edges:
                        l = self._parse_length(lengths[edge2])
                        self.coords[pt] = sp.Matrix([half, l, 0])
                    elif f"{pt}{p2}" in lengths and f"{pt}{p2}" in valid_edges:
                        l = self._parse_length(lengths[f"{pt}{p2}"])
                        self.coords[pt] = sp.Matrix([half, l, 0])

            # Nếu còn đỉnh chưa có tọa độ, dùng phép đối xứng
            missing = [v for v in other_pts if v not in self.coords]
            if missing and len(missing) == 1:
                last_pt = missing[0]
                known = [v for v in other_pts if v in self.coords]
                if len(known) == 1:
                    # D = A + C - B (nếu known là C)
                    if f"{p2}{known[0]}" in lengths or f"{known[0]}{p2}" in lengths:
                        self.coords[last_pt] = self.coords[p1] + self.coords[known[0]] - self.coords[p2]
                    else:
                        self.coords[last_pt] = self.coords[p2] + self.coords[known[0]] - self.coords[p1]
        else:
            # Đáy tam giác giữ nguyên
            p3 = [v for v in base_pts if v not in (p1, p2)][0]
            a = self._parse_length(lengths.get(f"{p1}{p3}", lengths.get(f"{p3}{p1}")))
            b = self._parse_length(lengths.get(f"{p2}{p3}", lengths.get(f"{p3}{p2}")))

            if a is not None and b is not None:
                cos_theta = (c ** 2 + a ** 2 - b ** 2) / (2 * c * a)
                cos_theta = max(-1, min(1, cos_theta))
                sin_theta = sp.sqrt(1 - cos_theta ** 2)
                x = a * cos_theta
                y = a * sin_theta
                self.coords[p3] = self.coords[p1] + sp.Matrix([x, y, 0])
            else:
                self.coords[p3] = sp.Matrix([0, c * sp.sqrt(3) / 2, 0])

    def _build_centroid_base_v2(self, base_pts, lengths, shape, ref_face=None):
        if shape in ["regular_square_pyramid", "square_pyramid", "rectangular_pyramid"]:
            side_key = None
            if len(base_pts) >= 2:
                for k in [f"{base_pts[0]}{base_pts[1]}", f"{base_pts[1]}{base_pts[0]}"]:
                    if k in lengths:
                        side_key = k
                        break
            c = self._parse_length(lengths.get(side_key, "a")) if side_key else self._parse_length("a")
            half = c / 2
            if len(base_pts) >= 4:
                self.coords[base_pts[0]] = sp.Matrix([-half, -half, 0])
                self.coords[base_pts[1]] = sp.Matrix([half, -half, 0])
                self.coords[base_pts[2]] = sp.Matrix([half, half, 0])
                self.coords[base_pts[3]] = sp.Matrix([-half, half, 0])
        else:
            c = self._find_side_length(base_pts, lengths)
            R = c * sp.sqrt(3) / 3
            r = c * sp.sqrt(3) / 6
            if len(base_pts) >= 3:
                self.coords[base_pts[0]] = sp.Matrix([0, R, 0])
                self.coords[base_pts[1]] = sp.Matrix([-c / 2, -r, 0])
                self.coords[base_pts[2]] = sp.Matrix([c / 2, -r, 0])

    def _build_fallback_base_v2(self, base_pts, lengths):
        c = self._find_side_length(base_pts, lengths)
        R = c * sp.sqrt(3) / 3
        r = c * sp.sqrt(3) / 6
        if len(base_pts) >= 3:
            self.coords[base_pts[0]] = sp.Matrix([0, R, 0])
            self.coords[base_pts[1]] = sp.Matrix([-c / 2, -r, 0])
            self.coords[base_pts[2]] = sp.Matrix([c / 2, -r, 0])

    def _find_side_length(self, base_pts, lengths):
        for i in range(len(base_pts)):
            for j in range(i + 1, len(base_pts)):
                key = f"{base_pts[i]}{base_pts[j]}"
                if key in lengths:
                    return self._parse_length(lengths[key])
                key2 = f"{base_pts[j]}{base_pts[i]}"
                if key2 in lengths:
                    return self._parse_length(lengths[key2])
        return self.a

    def _build_trirectangular(self, apex, base_pts, lengths):
        self.coords[apex] = sp.Matrix([0, 0, 0])
        axes = [sp.Matrix([1, 0, 0]), sp.Matrix([0, 1, 0]), sp.Matrix([0, 0, 1])]
        for i, b_pt in enumerate(base_pts[:3]):
            len_key = f"{apex}{b_pt}"
            if len_key in lengths:
                length = self._parse_length(lengths[len_key])
            else:
                len_key_rev = f"{b_pt}{apex}"
                if len_key_rev in lengths:
                    length = self._parse_length(lengths[len_key_rev])
                else:
                    length = self.a
            self.coords[b_pt] = axes[i] * length

    def _compute_height_from_angle(self, h_info, apex, angles, lengths, base_pts):
        h_name = h_info['name']
        h_type = h_info['type']
        h_ref = h_info.get('ref')

        for key, val in angles.items():
            # Chỉ xét góc dạng angle_XYZ (3 chữ)
            if not key.startswith("angle_") or "plane" in key:
                continue
            name = key[6:]
            if len(name) != 3 or apex not in name:
                continue
            pts = [c for c in name if c != apex]
            if len(pts) != 2:
                continue
            p, q = pts

            dist_base = None

            # Trường hợp 1: H trùng với một trong hai điểm
            if p == h_name or q == h_name:
                base_pt = p if p != h_name else q
                if base_pt in self.coords and h_name in self.coords:
                    dist_base = (self.coords[base_pt] - self.coords[h_name]).norm()

            # Trường hợp 2: H là trung điểm của đoạn thẳng chứa p, q
            elif h_type == 'midpoint' and h_ref:
                if (p in h_ref) and (q in h_ref):
                    for pt in (p, q):
                        if pt in self.coords and h_name in self.coords:
                            d = (self.coords[pt] - self.coords[h_name]).norm()
                            if d != 0:
                                dist_base = d
                                break

            if dist_base is not None and dist_base != 0:
                try:
                    angle_rad = sp.rad(sp.sympify(val))
                    return sp.simplify(dist_base * sp.tan(angle_rad))
                except:
                    pass
        return None


    # ─────────────────────────────────────────────
    # BƯỚC 3: ĐỈNH CHÓP
    # ─────────────────────────────────────────────
    def _build_apex(self, h_info):
        apex = self.data.get("apex")
        h_name = h_info['name']
        h_type = h_info['type']
        lengths = self.data.get("lengths", {})
        angles = self.data.get("angles", {})
        base_pts = self.data.get("base_pts", [])
        specials = self.data.get("special_points", {})


        if h_type == 'trirectangular':
            return

        h_val = None

        for key, expr_str in lengths.items():
            if apex not in key:
                continue
            other = key.replace(apex, '')
            if other == h_name or other == h_name.replace('H_', ''):
                h_val = self._parse_length(expr_str)
                break

        # Nếu chưa tìm thấy SH và H là centroid, thử tìm SO (hoặc tên điểm đặc biệt tương tự)
        if not h_val and h_type == 'centroid':
            for pt_name in specials:
                # Kiểm tra cả hai thứ tự: SO và OS
                for suffix in [f"{apex}{pt_name}", f"{pt_name}{apex}"]:
                    if suffix in lengths:
                        h_val = self._parse_length(lengths[suffix])
                        break
                if h_val:
                    break


        # Thử tính h từ góc giữa cạnh bên và cạnh đáy (vd: angle_ABS = 60, H trung điểm AB)
        if not h_val:
            for key, val in angles.items():
                # Chỉ xét góc dạng angle_XYZ (3 chữ cái) không có "plane"
                if key.startswith("angle_") and "plane" not in key:
                    name = key[6:]  # bỏ "angle_"
                    if len(name) == 3 and apex in name:
                        # Xác định 2 điểm còn lại
                        pts = [c for c in name if c != apex]
                        if len(pts) == 2:
                            p1, p2 = pts
                            # Kiểm tra xem một trong hai điểm đó có phải là H hoặc H nằm trên đoạn nối chúng không
                            if p1 == h_name or p2 == h_name:
                                base_pt = p1 if p1 != h_name else p2
                                if base_pt in self.coords and h_name in self.coords:
                                    dist_base = (self.coords[base_pt] - self.coords[h_name]).norm()
                                    if dist_base != 0:
                                        try:
                                            angle_rad = sp.rad(sp.sympify(val))
                                            h_val = sp.simplify(dist_base * sp.tan(angle_rad))
                                            break
                                        except:
                                            pass
                            # Nếu H là trung điểm của cạnh chứa p1, p2 (vd H trung điểm AB, góc ABS)
                            if h_type == 'midpoint' and h_info.get('ref'):
                                ref_edge = h_info['ref']
                                if (p1 in ref_edge) and (p2 in ref_edge):
                                    # Khoảng cách từ p1 hoặc p2 đến H là nửa cạnh
                                    # Chọn điểm gần đỉnh của góc (vd góc ABS -> B là đỉnh, H trung điểm AB -> BH = AB/2)
                                    for pt in (p1, p2):
                                        if pt in self.coords and h_name in self.coords:
                                            # Nếu pt là một đầu của ref_edge
                                            if pt in ref_edge:
                                                dist_base = (self.coords[pt] - self.coords[h_name]).norm()
                                                if dist_base != 0:
                                                    try:
                                                        angle_rad = sp.rad(sp.sympify(val))
                                                        h_val = sp.simplify(dist_base * sp.tan(angle_rad))
                                                        break
                                                    except:
                                                        pass
                                    if h_val:
                                        break

        if not h_val:
            for key, val in angles.items():
                try:
                    angle_rad = sp.rad(sp.sympify(val))
                except:
                    continue
                if "angle_line_plane" in key:
                    m = re.search(r'\(([^,]+),([^)]+)\)', key)
                    if m:
                        line = m.group(1).strip()
                        for pt in line:
                            if pt in self.coords and pt in base_pts:
                                dist_base = (self.coords[pt] - self.coords[h_name]).norm()
                                if dist_base != 0:
                                    h_val = sp.simplify(dist_base * sp.tan(angle_rad))
                                    break
                        if h_val:
                            break
                elif "angle_plane_plane" in key:
                    parts = key.split("(")[1].split(")")[0].split(",") if "(" in key else []
                    if len(parts) >= 1:
                        face_pts = [p.strip() for p in parts[0] if p.strip() in base_pts]
                        if len(face_pts) >= 2:
                            mid_edge = (self.coords[face_pts[0]] + self.coords[face_pts[1]]) / 2
                            dist_edge = (mid_edge - self.coords[h_name]).norm()

                            # Nếu H là trung điểm của giao tuyến, dist_edge = 0
                            # Ta cần khoảng cách đến cạnh đối diện
                            if dist_edge == 0 and h_type == 'midpoint' and h_info.get('ref'):
                                ref_edge = h_info['ref']
                                if len(base_pts) == 4:
                                    # Xác định cạnh đối diện
                                    idx = -1
                                    for i in range(len(base_pts)):
                                        e1, e2 = base_pts[i], base_pts[(i + 1) % 4]
                                        if (e1 == ref_edge[0] and e2 == ref_edge[1]) or (
                                                e1 == ref_edge[1] and e2 == ref_edge[0]):
                                            idx = i
                                            break
                                    if idx != -1:
                                        opp1 = base_pts[(idx + 2) % 4]
                                        opp2 = base_pts[(idx + 3) % 4]
                                        mid_opp = (self.coords[opp1] + self.coords[opp2]) / 2
                                        dist_edge = (mid_opp - self.coords[h_name]).norm()
                                elif len(base_pts) == 3:
                                    # Đáy tam giác: khoảng cách từ H đến đỉnh đối diện
                                    for v in base_pts:
                                        if v not in ref_edge:
                                            dist_edge = (self.coords[v] - self.coords[h_name]).norm()
                                            break

                            if dist_edge != 0:
                                h_val = sp.simplify(dist_edge * sp.tan(angle_rad))
                                break
        if not h_val:
            for edge, length_str in lengths.items():
                if apex not in edge:
                    continue
                base_pt = edge.replace(apex, "").strip()
                if base_pt not in base_pts or base_pt not in self.coords:
                    continue
                edge_val = self._parse_length(length_str)
                dist_base = sp.simplify((self.coords[base_pt] - self.coords[h_name]).norm())
                sq_diff = sp.simplify(edge_val ** 2 - dist_base ** 2)
                if sq_diff.is_positive:
                    h_val = sp.sqrt(sq_diff)
                    break

        if h_val is None or h_val in (sp.zoo, sp.oo, -sp.oo):
            h_val = self.a

        pid = self.data.get("problem_id", "unknown")
        print(f"[DEBUG {pid}] apex={apex}, h_val={h_val}")

        self.coords[apex] = sp.Matrix([0, 0, h_val])

    # ─────────────────────────────────────────────
    # BƯỚC 4: ĐIỂM ĐẶC BIỆT
    # ─────────────────────────────────────────────
    def _build_special_points(self):
        specials = self.data.get("special_points", {})
        for _ in range(2):
            for pt_name, desc in specials.items():
                if pt_name in self.coords:
                    continue
                try:
                    self._build_one_special(pt_name, desc)
                except Exception as e:
                    print(f"LỖI tạo điểm '{pt_name}' (desc={desc}): {e}")

    def _build_one_special(self, pt_name, desc):
        if "midpoint_of" in desc:
            edge = desc.split("(")[1].split(")")[0]
            pts = [p for p in edge if p in self.coords]
            if len(pts) >= 2:
                self.coords[pt_name] = (self.coords[pts[0]] + self.coords[pts[1]]) / 2
        elif "centroid_of" in desc or "center_of" in desc:
            face = desc.split("(")[1].split(")")[0]
            valid = [self.coords[v] for v in face if v in self.coords]
            if valid:
                self.coords[pt_name] = sum(valid, sp.Matrix([0, 0, 0])) / len(valid)
        elif "point_on_segment" in desc:
            inner = desc.split("(")[1].split(")")[0]
            parts = inner.split(",")
            if len(parts) >= 2:
                seg_str = parts[0].strip()
                ratio_str = parts[1].strip()
                if "=" in ratio_str:
                    ratio_str = ratio_str.split("=")[1].strip()
                try:
                    ratio = sp.sympify(ratio_str)
                except:
                    ratio = sp.Rational(1, 2)  # Mặc định trung điểm
            else:
                # Không có ratio -> trung điểm
                seg_str = parts[0].strip()
                ratio = sp.Rational(1, 2)
            if len(seg_str) == 2 and seg_str[0] in self.coords and seg_str[1] in self.coords:
                A = self.coords[seg_str[0]]
                B = self.coords[seg_str[1]]
                self.coords[pt_name] = A + ratio * (B - A)
        elif "projection_of" in desc and "onto" in desc:
            # Định dạng: projection_of(A, onto(SB))
            m = re.search(r'projection_of\(([^,]+),\s*onto\(([^)]+)\)\)', desc)
            if m:
                p_name = m.group(1).strip()
                line_str = m.group(2).strip()
                if p_name in self.coords and len(line_str) == 2 and line_str[0] in self.coords and line_str[
                    1] in self.coords:
                    P = self.coords[p_name]
                    A = self.coords[line_str[0]]
                    B = self.coords[line_str[1]]
                    AB = B - A
                    t = (P - A).dot(AB) / AB.dot(AB)
                    self.coords[pt_name] = A + t * AB
        elif "projection_of" in desc:
            # Dạng cũ: projection_of(S, is(...)) hoặc projection_of(A, is(...))
            inner = desc.split("(")[1].split(")")[0]
            parts = [x.strip() for x in inner.split(",")]
            if len(parts) >= 2:
                p_name, line_str = parts[0], parts[1]
                if p_name in self.coords and len(line_str) >= 2:
                    A, B = line_str[0], line_str[1]
                    if A in self.coords and B in self.coords:
                        P = self.coords[p_name]
                        A_vec = self.coords[A]
                        B_vec = self.coords[B]
                        AB = B_vec - A_vec
                        t = (P - A_vec).dot(AB) / AB.dot(AB)
                        self.coords[pt_name] = A_vec + t * AB
        elif "point_on" in desc:
            inner = desc.split("(")[1].split(")")[0].strip()
            if len(inner) >= 2 and inner[0] in self.coords and inner[1] in self.coords:
                self.coords[pt_name] = (self.coords[inner[0]] + self.coords[inner[1]]) / 2
        if pt_name == 'G':
            pid = self.data.get("problem_id", "unknown")
            print(f"[DEBUG {pid}] G coords = {self.coords.get('G')}")

    def _validate_system(self, h_info):
        return True