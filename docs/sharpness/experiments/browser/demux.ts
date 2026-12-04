/**
 * Minimal MP4/MOV demuxer for WebCodecs: the first video track's samples
 * (byte range, timestamps, keyframe flag) and its decoder configuration.
 *
 * This is the part `src/lib/mp4.ts` would need to grow to feed a
 * `VideoDecoder`: stsd (avcC / hvcC), stsz, stsc, stco / co64, stss, on top of
 * the stts / ctts / elst it already reads. Edit lists are ignored here; the
 * benchmark only needs decode order and sizes.
 */

export interface Sample {
  readonly offset: number;
  readonly size: number;
  /** Decode and presentation time in track ticks. */
  readonly dts: number;
  readonly cts: number;
  readonly key: boolean;
}

export interface VideoTrack {
  readonly codec: string;
  readonly description: Uint8Array;
  readonly width: number;
  readonly height: number;
  readonly timescale: number;
  readonly samples: readonly Sample[];
}

interface Box {
  readonly type: string;
  readonly start: number;
  readonly end: number;
}

function fourcc(v: DataView, at: number): string {
  return String.fromCharCode(v.getUint8(at), v.getUint8(at + 1), v.getUint8(at + 2), v.getUint8(at + 3));
}

function boxes(v: DataView, start: number, end: number): Box[] {
  const out: Box[] = [];
  let at = start;
  while (at + 8 <= end) {
    let size = v.getUint32(at);
    const type = fourcc(v, at + 4);
    let header = 8;
    if (size === 1) {
      size = Number(v.getBigUint64(at + 8));
      header = 16;
    } else if (size === 0) {
      size = end - at;
    }
    if (size < header || at + size > end) break;
    out.push({ type, start: at + header, end: at + size });
    at += size;
  }
  return out;
}

const find = (v: DataView, parent: Box, type: string): Box | undefined =>
  boxes(v, parent.start, parent.end).find((b) => b.type === type);

const hex = (n: number): string => n.toString(16).padStart(2, '0');

/** RFC 6381 codec string from an avcC record. */
function avcCodec(c: Uint8Array): string {
  return `avc1.${hex(c[1]!)}${hex(c[2]!)}${hex(c[3]!)}`;
}

/** RFC 6381 / ISO 14496-15 Annex E codec string from an hvcC record. */
function hevcCodec(c: Uint8Array, entry: string): string {
  const space = ['', 'A', 'B', 'C'][c[1]! >> 6]!;
  const tier = (c[1]! >> 5) & 1 ? 'H' : 'L';
  const profile = c[1]! & 0x1f;
  let compat = ((c[2]! << 24) | (c[3]! << 16) | (c[4]! << 8) | c[5]!) >>> 0;
  let reversed = 0;
  for (let i = 0; i < 32; i += 1) {
    reversed = (reversed << 1) | (compat & 1);
    compat >>>= 1;
  }
  const level = c[12]!;
  const constraints = [c[6]!, c[7]!, c[8]!, c[9]!, c[10]!, c[11]!];
  while (constraints.length > 0 && constraints[constraints.length - 1] === 0) constraints.pop();
  const tail = constraints.map((b) => `.${b.toString(16)}`).join('');
  return `${entry}.${space}${profile}.${(reversed >>> 0).toString(16)}.${tier}${level}${tail}`;
}

