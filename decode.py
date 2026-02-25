import sys

SIZE_PREFIX = 'Code'
DURATIONS_PREFIX = 'uint16_t'

SHORT_MAX = 800   # anything <= 800µs is "short"
LONG_MIN  = 1400  # anything >= 1400µs is "long"

def parse_captures(raw_data):
    captures = []
    obj = {}
    for i, line in enumerate(raw_data):
        if line.startswith(SIZE_PREFIX):
            part = line.split(':')[1]
            begin = part.index('(') + 1
            end = part.index(')')
            str_ = part[begin:end]
            size = int(str_.split(' ')[0])

        elif line.startswith(DURATIONS_PREFIX):
            part = line.split('=')[1]
            begin = part.index('{') + 1
            end = part.index('}')
            str_ = part[begin:end]
            durations = [int(s) for s in str_.split(',')]

            if size:
                captures.append({'size': size, 'durations': durations})
                size = None
                durations = None
            else:
                err = f'Prefix {DURATIONS_PREFIX} without prior prefix {SIZE_PREFIX}. Possible parse mismatch.'
                raise Exception(err)

    return captures

def split_frames(durations, gap_threshold=6000):
    """
    Splitting a capture into frames
    [ header_mark, header_space, m1, s1,  m2, s2, ...,  GAP,
    header2_mark, header2_space, m1', s1', ... ]
    """
    frames = []
    current = []
    for duration in durations:
        if duration > gap_threshold and current:
            frames.append(current)
            current = []
        else:
            current.append(duration)
    if current:
        frames.append(current)

    return frames

def frame_to_bits(frame, short_max=SHORT_MAX, long_min=LONG_MIN):
    """
    frame: list[int] = [header_mark, header_space, m1, s1, ..., mN, sN]
    Return: list[int] bits = [0,1,0,...]
    """
    if len(frame) < 4:
        return []

    # Skip the header mark+space
    data = frame[2:]

    bits = []
    # Step through in pairs: mark, space
    for i in range(0, len(data) - 1, 2):
        mark = data[i]
        space = data[i + 1]

        # Optional sanity check on mark around 500–700µs
        # if not (200 <= mark <= 1000):
        #     continue

        if space <= short_max:
            bits.append(0)
        elif space >= long_min:
            bits.append(1)
        else:
            # ambiguous; you can choose to skip or classify by nearest
            # For now, classify by nearest:
            if abs(space - 600) < abs(space - 1650):
                bits.append(0)
            else:
                bits.append(1)
    return bits

def capture_to_bitframes(obj):
    """obj from your normalize(): {'size': 148, 'timings': [...]}"""
    frames = split_frames(obj['durations'])
    bitframes = [frame_to_bits(f) for f in frames]
    return bitframes

def bits_to_bytes(bits):
    out = []
    for i in range(0, len(bits), 8):
        chunk = bits[i:i+8]
        if len(chunk) < 8:
            break
        val = 0
        for b in chunk:
            val = (val << 1) | b  # MSB-first
        out.append(val)
    return out

with open(sys.argv[1], 'r') as file:
    raw_data = file.readlines()

captures = parse_captures(raw_data)

idx_max = len(str(len(captures)))
for idx, capture in enumerate(captures, start=1):

    frames = capture_to_bitframes(capture)

    for bits in frames:
        bs = bits_to_bytes(bits)
        idx_str = f'{" " * (idx_max - len(str(idx)))}{idx}'
        print(f"capture {idx_str}:", ' '.join(f'{b:02X}' for b in bs))
