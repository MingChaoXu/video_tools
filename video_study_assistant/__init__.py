"""Video study assistant package."""

__all__ = ["VideoStudyPipeline"]


def __getattr__(name: str):
    if name == "VideoStudyPipeline":
        from .pipeline import VideoStudyPipeline

        return VideoStudyPipeline
    raise AttributeError(name)
