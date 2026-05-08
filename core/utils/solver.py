import sympy as sp
from core.utils.coordinate_engine_v10 import CoordinateEngine
from core.utils.math_engine_v10 import MathEngine
from core.utils.geometric_reasoner_v10 import GeometricReasoner
from core.utils.explanation_generator import ExplanationGenerator
from core.utils.renderer_agent import RendererAgent

def convert_coords_to_numeric(coords, a_val=1.0):
    import math
    numeric = {}
    for name, val in coords.items():
        if name.startswith('__'):
            continue
        if hasattr(val, 'shape') and val.shape == (3, 1):
            coord_list = []
            for i in range(3):
                expr = val[i, 0]
                expr_str = str(expr).replace('a', str(a_val))
                try:
                    value = eval(expr_str, {"__builtins__": None}, {"sqrt": math.sqrt})
                except:
                    value = 0.0
                coord_list.append(float(value))
            numeric[name] = coord_list
        elif isinstance(val, (list, tuple)) and len(val) == 3:
            numeric[name] = [float(x) for x in val]
    return numeric

def solve_problem(parsed_data):
    try:
        reasoner = GeometricReasoner()
        parsed = reasoner.enhance(parsed_data)
        goal = parsed.get('goal', {})
        eng2 = CoordinateEngine(parsed)
        coords = eng2.build_system()
        coords['__given_values__'] = parsed.get('given_values', {})
        coords['__lengths__'] = parsed.get('lengths', {})
        coords['__angles__'] = parsed.get('angles', {})
        goal['pid'] = parsed.get('problem_id', 'unknown')
        eng3 = MathEngine(coords, goal)
        res = eng3.solve()
        if not res or 'final' not in res:
            return None, None, None, None

        final_val = sp.simplify(res['final'])
        final_val = sp.nsimplify(final_val, [sp.sqrt(2), sp.sqrt(3), sp.sqrt(6)])  # đưa về căn đẹp
        result_str = sp.latex(final_val)

        explainer = ExplanationGenerator(coords, goal, parsed, result_value=final_val)
        explanation_text = explainer.generate()  # chuỗi markdown tổng
        steps = explainer.get_steps()  # danh sách các bước (sẽ thêm hàm này)

        numeric_coords = convert_coords_to_numeric(coords)
        renderer = RendererAgent()
        figure_json = renderer.render(numeric_coords,
                                      apex=parsed.get('apex'),
                                      base_pts=parsed.get('base_pts'))

        return result_str, explanation_text, figure_json, steps
    except Exception as e:
        return None, f"Lỗi: {str(e)}", None, None