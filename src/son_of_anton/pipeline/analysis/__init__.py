"""Looking at a clip: a parking specialist on stills, then a scene describer on the video."""

from son_of_anton.pipeline.analysis.models import Analysis, ParkingAssessment, SceneAnalysis
from son_of_anton.pipeline.analysis.run import analyse

__all__ = ["Analysis", "ParkingAssessment", "SceneAnalysis", "analyse"]
