"""Build independent paper, the edition assets and editable distressed glyph masks."""
import json
import math
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT=""
def shape_bitmap(char,name,index,w,h):
    font=ImageFont.truetype(FONT+name,370,index=index)
    page=Image.new('L',(610,580))
    ImageDraw.Draw(page).text((55,26),char,fill=255,font=font)
    bounds=page.getbbox()
    if not bounds:
        return np.zeros((h*3,w*3),np.float32)
    mask=page.crop(bounds).resize((w*3,h*3),Image.Resampling.LANCZOS)
    return np.asarray(mask,dtype=np.float32)/255


def mask_from_spec(char,typeface,box,adjustment,seed):
    x,y,w,h=box
    name,index=typeface
    high=shape_bitmap(char,name,index,w,h)
    mask=np.zeros((3*(h+12),3*(w+12)),np.float32)
    mask[18:18+h*3,18:18+w*3]=high
    random=np.random.default_rng(seed)
    hh,ww=mask.shape
    yy,xx=np.mgrid[:hh,:ww].astype(np.float32)
    coarse=(math.ceil(ww/11),math.ceil(hh/11))
    shift=[cv.resize(random.normal(0,1.3,coarse[::-1]).astype(np.float32),(ww,hh),
                     interpolation=cv.INTER_CUBIC) for _ in range(2)]
    for i,delta in enumerate(adjustment):
        shift[i]+=cv.resize(np.asarray(delta,dtype=np.float32)*3,(ww,hh),interpolation=cv.INTER_CUBIC)
    mask=cv.remap(mask,xx+shift[0],yy+shift[1],cv.INTER_CUBIC,borderMode=cv.BORDER_CONSTANT)
    # Rolling press strength adds rounded ink spread. Independent pits roughen edge and fill.
    rounded=cv.getStructuringElement(cv.MORPH_ELLIPSE,(3,3))
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,rounded)
    mask=cv.GaussianBlur(mask,(0,0),1.84)
    fibers=cv.resize(random.uniform(0,1,coarse[::-1]).astype(np.float32),(ww,hh),interpolation=cv.INTER_CUBIC)
    fine=random.uniform(.90,1.03,(hh,ww)).astype(np.float32)
    erosion=np.clip((fibers-.58)*1.74,0,.87)*np.clip(1-mask+.15,.12,1)
    mask=np.clip(mask*(1-erosion)*fine,0,1)
    return (x-6,y-6,cv.resize(mask,(w+12,h+12),interpolation=cv.INTER_AREA))


