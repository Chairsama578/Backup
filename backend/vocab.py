"""VietOCR vocabulary — maps token IDs to Vietnamese characters."""

VOCAB_CHARS = (
    'aAàÀảẢãÃáÁạẠăĂằẰẳẲẵẴắẮặẶâÂầẦẩẨẫẪấẤậẬ'
    'bBcCdDđĐ'
    'eEèÈẻẺẽẼéÉẹẸêÊềỀểỂễỄếẾệỆ'
    'fFgGhH'
    'iIìÌỉỈĩĨíÍịỊ'
    'jJkKlLmMnN'
    'oOòÒỏỎõÕóÓọỌôÔồỒổỔỗỖốỐộỘơƠờỜởỞỡỠớỚợỢ'
    'pPqQrRsStT'
    'uUùÙủỦũŨúÚụỤưƯừỪửỬữỮứỨựỰ'
    'vVwWxX'
    'yYỳỲỷỶỹỸýÝỵỴ'
    'zZ'
    '0123456789'
    '!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~ '
)

PAD = 0
SOS = 1
EOS = 2

_i2c = {i + 4: c for i, c in enumerate(VOCAB_CHARS)}
_i2c[0] = ''
_i2c[1] = ''
_i2c[2] = ''
_i2c[3] = ''


def decode(ids):
    first = 1 if SOS in ids else 0
    last = ids.index(EOS) if EOS in ids else None
    return ''.join(_i2c.get(i, '') for i in ids[first:last])


def batch_decode(arr):
    return [decode(ids) for ids in arr]
