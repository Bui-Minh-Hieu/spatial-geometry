from pydantic import BaseModel, Field, field_validator
from typing import List, Dict, Optional, Any
from typing import Literal


class Goal(BaseModel):
    # 5 Hành động cốt lõi của bài toán
    action: Literal["volume", "distance", "angle"] = Field(
        description="Loại bài toán"
    )

    # DANH SÁCH CHUẨN MỰC (Tuyệt đối không thêm rác)
    target: Literal[
        "shape",  # Thể tích hình
        "point_to_point",  # Khoảng cách: Điểm - Điểm
        "point_to_line",  # Khoảng cách: Điểm - Đường thẳng
        "point_to_plane",  # Khoảng cách: Điểm - Mặt phẳng
        "line_to_line",  # Khoảng cách: Đường - Đường (Chéo nhau)
        "line_to_plane",  # Khoảng cách: Đường - Mặt phẳng
        "plane_to_plane",  # Khoảng cách: Mặt - Mặt
        "lines_angle",  # Góc: Đường - Đường
        "line_plane_angle",  # Góc: Đường - Mặt
        "planes_angle"  # Góc: Mặt - Mặt
    ] = Field(description="Đối tượng cụ thể")

    # Tham số linh động
    params: Dict[str, Any] = Field(
        default_factory=dict,
        description="Ví dụ: {'point': 'A', 'plane': ['S', 'B', 'C']}"
    )


class ProblemSchema(BaseModel):
    shape_type: Literal[
        "square_pyramid",
        "regular_square_pyramid",
        "rectangular_pyramid",
        "triangular_pyramid",
        "regular_triangular_pyramid",
        "tetrahedron",
        "regular_tetrahedron",
    ] = Field(description="Loại hình chóp")

    vertices: List[str] = Field(default_factory=list, description="Tất cả các đỉnh")
    # FIX: Optional để tránh crash khi AI quên trả về apex/base_pts
    apex: Optional[str] = Field(default=None, description="Đỉnh chóp")
    base_pts: Optional[List[str]] = Field(default_factory=list, description="Các đỉnh mặt đáy")

    lengths: Dict[str, str] = Field(default_factory=dict)
    angles: Dict[str, str] = Field(default_factory=dict)
    perpendiculars: List[str] = Field(default_factory=list)
    special_points: Dict[str, Any] = {}
    given_values: Dict[str, str] = Field(default_factory=dict,
                    description="Các giá trị số cụ thể như thể tích, diện tích, ví dụ: {'V_S.ABCD': '8'}")

    @field_validator('special_points', mode='before')
    @classmethod
    def fix_empty_list_to_dict(cls, value):
        # Nếu LLM trả về list rỗng [], tự động ép thành dict rỗng {}
        if isinstance(value, list) and len(value) == 0:
            return {}
        return value

    projections: List[str] = Field(default_factory=list)

    goal: Goal