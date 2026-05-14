"""
One-time script: Export VietOCR vgg_seq2seq model to 3 ONNX files.
Works on CPU — no GPU needed.

Usage:
    tmp_export_venv\Scripts\python scripts\export_vietocr_onnx.py
"""

import os
import torch
from vietocr.tool.config import Cfg
from vietocr.tool.predictor import Predictor

os.makedirs('./models/vietocr', exist_ok=True)

print("Loading VietOCR vgg_seq2seq...")
config = Cfg.load_config_from_name('vgg_seq2seq')
config['cnn']['pretrained'] = False
config['device'] = 'cpu'

# Download weights if not cached
predictor = Predictor(config)
model = predictor.model
model.eval()

print("Exporting CNN...")
dummy_img = torch.rand(1, 3, 32, 475)
with torch.no_grad():
    src = model.cnn(dummy_img)
    torch.onnx.export(
        model.cnn, dummy_img, './models/vietocr/cnn.onnx',
        export_params=True, opset_version=12, do_constant_folding=True,
        input_names=['img'], output_names=['output'],
        dynamic_axes={'img': {3: 'width'}, 'output': {0: 'seq_len'}},
    )

print("Exporting Encoder...")
with torch.no_grad():
    encoder_outputs, hidden = model.transformer.encoder(src)
    torch.onnx.export(
        model.transformer.encoder, src, './models/vietocr/encoder.onnx',
        export_params=True, opset_version=11, do_constant_folding=True,
        input_names=['src'], output_names=['encoder_outputs', 'hidden'],
        dynamic_axes={'src': {0: 'seq_len'}, 'encoder_outputs': {0: 'seq_len'}},
    )

print("Exporting Decoder...")
device = dummy_img.device
tgt = torch.LongTensor([[1]])  # SOS token
with torch.no_grad():
    torch.onnx.export(
        model.transformer.decoder,
        (tgt[0], hidden, encoder_outputs),
        './models/vietocr/decoder.onnx',
        export_params=True, opset_version=11, do_constant_folding=True,
        input_names=['tgt', 'hidden', 'encoder_outputs'],
        output_names=['output', 'hidden_out', 'last'],
        dynamic_axes={
            'encoder_outputs': {0: 'seq_len'},
            'last': {0: 'seq_len'},
        },
    )

print("\nExported to models/vietocr/:")
print("  - cnn.onnx")
print("  - encoder.onnx")
print("  - decoder.onnx")
print("\nThese use the official vgg_seq2seq weights — same as your old pipeline.")
print("You can now delete tmp_export_venv.")
