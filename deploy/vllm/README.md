# vLLM on DGX Spark

## Current installation state

The pinned official vLLM OpenAI image has been pulled and validated on `spark-033c` (Linux `aarch64`, NVIDIA GB10):

- Image: `vllm/vllm-openai@sha256:9007d5ec6d68eaa46ce396b0c69fa260e970a7ac16be78e89d74c07ebba42fea`
- vLLM: `0.36.0`
- PyTorch: `2.14.0+cu132`
- `torch.cuda.is_available()`: `True`
- GPU detected in container: `NVIDIA GB10`

The digest identifies the Linux ARM64 image manifest. The image was tested with an ephemeral container; no vLLM API server or persistent container is running. No model was downloaded or selected.

## Repeat the no-model image/GPU smoke test

Run on the DGX Spark host:

```bash
IMAGE='vllm/vllm-openai@sha256:9007d5ec6d68eaa46ce396b0c69fa260e970a7ac16be78e89d74c07ebba42fea'

docker pull "$IMAGE"

docker run --rm --gpus all --entrypoint python3 "$IMAGE" -c \
'import torch, vllm; print("vLLM:", vllm.__version__); print("PyTorch:", torch.__version__); print("CUDA available:", torch.cuda.is_available()); print("GPU:", torch.cuda.get_device_name(0) if torch.cuda.is_available() else "unavailable")'
```

This verifies the pinned image, Python package import, and container GPU access only. It does not test model loading, inference, API readiness, or performance.

## Operational boundaries

- Do not start the OpenAI-compatible server until a model and its runtime settings are selected.
- Do not add Hugging Face tokens or other credentials to the repository.
- Do not publish a host port or expose the vLLM API to the network as part of this model-free installation stage.
- Keep this digest pinned until a deliberate, validated upgrade is made.

## Next phase

After Onur selects a model, add a production-oriented service definition and validate model loading, API health, inference, resource limits, persistence/cache paths, and the backend-to-vLLM network contract. Keep vLLM and the backend as separately testable services; do not assume that image/GPU smoke-test success proves serving readiness.
