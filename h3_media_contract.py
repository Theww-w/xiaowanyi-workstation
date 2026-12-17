"""Validate actual H3 reference ordinals before a paid submission."""
import re
def validate_picture_tags(text,count):
    refs=sorted({int(x) for x in re.findall(r'(?:Picture|图片)\s*(\d+)',text,re.I)})
    bad=[n for n in refs if n<1 or n>count]
    if bad:
        raise ValueError('图片编号不匹配：本次实际仅上传'+str(count)+'张图，但提示词引用了'+', '.join('Picture '+str(n) for n in bad)+'；未上传图片的食材请用文字描述，不得编造编号。')
    return refs
