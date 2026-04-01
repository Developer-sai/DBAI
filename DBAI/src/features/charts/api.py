"""Chart generation API endpoints."""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from .service import CHART_TYPES, generate_chart

logger = logging.getLogger("dbai.charts")

router = APIRouter(prefix="/charts", tags=["charts"])


class ChartDataPoint(BaseModel):
    label: str
    value: Optional[float] = None
    x: Optional[float] = None
    y: Optional[float] = None

    def model_post_init(self, __context: Any) -> None:
        if self.y is not None and self.value is None:
            self.value = self.y


class ChartConfig(BaseModel):
    title: Optional[str] = None
    x_label: Optional[str] = None
    y_label: Optional[str] = None
    colors: Optional[List[str]] = None
    width: Optional[int] = 10
    height: Optional[int] = 6


class ChartRequest(BaseModel):
    type: str
    data: List[ChartDataPoint]
    config: Optional[ChartConfig] = None

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in CHART_TYPES:
            raise ValueError(f"Unsupported chart type '{v}'. Choose from: {', '.join(sorted(CHART_TYPES))}")
        return v

    @field_validator("data")
    @classmethod
    def validate_data(cls, v: List[ChartDataPoint]) -> List[ChartDataPoint]:
        if not v:
            raise ValueError("data must contain at least one data point")
        if len(v) > 500:
            raise ValueError("data cannot exceed 500 points per chart")
        return v


class ChartResponse(BaseModel):
    chart_type: str
    json_data: Dict[str, Any]
    image_base64: str


@router.post("/generate", response_model=ChartResponse)
async def generate_chart_endpoint(req: ChartRequest):
    """
    Generate a chart from provided data.

    Returns both structured JSON data (for frontend Recharts/ChartJS rendering)
    and a base64-encoded PNG image.

    Supported types: bar, line, pie, area, donut, scatter
    """
    try:
        data_dicts = [p.model_dump() for p in req.data]
        config_dict = req.config.model_dump(exclude_none=True) if req.config else {}
        result = generate_chart(req.type, data_dicts, config_dict)
        return ChartResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ImportError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Chart generation error: {e}")
        raise HTTPException(status_code=500, detail=f"Chart generation failed: {str(e)}")


@router.get("/types")
async def list_chart_types():
    """List all supported chart types."""
    return {"chart_types": sorted(CHART_TYPES)}
