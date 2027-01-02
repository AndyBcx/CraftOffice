//! OpenRaster (`.ora`), the open layered-picture format that many free painting programs read
//! and write: a ZIP archive with `mimetype`, `stack.xml` (the layers, top first), one PNG per
//! layer in `data/`, `mergedimage.png` and a thumbnail.
//!
//! Writing stores every entry uncompressed (the PNGs are compressed already). Reading takes
//! stored and deflated entries, with limits on sizes so a damaged or hostile file only fails.

use crate::raster::{Blend, Doc, Layer};

const MIME: &[u8] = b"image/openraster";
/// The most an entry may unpack to (a 16384 × 16384 RGBA PNG is far below this compressed).
const MAX_ENTRY: usize = 512 << 20;
const MAX_ENTRIES: usize = 4096;

fn crc32(data: &[u8]) -> u32 {
    static TABLE: std::sync::OnceLock<[u32; 256]> = std::sync::OnceLock::new();
    let t = TABLE.get_or_init(|| {
        let mut t = [0u32; 256];
        for (i, v) in t.iter_mut().enumerate() {
            let mut c = i as u32;
            for _ in 0..8 {
                c = if c & 1 != 0 { 0xEDB8_8320 ^ (c >> 1) } else { c >> 1 };
            }
            *v = c;
        }
        t
    });
    let mut c = 0xFFFF_FFFFu32;
    for &b in data {
        c = t[((c ^ b as u32) & 0xFF) as usize] ^ (c >> 8);
    }
    c ^ 0xFFFF_FFFF
}

/// A ZIP archive with stored (uncompressed) entries.
struct ZipOut {
    out: Vec<u8>,
    central: Vec<u8>,
    count: u16,
}

impl ZipOut {
    fn new() -> Self {
        ZipOut { out: Vec::new(), central: Vec::new(), count: 0 }
    }

    fn add(&mut self, name: &str, data: &[u8]) -> Result<(), String> {
        let (size, offset) = (u32::try_from(data.len()).map_err(|_| "too large")?, u32::try_from(self.out.len()).map_err(|_| "too large")?);
        let crc = crc32(data);
        let n = name.as_bytes();
        let le16 = |v: &mut Vec<u8>, x: u16| v.extend_from_slice(&x.to_le_bytes());
        let le32 = |v: &mut Vec<u8>, x: u32| v.extend_from_slice(&x.to_le_bytes());
        // local file header
        let o = &mut self.out;
        le32(o, 0x0403_4b50);
        le16(o, 20); // version needed
        le16(o, 0x0800); // flags: UTF-8 names
        le16(o, 0); // stored
        le16(o, 0);
        le16(o, 0x21); // 1980-01-01
        le32(o, crc);
        le32(o, size);
        le32(o, size);
        le16(o, n.len() as u16);
        le16(o, 0);
        o.extend_from_slice(n);
        o.extend_from_slice(data);
        // central directory entry
        let c = &mut self.central;
        le32(c, 0x0201_4b50);
        le16(c, 20);
        le16(c, 20);
        le16(c, 0x0800);
        le16(c, 0);
        le16(c, 0);
        le16(c, 0x21);
        le32(c, crc);
        le32(c, size);
        le32(c, size);
        le16(c, n.len() as u16);
        le16(c, 0);
        le16(c, 0);
        le16(c, 0);
        le16(c, 0);
        le32(c, 0);
        le32(c, offset);
        c.extend_from_slice(n);
        self.count += 1;
        Ok(())
    }

    fn finish(mut self) -> Vec<u8> {
        let at = self.out.len() as u32;
        let len = self.central.len() as u32;
        self.out.extend_from_slice(&self.central);
        let o = &mut self.out;
        o.extend_from_slice(&0x0605_4b50u32.to_le_bytes());
        o.extend_from_slice(&[0, 0, 0, 0]);
        o.extend_from_slice(&self.count.to_le_bytes());
        o.extend_from_slice(&self.count.to_le_bytes());
        o.extend_from_slice(&len.to_le_bytes());
        o.extend_from_slice(&at.to_le_bytes());
        o.extend_from_slice(&[0, 0]);
        self.out
    }
}

