import numpy as np
import pytest
from app.config import Settings
from app.services import classifier

PIXELS = np.full((300, 400, 3), 120, np.uint8)


def _settings(path) -> Settings:
    return Settings(_env_file=None, jwt_secret="x" * 32, cnn_weights=path)


def test_missing_weights_mean_unavailable_not_an_error(tmp_path):
    result = classifier.classify(PIXELS, _settings(tmp_path / "none.pt"))
    assert result == classifier.UNAVAILABLE
    assert result.score is None


def test_weights_file_follows_the_chosen_network(monkeypatch):
    monkeypatch.delenv("CNN_WEIGHTS")
    settings = Settings(_env_file=None, jwt_secret="x" * 32, cnn_arch="resnet50")
    assert settings.cnn_weights_path.name == "resnet50.pt"


def test_score_is_the_counterfeit_class_and_preprocessing_is_right(tmp_path, monkeypatch):
    torch = pytest.importorskip("torch")
    path = tmp_path / "cnn.pt"
    path.write_bytes(b"weights")
    seen = {}

    def model(batch):
        seen["shape"], seen["mean"] = tuple(batch.shape), batch.mean(dim=(2, 3))[0]
        return torch.tensor([[2.0, 0.0]])  # counterfeit is listed first here

    saved = {
        "arch": "efficientnet_b0",
        "classes": ["counterfeit", "authentic"],
        "image_size": 224,
        "version": "test-1",
    }
    monkeypatch.setattr(classifier, "_load", lambda _path: (model, saved))
    result = classifier.classify(PIXELS, _settings(path))
    assert result.score == pytest.approx(0.8808, abs=1e-4)
    assert (result.arch, result.version) == ("efficientnet_b0", "test-1")
    assert seen["shape"] == (1, 3, 224, 224)
    assert seen["mean"][0].item() == pytest.approx((120 / 255 - 0.485) / 0.229, abs=1e-4)


def test_a_file_with_code_inside_is_refused(tmp_path):
    torch = pytest.importorskip("torch")

    class Attack:
        def __reduce__(self):
            return print, ("this must never run",)

    path = tmp_path / "bad.pt"
    torch.save({"state_dict": Attack()}, path)
    with pytest.raises(Exception, match=r"[Ww]eights"):
        classifier.classify(PIXELS, _settings(path))
