# PCA marker scale in the released slide 16

In **src/genera_grafici.py::pca**, the two layers share the fixed projected coordinates. The background discs use **s = 0.019 × apps** in nominal points squared with a fixed circular glyph and no outline. No logarithm, square root, size clipping, or minimum disc size is applied. The marker radius scales with the square root of frequency by geometry. The top dots in the selected dual mode use **s = 6.6** and the separately drawn centre marks use a fixed **s = 132** and distinguishing shapes. Thus visual prominence in the composite cannot be converted into a frequency by measuring any arbitrary overlaid point. Axis clipping and occlusion are display effects independent of the size formula.

The displayed area legend uses groups of 1,000, 10,000 and 60,000 apps. The foreground dots mark distinct profiles and use a separate fixed size.

There are 1,939 distinct profiles representing 146,070 apps. An all-zero vector is a single profile shared by 63,230 apps. Large discs are drawn before small ones and coordinate jitter is absent. Centroids are the learned centres subsequently projected through the fixed two-axis linear transform. PC1 and PC2 account for 41.2% and 19.2% of recorded variance. These dimensions present a compact view, while the actual partition uses all 15 binary features.
