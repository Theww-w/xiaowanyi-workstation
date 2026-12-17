"""Load the pinned H3 API writing reference, failing closed on a changed file."""
import hashlib
import json
from pathlib import Path

def load_reference():
    folder=Path(__file__).parent/'固定基线'/'H3_API最新参考'
    manifest=json.loads((folder/'固定版本.json').read_text('utf-8'))
    text=(folder/'提示词参考.txt').read_text('utf-8')
    digest=hashlib.sha256(text.encode('utf-8')).hexdigest()
    if digest!=manifest['SHA256']:
        raise ValueError('H3 API固定提示词参考校验失败，请确认修改后重新固定；未调用API。')
    return text,{'版本':manifest['版本'],'SHA256':digest,'用途':'DeepSeek API策划及纠错参考，不是固定台词直出'}
