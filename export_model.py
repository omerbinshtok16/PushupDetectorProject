from ultralytics import YOLO
model = YOLO('pushup_model_ver1.pt')
model.export(format='onnx')
print("Done! Check for pushup_model_ver1.onnx")