export function demux(buffer: ArrayBuffer): VideoTrack {
  const v = new DataView(buffer);
  const top = boxes(v, 0, buffer.byteLength);
  const moov = top.find((b) => b.type === 'moov');
  if (!moov) throw new Error('no moov');
  for (const trak of boxes(v, moov.start, moov.end)) {
    if (trak.type !== 'trak') continue;
    const mdia = find(v, trak, 'mdia')!;
    const hdlr = find(v, mdia, 'hdlr')!;
    if (fourcc(v, hdlr.start + 8) !== 'vide') continue;
    const mdhd = find(v, mdia, 'mdhd')!;
    const timescale = v.getUint32(mdhd.start + (v.getUint8(mdhd.start) === 1 ? 20 : 12));
    const stbl = find(v, find(v, mdia, 'minf')!, 'stbl')!;

    // stsd: one sample entry; its config box follows the 78-byte visual header.
    const stsd = find(v, stbl, 'stsd')!;
    const entry = boxes(v, stsd.start + 8, stsd.end)[0]!;
    const entryType = fourcc(v, entry.start - 4);
    const width = v.getUint16(entry.start + 24);
    const height = v.getUint16(entry.start + 26);
    const configs = boxes(v, entry.start + 78, entry.end);
    const avcC = configs.find((b) => b.type === 'avcC');
    const hvcC = configs.find((b) => b.type === 'hvcC');
    const cfg = avcC ?? hvcC;
    if (!cfg) throw new Error(`no decoder config in ${entryType}`);
    const description = new Uint8Array(buffer.slice(cfg.start, cfg.end));
    const codec = avcC ? avcCodec(description) : hevcCodec(description, entryType);

    const stsz = find(v, stbl, 'stsz')!;
    const fixed = v.getUint32(stsz.start + 4);
    const count = v.getUint32(stsz.start + 8);
    const sizes = Array.from({ length: count }, (_, i) => fixed || v.getUint32(stsz.start + 12 + i * 4));

    const stco = find(v, stbl, 'stco');
    const co64 = find(v, stbl, 'co64');
    const chunkBox = (stco ?? co64)!;
    const chunks = v.getUint32(chunkBox.start + 4);
    const chunkOffsets = Array.from({ length: chunks }, (_, i) =>
      stco ? v.getUint32(chunkBox.start + 8 + i * 4) : Number(v.getBigUint64(chunkBox.start + 8 + i * 8)),
    );

    const stsc = find(v, stbl, 'stsc')!;
    const runs = Array.from({ length: v.getUint32(stsc.start + 4) }, (_, i) => ({
      first: v.getUint32(stsc.start + 8 + i * 12) - 1,
      perChunk: v.getUint32(stsc.start + 12 + i * 12),
    }));

    const stss = find(v, stbl, 'stss');
    const keys = stss
      ? new Set(Array.from({ length: v.getUint32(stss.start + 4) }, (_, i) => v.getUint32(stss.start + 8 + i * 4) - 1))
      : null;

    const stts = find(v, stbl, 'stts')!;
    const deltas: number[] = [];
    for (let i = 0, n = v.getUint32(stts.start + 4); i < n; i += 1) {
      const c = v.getUint32(stts.start + 8 + i * 8);
      const d = v.getUint32(stts.start + 12 + i * 8);
      for (let k = 0; k < c; k += 1) deltas.push(d);
    }
    const ctts = find(v, stbl, 'ctts');
    const offsets: number[] = [];
    if (ctts) {
      for (let i = 0, n = v.getUint32(ctts.start + 4); i < n; i += 1) {
        const c = v.getUint32(ctts.start + 8 + i * 8);
        const o = v.getInt32(ctts.start + 12 + i * 8);
        for (let k = 0; k < c; k += 1) offsets.push(o);
      }
    }

    const samples: Sample[] = [];
    let sample = 0;
    let dts = 0;
    for (let chunk = 0; chunk < chunks; chunk += 1) {
      let run = 0;
      while (run + 1 < runs.length && runs[run + 1]!.first <= chunk) run += 1;
      let at = chunkOffsets[chunk]!;
      for (let k = 0; k < runs[run]!.perChunk && sample < count; k += 1) {
        const size = sizes[sample]!;
        samples.push({ offset: at, size, dts, cts: dts + (offsets[sample] ?? 0), key: keys ? keys.has(sample) : true });
        at += size;
        dts += deltas[sample] ?? 0;
        sample += 1;
      }
    }
    return { codec, description, width, height, timescale, samples };
  }
  throw new Error('no video track');
}
