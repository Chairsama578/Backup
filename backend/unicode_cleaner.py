def sanitize_unicode(obj):
    """
    Loại bỏ triệt để các ký tự surrogate (U+D800 - U+DFFF) bằng cách quét dải tần.
    Đây là cách an toàn nhất để tránh lỗi mã hóa UTF-8 trên Windows.
    Hàm này không phụ thuộc vào bất kỳ thư viện bên ngoài nào.
    """
    if isinstance(obj, str):
        # Quét từng ký tự, chỉ giữ lại các ký tự không thuộc dải surrogate
        # surrogate characters (U+D800 - U+DFFF) không thể được encode sang UTF-8.
        return "".join(c for c in obj if not (0xD800 <= ord(c) <= 0xDFFF))
    if isinstance(obj, list):
        return [sanitize_unicode(i) for i in obj]
    if isinstance(obj, tuple):
        return tuple(sanitize_unicode(i) for i in obj)
    if isinstance(obj, dict):
        return {k: sanitize_unicode(v) for k, v in obj.items()}
    return obj
