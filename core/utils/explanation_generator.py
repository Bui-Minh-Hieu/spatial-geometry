import sympy as sp
from typing import Dict, Any

class ExplanationGenerator:
    def __init__(self, coords: Dict[str, sp.Matrix], goal: Dict[str, Any], parsed_data: Dict[str, Any], result_value=None):
        self.coords = coords
        self.goal = goal
        self.parsed = parsed_data
        self.result = result_value

    def generate(self) -> str:
        """Trả về toàn bộ lời giải dưới dạng markdown đẹp."""
        steps = self._build_steps(verbose=True)
        return "\n\n".join([title + "\n" + content for title, content in steps])

    def get_steps(self) -> list:
        """Trả về danh sách các bước, mỗi bước là tuple (tiêu đề, nội dung chi tiết)."""
        return self._build_steps(verbose=True)

    def _build_steps(self, verbose=True):
        action = self.goal.get("action")
        target = self.goal.get("target")
        params = self.goal.get("params", {})
        steps = [
            ("1️⃣ Chọn hệ trục tọa độ", self._step1_origin(verbose)),
            ("2️⃣ Gắn trục tọa độ", self._step2_axes(verbose)),
            ("3️⃣ Tọa độ các điểm", self._step3_coords(verbose)),
            ("4️⃣ Xác định công thức cần dùng", self._step4_formula(action, target, params)),
            ("5️⃣ Thay số và tính toán", self._step5_substitution(action, target, params)),
            ("6️⃣ Kết luận", self._step6_conclusion()),
        ]
        return steps

    def _step1_origin(self, verbose=False) -> str:
        base_pts = self.parsed.get("base_pts", [])
        apex = self.parsed.get("apex", "S")
        origin = base_pts[0] if base_pts else "A"

        lines = []
        lines.append(f"- Gốc tọa độ O đặt tại điểm {origin}.")
        if verbose:
            lines.append(
                f"  >Lý do: {origin} là một đỉnh của đáy, giúp đáy nằm trong mặt phẳng Oxy, dễ dàng xác định tọa độ các đỉnh còn lại.")
        return "\n".join(lines)

    def _step2_axes(self, verbose=False) -> str:
        base_pts = self.parsed.get("base_pts", [])
        apex = self.parsed.get("apex", "S")
        origin = base_pts[0] if base_pts else "A"
        x_dir = base_pts[1] if len(base_pts) > 1 else "B"
        y_dir = base_pts[-1] if len(base_pts) >= 3 else "D"

        lines = []
        lines.append(f"- Trục Ox hướng từ {origin} đến {x_dir}.")
        lines.append(f"- Trục Oy hướng từ {origin} đến {y_dir}.")
        lines.append(f"- Trục Oz hướng từ {origin} đến {apex} (vuông góc với đáy).")
        if verbose:
            lines.append(f"  >Lý do: Vì {apex}{origin} vuông góc với đáy nên trục Oz trùng với đường cao, giúp tọa độ đỉnh chỉ có z dương.")
        return "\n".join(lines)

    def _step3_coords(self, verbose=False) -> str:
        lines = []
        base_pts = self.parsed.get("base_pts", [])
        apex = self.parsed.get("apex", "S")
        shape = self.parsed.get("shape_type", "")

        if verbose:
            if shape in ("square_pyramid", "regular_square_pyramid"):
                lines.append("- Đáy là hình vuông cạnh a → các đỉnh đáy có tọa độ (0,0), (a,0), (a,a), (0,a).")
            elif shape in ("rectangular_pyramid"):
                lines.append("- Đáy là hình chữ nhật → tọa độ các đỉnh dựa trên chiều dài các cạnh.")
            else:
                lines.append("- Tọa độ các đỉnh đáy được xác định dựa trên độ dài các cạnh và góc giữa chúng.")
            lines.append(f"- Đỉnh {apex} nằm trên trục Oz, có tọa độ (0, 0, h) với h được tính từ dữ kiện đề bài.")

        # Liệt kê tọa độ dạng LaTeX
        for name, vec in sorted(self.coords.items()):
            if name.startswith('__') or not isinstance(vec, sp.Matrix):
                continue
            if vec.shape != (3, 1):
                continue
            # Chuyển từng thành phần sang LaTeX
            comps = [sp.latex(sp.simplify(c)) for c in vec]
            coord_latex = f"({', '.join(comps)})"
            note = ""
            if name == apex:
                note = " (đỉnh chóp)"
            elif name in base_pts:
                note = " (đáy)"
            lines.append(f"- {name} = \\({coord_latex}\\){note}")
        return "\n".join(lines)

    def _step4_formula(self, action: str, target: str, params: dict) -> str:
        if action == "distance" and target == "point_to_plane":
            point = params.get("point")
            plane = params.get("plane", [])
            p0 = plane[0] if plane else "A"
            return (
                f" Khoảng cách từ điểm {point} đến mặt phẳng ({','.join(plane)})\n"
                f"- Công thức: \\( d = \\frac{{|\\vec{{{p0}{point}}} \\cdot \\vec{{n}}|}}{{|\\vec{{n}}|}} \\) "
                f"với \\(\\vec{{n}}\\) là vector pháp tuyến của mặt phẳng."
            )
        elif action == "angle" and target == "lines_angle":
            line1 = params.get("line1")
            line2 = params.get("line2")
            return (f" Góc giữa hai đường thẳng {line1} và {line2}\n"
                    f"- Công thức: \\( \\cos \\varphi = \\frac{{|\\vec{{u}} \\cdot \\vec{{v}}|}}{{|\\vec{{u}}| \\cdot |\\vec{{v}}|}} \\)")
        elif action == "angle" and target == "line_plane_angle":
            line = params.get("line")
            plane = params.get("plane", [])
            return (f" Góc giữa đường thẳng {line} và mặt phẳng ({','.join(plane)})\n- "
                    f"Công thức: \\( \\sin \\varphi = \\frac{{|\\vec{{u}} \\cdot \\vec{{n}}|}}{{|\\vec{{u}}| \\cdot |\\vec{{n}}|}} \\)")
        elif action == "volume":
            shape = params.get("shape", "chóp")
            return (f" Thể tích khối {shape}\n- "
                    f"Công thức: \\( V = \\frac{{1}}{{3}} \\times \\text{{diện tích đáy}} \\times \\text{{chiều cao}} \\)")
        else:
            return " Áp dụng công thức tương ứng."

    def _step5_substitution(self, action: str, target: str, params: dict) -> str:
        lines = []
        try:
            if action == "distance" and target == "point_to_plane":
                point = params.get("point")
                plane = params.get("plane", [])
                if len(plane) >= 3 and point in self.coords:
                    P0, P1, P2 = plane[0], plane[1], plane[2]
                    if all(p in self.coords for p in [point, P0, P1, P2]):
                        v1 = self.coords[P1] - self.coords[P0]
                        v2 = self.coords[P2] - self.coords[P0]
                        n = v1.cross(v2)
                        v_point = self.coords[point] - self.coords[P0]
                        dot = v_point.dot(n)
                        norm_n = sp.simplify(n.norm())
                        d = sp.simplify(abs(dot) / norm_n)

                        lines.append(
                            f"- Vector chỉ phương: \\(\\vec{{{P0}{P1}}} = {self._vec_to_str(v1)}\\), \\(\\vec{{{P0}{P2}}} = {self._vec_to_str(v2)}\\)")
                        lines.append(
                            f"- Vector pháp tuyến: \\(\\vec{{n}} = \\vec{{{P0}{P1}}} \\times \\vec{{{P0}{P2}}} = {self._vec_to_str(n)}\\)")
                        lines.append(f"- Vector \\(\\vec{{{P0}{point}}} = {self._vec_to_str(v_point)}\\)")
                        lines.append(
                            f"- Tích vô hướng: \\(\\vec{{{P0}{point}}} \\cdot \\vec{{n}} = {sp.latex(sp.simplify(dot))}\\)")
                        lines.append(f"- Độ dài pháp vector: \\(|\\vec{{n}}| = {sp.latex(sp.simplify(norm_n))}\\)")
                        lines.append(
                            f"- Khoảng cách: \\(d = \\frac{{|{sp.latex(sp.simplify(dot))}|}}{{{sp.latex(sp.simplify(norm_n))}}} = {sp.latex(d)}\\)")

            elif action == "angle" and target == "lines_angle":
                line1 = params.get("line1")
                line2 = params.get("line2")
                if len(line1) == 2 and len(line2) == 2:
                    p1, p2 = line1[0], line1[1]
                    q1, q2 = line2[0], line2[1]
                    if all(p in self.coords for p in [p1, p2, q1, q2]):
                        u = self.coords[p2] - self.coords[p1]
                        v = self.coords[q2] - self.coords[q1]
                        dot = u.dot(v)
                        nu = u.norm()
                        nv = v.norm()
                        cos = abs(dot) / (nu * nv)
                        angle = sp.simplify(sp.acos(cos) * 180 / sp.pi)
                        lines.append(f"- Vector \\(\\vec{{{line1}}} = {self._vec_to_str(u)}\\)")
                        lines.append(f"- Vector \\(\\vec{{{line2}}} = {self._vec_to_str(v)}\\)")
                        lines.append(f"- \\(|\\vec{{{line1}}}| = {sp.simplify(nu)}\\), \\(|\\vec{{{line2}}}| = {sp.simplify(nv)}\\)")
                        lines.append(f"- \\(\\cos \\varphi = \\frac{{|{sp.simplify(dot)}|}}{{{sp.simplify(nu)} \\cdot {sp.simplify(nv)}}} = {sp.simplify(cos)}\\)")
                        lines.append(f"- \\(\\varphi \\approx {angle}^\\circ\\)")
        except Exception as e:
            lines.append(f"- ❌ Lỗi tính toán: {e}")
        return "\n".join(lines) if lines else "Không thể thực hiện tính toán."

    def _vec_to_str(self, vec):
        comps = []
        for c in vec:
            c_s = sp.nsimplify(c, [sp.sqrt(2), sp.sqrt(3), sp.sqrt(6)])
            comps.append(sp.latex(c_s))
        return f"({',\\ '.join(comps)})"

    def _step6_conclusion(self) -> str:
        if self.result is not None:
            result_simplified = sp.simplify(self.result)
            return f"\\[ \\boxed{{{sp.latex(result_simplified)}}} \\]"
        return "Không xác định được kết quả."