fn composite_op(b: Blend) -> &'static str {
    match b {
        Blend::Normal => "svg:src-over",
        Blend::Multiply => "svg:multiply",
        Blend::Screen => "svg:screen",
        Blend::Overlay => "svg:overlay",
        Blend::Darken => "svg:darken",
        Blend::Lighten => "svg:lighten",
        Blend::ColorDodge => "svg:color-dodge",
        Blend::ColorBurn => "svg:color-burn",
        Blend::HardLight => "svg:hard-light",
        Blend::SoftLight => "svg:soft-light",
        Blend::Difference => "svg:difference",
        Blend::Add => "svg:plus",
    }
}

fn blend_of(op: &str) -> Blend {
    Blend::ALL.into_iter().find(|&b| composite_op(b) == op).unwrap_or(Blend::Normal)
}

fn xml_escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;").replace('"', "&quot;")
}

fn xml_unescape(s: &str) -> String {
    s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&apos;", "'").replace("&amp;", "&")
}

/// The drawing as an OpenRaster file. Layer masks are applied to the layers' transparency
/// (OpenRaster has no masks); a clipped layer is written as an ordinary layer.
pub fn export(doc: &Doc, png: impl Fn(u32, u32, &[u8]) -> Result<Vec<u8>, String>) -> Result<Vec<u8>, String> {
    let mut z = ZipOut::new();
    z.add("mimetype", MIME)?;
    let mut stack = format!("<?xml version='1.0' encoding='UTF-8'?>\n<image version=\"0.0.3\" w=\"{}\" h=\"{}\">\n <stack>\n", doc.w, doc.h);
    for (i, l) in doc.layers.iter().enumerate().rev() {
        stack.push_str(&format!(
            "  <layer name=\"{}\" src=\"data/layer{i}.png\" x=\"0\" y=\"0\" opacity=\"{:.3}\" visibility=\"{}\" composite-op=\"{}\"/>\n",
            xml_escape(&l.name),
            l.opacity.clamp(0.0, 1.0),
            if l.visible { "visible" } else { "hidden" },
            composite_op(l.blend)
        ));
    }
    stack.push_str(" </stack>\n</image>\n");
    z.add("stack.xml", stack.as_bytes())?;
    for (i, l) in doc.layers.iter().enumerate() {
        z.add(&format!("data/layer{i}.png"), &png(doc.w, doc.h, &l.baked())?)?;
    }
    let flat = doc.flatten(None);
    z.add("mergedimage.png", &png(doc.w, doc.h, &flat)?)?;
    let s = (256.0 / doc.w.max(doc.h) as f32).min(1.0);
    let (tw, th) = (((doc.w as f32 * s).round() as u32).max(1), ((doc.h as f32 * s).round() as u32).max(1));
    let img = image::RgbaImage::from_raw(doc.w, doc.h, flat).ok_or("picture")?;
    let t = image::imageops::resize(&img, tw, th, image::imageops::FilterType::Triangle);
    z.add("Thumbnails/thumbnail.png", &png(tw, th, t.as_raw())?)?;
    Ok(z.finish())
}

fn u16_at(b: &[u8], i: usize) -> Option<u16> {
    b.get(i..i.checked_add(2)?).map(|s| u16::from_le_bytes([s[0], s[1]]))
}

fn u32_at(b: &[u8], i: usize) -> Option<u32> {
    b.get(i..i.checked_add(4)?).map(|s| u32::from_le_bytes([s[0], s[1], s[2], s[3]]))
}

