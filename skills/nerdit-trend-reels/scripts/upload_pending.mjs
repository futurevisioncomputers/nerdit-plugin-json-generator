/**
 * Uploads a verified Trend Reel MP4 + cover PNG as a PENDING ("Waiting for approval")
 * post to BOTH Brand Studio (fv-brand-studio) and NERDIT Admin (future-vision-skill-learning).
 *
 * Reads a JSON payload path via argv[2]. Never approves or schedules automatically.
 */
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, resolve } from 'node:path';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);

function loadFirebaseAdmin() {
  const candidates = [
    process.env.FIREBASE_ADMIN_MODULE,
    resolve(HERE, '..', '..', '..', '..', 'brand-studio-app', 'node_modules', 'firebase-admin'),
    resolve(HERE, '..', '..', '..', '..', 'nerdit', 'functions', 'node_modules', 'firebase-admin'),
    'D:/siddharth/nerdit-backup/nerdit-mainAndPlugin/nerdit-mainAndPlugin/brand-studio-app/node_modules/firebase-admin',
    'D:/siddharth/nerdit-backup/nerdit-mainAndPlugin/nerdit-mainAndPlugin/nerdit/functions/node_modules/firebase-admin',
    'firebase-admin',
  ].filter(Boolean);
  for (const modPath of candidates) {
    try {
      return require(modPath);
    } catch {
      // try next candidate
    }
  }
  throw new Error('Could not resolve firebase-admin module. Set FIREBASE_ADMIN_MODULE env var.');
}

async function uploadPublicFile(bucket, localPath, remotePath, contentType) {
  const token = randomUUID();
  const buf = readFileSync(localPath);
  const file = bucket.file(remotePath);
  await file.save(buf, {
    metadata: {
      contentType,
      cacheControl: 'public, max-age=3600',
      metadata: { firebaseStorageDownloadTokens: token },
    },
  });
  const encoded = encodeURIComponent(remotePath);
  return `https://firebasestorage.googleapis.com/v0/b/${bucket.name}/o/${encoded}?alt=media&token=${token}`;
}

