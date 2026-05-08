import plotly.graph_objects as go
import json


class RendererAgent:
    def render(self, coords, apex=None, base_pts=None):
        print("🎨 [Renderer Agent] Đang vẽ hình 3D...")

        # Lọc các điểm (bỏ key bắt đầu bằng '__')
        pts = {}
        for name, val in coords.items():
            if name.startswith('__'):
                continue
            if isinstance(val, (list, tuple)) and len(val) == 3:
                try:
                    pts[name] = [float(val[0]), float(val[1]), float(val[2])]
                except:
                    continue

        if len(pts) < 4:
            return None

        x = [p[0] for p in pts.values()]
        y = [p[1] for p in pts.values()]
        z = [p[2] for p in pts.values()]
        labels = list(pts.keys())

        fig = go.Figure()

        # Vẽ các điểm và nhãn
        fig.add_trace(go.Scatter3d(
            x=x, y=y, z=z,
            mode='markers+text',
            text=labels,
            textposition="top center",
            marker=dict(size=8, color='red')
        ))

        # Vẽ lưới bề mặt (mesh) mờ
        try:
            fig.add_trace(go.Mesh3d(x=x, y=y, z=z, opacity=0.3, color='cyan', alphahull=0))
        except:
            pass

        # Vẽ các cạnh nếu có thông tin apex và base_pts
        if apex and base_pts:
            # Các cạnh bên: nối đỉnh chóp với từng đỉnh đáy
            for pt in base_pts:
                if apex in pts and pt in pts:
                    fig.add_trace(go.Scatter3d(
                        x=[pts[apex][0], pts[pt][0]],
                        y=[pts[apex][1], pts[pt][1]],
                        z=[pts[apex][2], pts[pt][2]],
                        mode='lines',
                        line=dict(color='blue', width=2),
                        showlegend=False
                    ))

            # Các cạnh đáy: nối các đỉnh đáy liền kề
            n = len(base_pts)
            for i in range(n):
                p1 = base_pts[i]
                p2 = base_pts[(i + 1) % n]
                if p1 in pts and p2 in pts:
                    fig.add_trace(go.Scatter3d(
                        x=[pts[p1][0], pts[p2][0]],
                        y=[pts[p1][1], pts[p2][1]],
                        z=[pts[p1][2], pts[p2][2]],
                        mode='lines',
                        line=dict(color='blue', width=2),
                        showlegend=False
                    ))

        fig.update_layout(
            scene=dict(
                aspectmode='cube',  # tỉ lệ ba trục bằng nhau
                camera=dict(eye=dict(x=1.5, y=1.5, z=1.5))
            ),
            height=500
        )
        return json.loads(fig.to_json())