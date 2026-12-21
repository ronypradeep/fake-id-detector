# quick throwaway script to make a fake-ish sample for testing
import cv2, numpy as np

img = np.full((500, 800, 3), 240, dtype=np.uint8)
cv2.rectangle(img, (10,10), (790,490), (30,30,30), 3)
cv2.putText(img, "SAMPLE UNIVERSITY ID", (120,80), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (20,20,120), 2)
cv2.putText(img, "NAME: JOHN DOE", (60,160), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 2)
cv2.putText(img, "ID: SU12345678", (60,220), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 2)
cv2.putText(img, "DOB: 15/08/2001", (60,280), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 2)
cv2.putText(img, "VALID: 31/12/2026", (60,340), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 2)
cv2.imwrite("sample_id.jpg", img)
print("made sample_id.jpg")