/// The entries of a ZIP archive: name → (method, compressed data, unpacked size).
fn entries(b: &[u8]) -> Result<Vec<(String, u16, &[u8], usize)>, String> {
    let bad = || "damaged OpenRaster file".to_string();
    // the end-of-central-directory record, searched from the end (after at most a 64 KiB comment)
    let lo = b.len().saturating_sub(22 + 65535);
    let eocd = (lo..=b.len().saturating_sub(22)).rev().find(|&i| u32_at(b, i) == Some(0x0605_4b50)).ok_or_else(bad)?;
    let count = u16_at(b, eocd.saturating_add(10)).ok_or_else(bad)? as usize;
    let mut at = u32_at(b, eocd.saturating_add(16)).ok_or_else(bad)? as usize;
    if count > MAX_ENTRIES {
        return Err(bad());
    }
    let mut out = Vec::new();
    for _ in 0..count {
        if u32_at(b, at) != Some(0x0201_4b50) {
            return Err(bad());
        }
        let method = u16_at(b, at.saturating_add(10)).ok_or_else(bad)?;
        let csize = u32_at(b, at.saturating_add(20)).ok_or_else(bad)? as usize;
        let usize_ = u32_at(b, at.saturating_add(24)).ok_or_else(bad)? as usize;
        let nlen = u16_at(b, at.saturating_add(28)).ok_or_else(bad)? as usize;
        let elen = u16_at(b, at.saturating_add(30)).ok_or_else(bad)? as usize;
        let clen = u16_at(b, at.saturating_add(32)).ok_or_else(bad)? as usize;
        let local = u32_at(b, at.saturating_add(42)).ok_or_else(bad)? as usize;
        let name = String::from_utf8_lossy(b.get(at.saturating_add(46)..at.saturating_add(46).saturating_add(nlen)).ok_or_else(bad)?).into_owned();
        at = at.saturating_add(46).saturating_add(nlen).saturating_add(elen).saturating_add(clen);
        if u32_at(b, local) != Some(0x0403_4b50) {
            return Err(bad());
        }
        let lnlen = u16_at(b, local.saturating_add(26)).ok_or_else(bad)? as usize;
        let lelen = u16_at(b, local.saturating_add(28)).ok_or_else(bad)? as usize;
        let start = local.saturating_add(30).saturating_add(lnlen).saturating_add(lelen);
        let data = b.get(start..start.checked_add(csize).ok_or_else(bad)?).ok_or_else(bad)?;
        out.push((name, method, data, usize_));
    }
    Ok(out)
}

fn unpack(method: u16, data: &[u8], size: usize) -> Result<Vec<u8>, String> {
    if size > MAX_ENTRY {
        return Err("a layer of the OpenRaster file is too large".into());
    }
    match method {
        0 => Ok(data.to_vec()),
        8 => miniz_oxide::inflate::decompress_to_vec_with_limit(data, MAX_ENTRY).map_err(|_| "damaged OpenRaster file".to_string()),
        _ => Err("the OpenRaster file uses a compression this program does not read".into()),
    }
}

/// Whether `bytes` look like an OpenRaster file (a ZIP whose first entry is its `mimetype`).
pub fn is_ora(bytes: &[u8]) -> bool {
    bytes.starts_with(b"PK\x03\x04") && bytes.get(30..38) == Some(b"mimetype") && bytes.get(38..54) == Some(MIME)
}

/// The value of `attr="…"` (or '…') in one XML tag.
fn attr(tag: &str, name: &str) -> Option<String> {
    let mut rest = tag;
    while let Some(i) = rest.find(name) {
        let before_ok = i == 0 || rest.as_bytes()[i - 1].is_ascii_whitespace();
        let after = rest[i + name.len()..].trim_start();
        if before_ok {
            if let Some(after) = after.strip_prefix('=') {
                let after = after.trim_start();
                let q = after.chars().next()?;
                if q == '"' || q == '\'' {
                    let v = &after[1..];
                    return v.find(q).map(|e| xml_unescape(&v[..e]));
                }
            }
        }
        rest = &rest[i + name.len()..];
    }
    None
}

