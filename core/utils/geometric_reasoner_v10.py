import sympy as sp
import re
from typing import Dict, List, Optional


class GeometricReasoner:
    """
    Bộ suy luận hình học.
    Nhận parsed_data, bổ sung các thông tin còn thiếu (projections, lengths, angles...)
    dựa trên các quy tắc hình học thuần túy.
    """

    def __init__(self):
        self.rules = [
            self._rule_perpendicular_face,
            self._rule_equal_edges,
            self._rule_missing_base_edges,
        ]

    def enhance(self, parsed_data: Dict) -> Dict:
        """Chạy tất cả các quy tắc để làm giàu parsed_data."""
        for rule in self.rules:
            parsed_data = rule(parsed_data)
        return parsed_data

    # ─────────────────────────────────────────────
    # QUY TẮC 1: Mặt bên vuông góc đáy
    # ─────────────────────────────────────────────
    def _rule_perpendicular_face(self, data: Dict) -> Dict:
        """
        Nếu có mặt bên (P) vuông góc với đáy (Q), và trong (P) có SA = SB
        (tam giác cân tại S hoặc đều), thì hình chiếu của S là trung điểm của giao tuyến.
        """
        perps = data.get('perpendiculars', [])
        base_pts = data.get('base_pts', [])
        apex = data.get('apex', 'S')
        lengths = data.get('lengths', {})
        specials = data.setdefault('special_points', {})
        projs = data.setdefault('projections', [])

        # Nếu đã có projection rồi thì không cần thêm
        if projs:
            return data

        # Duyệt qua các perpendicular_line_plane để tìm mặt bên vuông góc đáy
        for perp in perps:
            if 'perpendicular_line_plane' not in perp:
                continue
            content = perp.split('(')[1].split(')')[0]
            parts = [s.strip() for s in content.split(',')]
            if len(parts) != 2:
                continue
            line, plane = parts[0], parts[1]

            # line là cạnh bên (vd: SA), plane là mặt đáy (vd: ABC)
            # Đây là trường hợp "SA vuông góc đáy", không phải mặt bên vuông góc đáy
            # => bỏ qua
            if len(line) == 2 and line[0] == apex:
                continue

            # Thực tế, perpendicular_line_plane thường là "SA vuông góc (ABCD)"
            # Còn "mặt bên (SAB) vuông góc (ABCD)" thường không được ghi ở perpendiculars
            # mà được mô tả trong đề bài. Chúng ta cần một cách khác để phát hiện.

        # Duyệt qua shape_type và các dấu hiệu khác để phát hiện mặt bên vuông góc đáy
        shape = data.get('shape_type', '')

        # Nếu là square_pyramid hoặc triangular_pyramid và có dấu hiệu mặt bên vuông góc
        if shape in ('square_pyramid', 'triangular_pyramid'):
            # Kiểm tra xem có cặp cạnh bên nào bằng nhau không (dấu hiệu của tam giác cân/đều)
            for i, bp1 in enumerate(base_pts):
                for bp2 in base_pts[i + 1:]:
                    edge1 = f"{apex}{bp1}"
                    edge2 = f"{apex}{bp2}"
                    val1 = lengths.get(edge1) or lengths.get(f"{bp1}{apex}")
                    val2 = lengths.get(edge2) or lengths.get(f"{bp2}{apex}")
                    if val1 and val2 and val1 == val2:
                        # SA = SB => mặt bên SAB cân tại S
                        # Nếu có thêm AB là cạnh chung với đáy => SAB vuông góc đáy?
                        # Đây chỉ là dấu hiệu yếu, cần thêm thông tin từ đề bài
                        pass

        # Vì không đủ thông tin để suy luận chính xác nếu không có mô tả rõ ràng,
        # chúng ta tạm thời bỏ qua quy tắc này và chờ cải thiện Reader.
        return data

    # ─────────────────────────────────────────────
    # QUY TẮC 2: SA = SB = SC → tâm ngoại tiếp đáy
    # ─────────────────────────────────────────────
    def _rule_equal_edges(self, data: Dict) -> Dict:
        """
        Nếu SA = SB = SC, hình chiếu của S là tâm đường tròn ngoại tiếp đáy.
        - Nếu đáy vuông tại A → trung điểm BC.
        - Nếu đáy đều → trọng tâm.
        """
        apex = data.get('apex', 'S')
        base_pts = data.get('base_pts', [])
        lengths = data.get('lengths', {})
        projs = data.setdefault('projections', [])
        specials = data.setdefault('special_points', {})

        if len(base_pts) != 3 or projs:
            return data

        # Kiểm tra SA = SB = SC
        edges = []
        for bp in base_pts:
            val = lengths.get(f"{apex}{bp}") or lengths.get(f"{bp}{apex}")
            if val:
                edges.append(val)
            else:
                return data
        if len(edges) != 3 or not (edges[0] == edges[1] == edges[2]):
            return data

        # Tìm góc vuông trong đáy (từ perpendiculars hoặc từ Pytago đảo)
        right_vertex = None
        # Cách 1: Từ perpendiculars
        for perp in data.get('perpendiculars', []):
            if 'perpendicular_line_line' in perp:
                content = perp.split('(')[1].split(')')[0]
                parts = [s.strip() for s in content.split(',')]
                if len(parts) == 2:
                    common = set(parts[0]) & set(parts[1])
                    if len(common) == 1:
                        v = list(common)[0]
                        if v in base_pts:
                            right_vertex = v
                            break
        # Cách 2: Pytago đảo
        if not right_vertex:
            a = self._parse_length(
                lengths.get(f"{base_pts[0]}{base_pts[1]}") or lengths.get(f"{base_pts[1]}{base_pts[0]}"))
            b = self._parse_length(
                lengths.get(f"{base_pts[1]}{base_pts[2]}") or lengths.get(f"{base_pts[2]}{base_pts[1]}"))
            c = self._parse_length(
                lengths.get(f"{base_pts[0]}{base_pts[2]}") or lengths.get(f"{base_pts[2]}{base_pts[0]}"))
            if a and b and c:
                if sp.simplify(a ** 2 + b ** 2 - c ** 2) == 0:
                    right_vertex = base_pts[1]  # vuông tại B
                elif sp.simplify(a ** 2 + c ** 2 - b ** 2) == 0:
                    right_vertex = base_pts[0]  # vuông tại A
                elif sp.simplify(b ** 2 + c ** 2 - a ** 2) == 0:
                    right_vertex = base_pts[2]  # vuông tại C

        if right_vertex:
            others = [p for p in base_pts if p != right_vertex]
            if len(others) == 2:
                hypo = f"{others[0]}{others[1]}"
                proj_str = f"projection_of({apex}, is(midpoint_of({hypo})))"
                if proj_str not in projs:
                    projs.append(proj_str)
                pt_name = f"H_mp_{hypo}"
                if pt_name not in specials:
                    specials[pt_name] = f"midpoint_of({hypo})"
                return data

        # Nếu không có góc vuông, mặc định là centroid (tạm chấp nhận)
        face = "".join(base_pts)
        proj_str = f"projection_of({apex}, is(centroid_of({face})))"
        if proj_str not in projs:
            projs.append(proj_str)
        pt_name = f"H_ct_{face}"
        if pt_name not in specials:
            specials[pt_name] = f"centroid_of({face})"
        return data

    # ─────────────────────────────────────────────
    # QUY TẮC 3: Bổ sung cạnh đáy cho hình đặc biệt
    # ─────────────────────────────────────────────
    def _rule_missing_base_edges(self, data: Dict) -> Dict:
        """Thêm các cạnh đáy còn thiếu cho hình vuông, chữ nhật, tam giác đều."""
        shape = data.get('shape_type', '')
        lengths = data.setdefault('lengths', {})
        base_pts = data.get('base_pts', [])

        # Hình vuông / chữ nhật
        if shape in ('square_pyramid', 'regular_square_pyramid'):
            if 'AB' in lengths:
                val = lengths['AB']
                for key in ['BC', 'CD', 'AD', 'DA']:
                    if key not in lengths:
                        lengths[key] = val
        elif shape == 'rectangular_pyramid':
            if 'AB' in lengths and 'AD' in lengths:
                ab, ad = lengths['AB'], lengths['AD']
                if 'BC' not in lengths:
                    lengths['BC'] = ad
                if 'CD' not in lengths:
                    lengths['CD'] = ab

        # Tam giác đều
        if shape in ('regular_triangular_pyramid', 'regular_tetrahedron') and len(base_pts) == 3:
            # Tìm một cạnh đã biết
            known_edge = None
            for i in range(len(base_pts)):
                for j in range(i + 1, len(base_pts)):
                    key = f"{base_pts[i]}{base_pts[j]}"
                    if key in lengths:
                        known_edge = lengths[key]
                        break
                if known_edge:
                    break
            if known_edge:
                for i in range(len(base_pts)):
                    for j in range(i + 1, len(base_pts)):
                        key = f"{base_pts[i]}{base_pts[j]}"
                        if key not in lengths:
                            lengths[key] = known_edge

        return data

    def _parse_length(self, expr_str: str):
        """Parse biểu thức độ dài sang sympy."""
        if not expr_str:
            return None
        try:
            a = sp.Symbol('a', positive=True)
            return sp.parsing.sympy_parser.parse_expr(str(expr_str).replace('^', '**'),
                                                      local_dict={'a': a, 'sqrt': sp.sqrt})
        except:
            return None