async function main() {
  const payloadPath = process.argv[2];
  if (!payloadPath || !existsSync(payloadPath)) {
    throw new Error('Usage: node upload_pending_firebase.mjs <payload.json>');
  }
  const payload = JSON.parse(readFileSync(payloadPath, 'utf8'));
  const admin = loadFirebaseAdmin();
  const nowIso = new Date().toISOString();
  const postId = String(payload.postId);

  const targets = payload.targets || ['brand_studio', 'nerdit_admin'];
  const out = { ok: true, postId };

  if (targets.includes('brand_studio')) {
    const bsApp = admin.initializeApp(
      { projectId: 'fv-brand-studio', storageBucket: 'fv-brand-studio.firebasestorage.app' },
      'bs-upload',
    );
    const bsDb = bsApp.firestore();
    const bsBucket = bsApp.storage().bucket();

    const videoUrl = await uploadPublicFile(
      bsBucket,
      payload.reelPath,
      `brands/nerdit/media/${postId}.mp4`,
      'video/mp4',
    );
    const coverUrl = payload.coverPath && existsSync(payload.coverPath)
      ? await uploadPublicFile(
          bsBucket,
          payload.coverPath,
          `brands/nerdit/media/${postId}-cover.png`,
          'image/png',
        )
      : '';

    const docRef = bsDb.doc(`socialPosts/${postId}`);
    const snap = await docRef.get();
    if (snap.exists && snap.data()?.status && snap.data().status !== 'pending') {
      throw new Error(`Brand Studio post ${postId} already exists with status ${snap.data().status}`);
    }

    await docRef.set({
      id: postId,
      brandId: 'nerdit',
      title: String(payload.title).slice(0, 120),
      format: 'reel',
      status: 'pending',
      requiresManualPost: false,
      platforms: ['instagram', 'facebook', 'pinterest', 'youtube', 'threads', 'bluesky'],
      mediaUrls: [videoUrl],
      ...(coverUrl ? { coverUrl } : {}),
      mediaMeta: {
        width: 1080,
        height: 1920,
        durationSeconds: Number(payload.durationSeconds || 16),
        aspectRatio: '9:16',
      },
      url: String(payload.courseUrl || 'https://nerdit.in'),
      instagramCaption: String(payload.instagramCaption || '').slice(0, 2200),
      facebookText: String(payload.facebookText || '').slice(0, 5000),
      linkedinText: String(payload.linkedinText || payload.facebookText || '').slice(0, 3000),
      ...(payload.pinterestTitle ? { pinterestTitle: String(payload.pinterestTitle).slice(0, 100) } : {}),
      ...(payload.pinterestText ? { pinterestText: String(payload.pinterestText).slice(0, 800) } : {}),
      ...(payload.youtubeTitle ? { youtubeTitle: String(payload.youtubeTitle).slice(0, 100) } : {}),
      ...(payload.youtubeText ? { youtubeText: String(payload.youtubeText).slice(0, 5000) } : {}),
      ...(payload.threadsText ? { threadsText: String(payload.threadsText).slice(0, 500) } : {}),
      ...(payload.blueskyText ? { blueskyText: String(payload.blueskyText).slice(0, 300) } : {}),
      youtubeSyntheticMedia: Boolean(payload.syntheticMedia),
      youtubeSpokenLanguage: 'en',
      isAiGeneratedImage: Boolean(payload.syntheticMedia),
      results: {},
      generatedBy: 'plugin',
      createdBy: 'nerdit-trend-reels',
      createdAt: snap.exists ? (snap.data()?.createdAt || nowIso) : nowIso,
      updatedAt: nowIso,
    });
    out.brand_studio = { postId, status: 'pending', videoUrl, coverUrl };
  }

  if (targets.includes('nerdit_admin')) {
    const ndApp = admin.initializeApp(
      { projectId: 'future-vision-skill-learning', storageBucket: 'future-vision-skill-learning.firebasestorage.app' },
      'nd-upload',
    );
    const ndDb = ndApp.firestore();
    const ndBucket = ndApp.storage().bucket();

    const videoUrl = await uploadPublicFile(
      ndBucket,
      payload.reelPath,
      `social/videos/${postId}.mp4`,
      'video/mp4',
    );
    const coverUrl = payload.coverPath && existsSync(payload.coverPath)
      ? await uploadPublicFile(
          ndBucket,
          payload.coverPath,
          `social/covers/${postId}.png`,
          'image/png',
        )
      : '';

    const docRef = ndDb.doc(`socialPosts/${postId}`);
    const snap = await docRef.get();
    if (snap.exists && snap.data()?.status && snap.data().status !== 'pending') {
      throw new Error(`NERDIT Admin post ${postId} already exists with status ${snap.data().status}`);
    }

    await docRef.set({
      kind: 'manual',
      courseId: '',
      title: String(payload.title).slice(0, 120),
      url: String(payload.courseUrl || 'https://nerdit.in'),
      status: 'pending',
      instagramCaption: String(payload.instagramCaption || '').slice(0, 2200),
      facebookText: String(payload.facebookText || '').slice(0, 5000),
      linkedinText: String(payload.linkedinText || payload.facebookText || '').slice(0, 3000),
      card: {
        badge: String(payload.cardBadge || 'AI & JOBS').slice(0, 48),
        title: String(payload.title).slice(0, 90),
        meta: 'NERDIT · Animated Trend Reel',
        asIs: false,
      },
      videoUrl,
      ...(coverUrl ? { coverUrl } : {}),
      cardUrl: '',
      cardPath: '',
      platforms: ['instagram', 'facebook', 'youtube', 'pinterest'],
      ...(payload.youtubeTitle ? { youtubeTitle: String(payload.youtubeTitle).slice(0, 100) } : {}),
      ...(payload.youtubeText ? { youtubeText: String(payload.youtubeText).slice(0, 5000) } : {}),
      ...(payload.pinterestTitle ? { pinterestTitle: String(payload.pinterestTitle).slice(0, 100) } : {}),
      ...(payload.pinterestText ? { pinterestText: String(payload.pinterestText).slice(0, 800) } : {}),
      syntheticMedia: Boolean(payload.syntheticMedia),
      spokenLanguage: 'en',
      results: {},
      createdAt: snap.exists ? (snap.data()?.createdAt || nowIso) : nowIso,
      updatedAt: nowIso,
    });
    out.nerdit_admin = { postId, status: 'pending', videoUrl, coverUrl };
  }

  console.log(JSON.stringify(out, null, 2));
}

main().catch((err) => {
  console.error(err instanceof Error ? err.message : String(err));
  process.exit(1);
});