/// Reads an OpenRaster file: its layers (nested stacks are flattened into one list, in order),
/// each placed at its position on the picture.
pub fn load(bytes: &[u8]) -> Result<Doc, String> {
    let list = entries(bytes)?;
    let get = |n: &str| list.iter().find(|e| e.0 == n);
    let (_, m, d, s) = get("stack.xml").ok_or("the OpenRaster file has no stack.xml")?;
    let xml = String::from_utf8_lossy(&unpack(*m, d, *s)?).into_owned();
    let img_tag = xml.find("<image").and_then(|i| xml[i..].find('>').map(|e| &xml[i..i + e])).ok_or("damaged OpenRaster file")?;
    let w: u32 = attr(img_tag, "w").and_then(|v| v.trim().parse().ok()).ok_or("damaged OpenRaster file")?;
    let h: u32 = attr(img_tag, "h").and_then(|v| v.trim().parse().ok()).ok_or("damaged OpenRaster file")?;
    if w == 0 || h == 0 || w > 16384 || h > 16384 {
        return Err("the picture is too large".into());
    }
    let mut layers = Vec::new();
    let mut rest = xml.as_str();
    while let Some(i) = rest.find("<layer") {
        let Some(e) = rest[i..].find('>') else { break };
        let tag = &rest[i..i + e];
        rest = &rest[i + e..];
        let Some(src) = attr(tag, "src") else { continue };
        let Some((_, m, d, s)) = get(&src) else { continue };
        if (layers.len() as u64 + 1) * w as u64 * h as u64 * 4 > 3 << 29 {
            return Err("the OpenRaster file is too large to open".into());
        }
        let png = unpack(*m, d, *s)?;
        let img = image::load_from_memory(&png).map_err(|e| e.to_string())?.to_rgba8();
        let (x0, y0): (i64, i64) = (attr(tag, "x").and_then(|v| v.trim().parse().ok()).unwrap_or(0), attr(tag, "y").and_then(|v| v.trim().parse().ok()).unwrap_or(0));
        let mut l = Layer::new(attr(tag, "name").unwrap_or_default(), w, h, [0, 0, 0, 0]);
        for (x, y, p) in img.enumerate_pixels() {
            let (dx, dy) = (x0 + x as i64, y0 + y as i64);
            if dx >= 0 && dy >= 0 && dx < w as i64 && dy < h as i64 {
                let k = ((dy as usize) * w as usize + dx as usize) * 4;
                l.px[k..k + 4].copy_from_slice(&p.0);
            }
        }
        l.opacity = attr(tag, "opacity").and_then(|v| v.trim().parse::<f32>().ok()).unwrap_or(1.0).clamp(0.0, 1.0);
        l.visible = attr(tag, "visibility").is_none_or(|v| v != "hidden");
        l.blend = attr(tag, "composite-op").map_or(Blend::Normal, |op| blend_of(&op));
        layers.push(l);
        if layers.len() > 1000 {
            return Err("the OpenRaster file has too many layers".into());
        }
    }
    if layers.is_empty() {
        return Err("the OpenRaster file has no layers".into());
    }
    // stack.xml lists the top layer first
    layers.reverse();
    let active = layers.len() - 1;
    Ok(Doc { w, h, layers, active })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn png(w: u32, h: u32, rgba: &[u8]) -> Result<Vec<u8>, String> {
        let mut out = Vec::new();
        image::ImageEncoder::write_image(image::codecs::png::PngEncoder::new(&mut out), rgba, w, h, image::ExtendedColorType::Rgba8).map_err(|e| e.to_string())?;
        Ok(out)
    }

    #[test]
    fn a_drawing_round_trips_through_openraster() {
        let mut d = Doc::new(9, 7, Some([255, 255, 255, 255]), "Background", "Ink & <lines>");
        d.layers[1].px[(8 * 4)..(8 * 4 + 4)].copy_from_slice(&[10, 20, 30, 200]);
        d.layers[1].opacity = 0.5;
        d.layers[1].blend = Blend::Multiply;
        d.layers[0].visible = false;
        let bytes = export(&d, png).unwrap();
        assert!(is_ora(&bytes));
        let back = load(&bytes).unwrap();
        assert_eq!((back.w, back.h, back.layers.len()), (9, 7, 2));
        assert_eq!(back.layers[1].name, "Ink & <lines>");
        assert_eq!(back.layers[1].blend, Blend::Multiply);
        assert!((back.layers[1].opacity - 0.5).abs() < 1e-3);
        assert!(!back.layers[0].visible && back.layers[1].visible);
        assert_eq!(back.layers[1].px, d.layers[1].px);
        assert_eq!(back.layers[0].px, d.layers[0].px);
    }

    #[test]
    fn damaged_openraster_files_fail_without_panicking() {
        let d = Doc::new(4, 4, None, "a", "b");
        let good = export(&d, png).unwrap();
        for cut in [0, 10, 40, good.len() / 2, good.len() - 30, good.len() - 1] {
            assert!(load(&good[..cut]).is_err(), "cut at {cut}");
        }
        let mut flipped = good.clone();
        for i in (0..flipped.len()).step_by(7) {
            flipped[i] ^= 0x5A;
        }
        let _ = load(&flipped);
        assert!(load(b"PK\x03\x04").is_err());
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
    }
}
