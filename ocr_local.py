"""Optional local OCR for image-only pages. Results always enter as drafts."""
def recognize(data,page):
    try:
        import pymupdf as pdf
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        raise ValueError('Cần cài thư viện OCR tùy chọn để đọc PDF scan.')
    global _model
    if '_model' not in globals():_model=RapidOCR()
    with pdf.open(stream=data,filetype='pdf') as doc:
        p=doc[page-1]
        scale=min(2.0,1750/max(p.rect.width,p.rect.height,1))
        pm=p.get_pixmap(matrix=pdf.Matrix(scale,scale),colorspace=pdf.csRGB,alpha=False)
        raster=np.frombuffer(pm.samples,dtype=np.uint8).reshape(pm.height,pm.width,3)
        result,_=_model(raster[:,:,::-1].copy())
        text='\n'.join(str(x[1]) for x in (result or []) if x[2]>.5)
        return text
