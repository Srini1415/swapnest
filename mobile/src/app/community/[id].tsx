import Ionicons from '@expo/vector-icons/Ionicons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, Share, View } from 'react-native';

import { BackHeader } from '@/components/BackHeader';
import { CategoryBadge, VerifiedPill } from '@/components/Brand';
import { Avatar, Button, Card, Chip, ErrorNote, Field, Row, Screen, Section, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { confirm, errorText, notify } from '@/lib/notify';
import { colors, type CategoryKey } from '@/lib/theme';
import type { CommunityListing, CommunityMessage, CommunityOffer, ListingComment } from '@/lib/types';

export default function CommunityDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { user } = useAuth();
  const offerKey = useRef<string | null>(null);

  const [listing, setListing] = useState<CommunityListing | null>(null);
  const [offers, setOffers] = useState<CommunityOffer[]>([]);
  const [activeOfferId, setActiveOfferId] = useState<string | null>(null);
  const [messages, setMessages] = useState<CommunityMessage[]>([]);
  const [offerMsg, setOfferMsg] = useState('');
  const [chatBody, setChatBody] = useState('');
  const [reviewBody, setReviewBody] = useState('');
  const [comments, setComments] = useState<ListingComment[]>([]);
  const [commentBody, setCommentBody] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const loadComments = useCallback(async () => {
    if (!id) return;
    try {
      setComments(await api.get<ListingComment[]>(`/comments/community/${id}`));
    } catch {
      setComments([]);
    }
  }, [id]);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const l = await api.get<CommunityListing>(`/community/listings/${id}`);
      setListing(l);
      try {
        const os = await api.get<CommunityOffer[]>(`/community/listings/${id}/offers`);
        setOffers(os);
        if (os.length && !activeOfferId) setActiveOfferId(os[0].id);
      } catch {
        setOffers([]);
      }
    } catch (e) {
      setErr(errorText(e));
    }
  }, [id, activeOfferId]);

  const loadMessages = useCallback(async (oid: string) => {
    try {
      setMessages(await api.get<CommunityMessage[]>(`/community/offers/${oid}/messages`));
    } catch {
      setMessages([]);
    }
  }, []);

  useEffect(() => {
    let active = true;
    if (!id) return;
    api
      .get<CommunityListing>(`/community/listings/${id}`)
      .then((l) => {
        if (!active) return;
        setListing(l);
        return api.get<CommunityOffer[]>(`/community/listings/${id}/offers`).catch(() => [] as CommunityOffer[]);
      })
      .then((os) => {
        if (!active || !os) return;
        setOffers(os);
        if (os.length) setActiveOfferId((prev) => prev ?? os[0].id);
      })
      .catch((e) => {
        if (active) setErr(errorText(e));
      });
    api
      .get<ListingComment[]>(`/comments/community/${id}`)
      .then((cs) => {
        if (active) setComments(cs);
      })
      .catch(() => {
        if (active) setComments([]);
      });
    return () => {
      active = false;
    };
  }, [id]);

  useEffect(() => {
    let active = true;
    if (!activeOfferId) return;
    api
      .get<CommunityMessage[]>(`/community/offers/${activeOfferId}/messages`)
      .then((msgs) => {
        if (active) setMessages(msgs);
      })
      .catch(() => {
        if (active) setMessages([]);
      });
    return () => {
      active = false;
    };
  }, [activeOfferId]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(null);
    try {
      await fn();
      await load();
      if (activeOfferId) await loadMessages(activeOfferId);
    } catch (e) {
      setErr(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  if (!listing) {
    return (
      <Screen>
        <BackHeader title="Community post" />
        <ErrorNote text={err} />
        <Txt color={colors.muted}>Loading post...</Txt>
      </Screen>
    );
  }

  const isOwner = user?.id === listing.owner_id;
  const isLoan = listing.listing_type === 'borrow' || listing.listing_type === 'lend';

  return (
    <Screen refreshing={busy} onRefresh={() => void load()}>
      <BackHeader title="Community post" />
      <Card style={{ gap: 8 }}>
        <Row style={{ justifyContent: 'space-between' }}>
          <Chip label={listing.listing_type.replace('_', ' ')} tone="mint" />
          <Chip label={listing.lifecycle_status} tone="orange" />
        </Row>
        <Txt v="h2">{listing.title}</Txt>
        <Txt>{listing.description}</Txt>
        <Row gap={8}>
          <Avatar uri={listing.owner.avatar_url} size={28} />
          <View style={{ flex: 1 }}>
            <Row gap={6}>
              <Txt v="label">{listing.owner.name}</Txt>
              <VerifiedPill verified={listing.owner.verified} />
            </Row>
            <Txt v="caption" color={colors.muted}>
              {listing.neighborhood ? `${listing.neighborhood}, ` : ''}
              {listing.city} {listing.zip_code}
            </Txt>
          </View>
        </Row>
        {listing.schedule_note ? (
          <Txt v="caption" color={colors.muted}>
            Schedule: {listing.schedule_note}
          </Txt>
        ) : null}
        <Txt v="caption" color={colors.teal}>
          Capacity: {listing.accepted_count}/{listing.help_capacity} matched · Free (0 credits)
        </Txt>
        {!isOwner && (
          <Row gap={8} style={{ marginTop: 6 }}>
            <Button
              small
              variant="ghost"
              icon="flag-outline"
              title="Report"
              onPress={() =>
                run(async () => {
                  await api.post('/reports', { resource_type: 'listing', resource_id: listing.id, reason: 'Inappropriate or unsafe listing' });
                  notify('Reported', 'Our moderation team will review this post.');
                })
              }
            />
            <Button
              small
              variant="outline"
              icon="chatbubble-ellipses-outline"
              title="Message"
              onPress={() =>
                run(async () => {
                  const conv = await api.post<{ id: string }>('/dm/conversations', {
                    other_user_id: listing.owner_id,
                  });
                  router.push({ pathname: '/dm/[id]', params: { id: conv.id } });
                })
              }
            />
            <Button
              small
              variant="ghost"
              icon="ban-outline"
              title="Block member"
              onPress={() =>
                run(async () => {
                  if (await confirm('Block member?', `You and ${listing.owner.name} will no longer see each other's posts or messages.`, 'Block')) {
                    await api.post(`/blocks/${listing.owner_id}`);
                    router.back();
                  }
                })
              }
            />
          </Row>
        )}
      </Card>

      <ErrorNote text={err} />

      {!isOwner && offers.length === 0 && (
        <Section title="Volunteer or respond">
          <Card style={{ gap: 10 }}>
            <Field label="Message to neighbor" multiline value={offerMsg} onChangeText={setOfferMsg} placeholder="Happy to help! I'm free Saturday morning." />
            <Button
              title="Send free response"
              loading={busy}
              onPress={() =>
                run(async () => {
                  if (!offerKey.current) {
                    offerKey.current = `offer-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
                  }
                  const created = await api.post<CommunityOffer>(`/community/listings/${listing.id}/offers`, {
                    message: offerMsg || 'I can help!',
                    idempotency_key: offerKey.current,
                  });
                  setActiveOfferId(created.id);
                  setOfferMsg('');
                })
              }
            />
          </Card>
        </Section>
      )}

      {offers.length > 0 && (
        <Section title={isOwner ? `Responses (${offers.length})` : 'Your response'}>
          {offers.map((o) => (
            <Card key={o.id} style={{ gap: 8 }}>
              <Row style={{ justifyContent: 'space-between' }}>
                <Txt v="h3">{o.requester.name}</Txt>
                <Chip label={o.status} tone={o.status === 'accepted' || o.status === 'completed' ? 'mint' : undefined} />
              </Row>
              {o.message ? <Txt color={colors.muted}>{o.message}</Txt> : null}
              <Row gap={8} style={{ flexWrap: 'wrap' }}>
                {isOwner && o.status === 'pending' && (
                  <>
                    <Button small title="Accept" loading={busy} onPress={() => run(() => api.post(`/community/offers/${o.id}/accept`).then(() => undefined))} />
                    <Button small variant="ghost" title="Decline" loading={busy} onPress={() => run(() => api.post(`/community/offers/${o.id}/decline`).then(() => undefined))} />
                  </>
                )}
                {!isOwner && (o.status === 'pending' || o.status === 'accepted') && (
                  <Button small variant="ghost" title="Withdraw" loading={busy} onPress={() => run(() => api.post(`/community/offers/${o.id}/withdraw`).then(() => undefined))} />
                )}
                {o.status === 'accepted' && (
                  <Button small title="Confirm completed" loading={busy} onPress={() => run(() => api.post(`/community/offers/${o.id}/complete`).then(() => undefined))} />
                )}
                {isLoan && o.status === 'accepted' && (
                  <Button small variant="ghost" title="Mark returned" loading={busy} onPress={() => run(() => api.post(`/community/offers/${o.id}/return`).then(() => undefined))} />
                )}
                <Button small variant="ghost" title="Private chat" onPress={() => setActiveOfferId(o.id)} />
              </Row>

              {o.status === 'completed' && !o.reviewed && (
                <View style={{ gap: 8, marginTop: 6 }}>
                  <Field label="Leave a 5-star review" value={reviewBody} onChangeText={setReviewBody} placeholder="Great neighbor!" />
                  <Button
                    small
                    title="Submit review"
                    loading={busy}
                    onPress={() =>
                      run(async () => {
                        await api.post(`/community/offers/${o.id}/reviews`, { rating: 5, body: reviewBody });
                        setReviewBody('');
                      })
                    }
                  />
                </View>
              )}
            </Card>
          ))}
        </Section>
      )}

      {activeOfferId && (
        <Section title="Private participant chat">
          <Card style={{ gap: 8 }}>
            {messages.length === 0 ? (
              <Txt color={colors.muted}>Coordinate pickup or timing privately here.</Txt>
            ) : (
              messages.map((m) => (
                <View key={m.id} style={{ paddingVertical: 4 }}>
                  <Txt v="caption" color={colors.teal}>
                    {m.sender_name}
                  </Txt>
                  <Txt>{m.body}</Txt>
                </View>
              ))
            )}
            <Field label="Message" value={chatBody} onChangeText={setChatBody} placeholder="Write a private message..." />
            <Button
              small
              title="Send message"
              loading={busy}
              disabled={!chatBody.trim()}
              onPress={() =>
                run(async () => {
                  await api.post(`/community/offers/${activeOfferId}/messages`, { body: chatBody });
                  setChatBody('');
                })
              }
            />
          </Card>
        </Section>
      )}

      {listing && (
        <Section title="Neighborhood actions &amp; comments">
          <Card style={{ gap: 10 }}>
            <Row gap={12} style={{ flexWrap: 'wrap' }}>
              <CategoryBadge category={listing.listing_type as CategoryKey} compact />
              <Pressable
                accessibilityRole="button"
                onPress={async () => {
                  try {
                    const res = await api.post<{ liked: boolean; like_count: number }>('/likes/toggle', {
                      target_type: 'community',
                      target_id: listing.id,
                    });
                    setListing({ ...listing, liked_by_me: res.liked, like_count: res.like_count });
                  } catch (e) {
                    notify('Could not update like', errorText(e));
                  }
                }}>
                <Row gap={4}>
                  <Ionicons
                    name={listing.liked_by_me ? 'heart' : 'heart-outline'}
                    size={18}
                    color={listing.liked_by_me ? colors.helpReqFg : colors.muted}
                  />
                  <Txt v="label" color={colors.ink}>
                    {listing.like_count ?? 0}
                  </Txt>
                </Row>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                onPress={async () => {
                  try {
                    if (listing.saved_by_me) {
                      await api.del(`/saves/community/${listing.id}`);
                    } else {
                      await api.post('/saves', { target_type: 'community', target_id: listing.id });
                    }
                    setListing({ ...listing, saved_by_me: !listing.saved_by_me });
                  } catch (e) {
                    notify('Could not update bookmark', errorText(e));
                  }
                }}>
                <Row gap={4}>
                  <Ionicons
                    name={listing.saved_by_me ? 'bookmark' : 'bookmark-outline'}
                    size={18}
                    color={listing.saved_by_me ? colors.violet : colors.muted}
                  />
                  <Txt v="label" color={colors.ink}>
                    {listing.saved_by_me ? 'Saved' : 'Save'}
                  </Txt>
                </Row>
              </Pressable>
              <Pressable
                accessibilityRole="button"
                onPress={() =>
                  void Share.share({
                    message: `${listing.title} (${listing.neighborhood || listing.city}) on SwapNest — free neighborhood post.`,
                  })
                }>
                <Row gap={4}>
                  <Ionicons name="share-outline" size={18} color={colors.muted} />
                  <Txt v="label" color={colors.ink}>
                    Share
                  </Txt>
                </Row>
              </Pressable>
            </Row>

            {comments.length === 0 ? (
              <Txt v="small" color={colors.muted}>
                Ask a quick public question (never share street addresses or phone numbers here).
              </Txt>
            ) : (
              comments.map((cm) => (
                <View key={cm.id} style={{ paddingVertical: 6, borderTopWidth: 1, borderTopColor: colors.line }}>
                  <Row style={{ justifyContent: 'space-between' }}>
                    <Txt v="label">{cm.author_name}</Txt>
                    {cm.mine && (
                      <Pressable
                        onPress={async () => {
                          await api.del(`/comments/${cm.id}`);
                          void loadComments();
                        }}>
                        <Txt v="caption" color={colors.red}>
                          Delete
                        </Txt>
                      </Pressable>
                    )}
                  </Row>
                  <Txt v="small" color={colors.muted}>
                    {cm.body}
                  </Txt>
                </View>
              ))
            )}

            <Field
              label="Public comment"
              value={commentBody}
              onChangeText={setCommentBody}
              placeholder="Ask about timing or dimensions..."
            />
            <Button
              small
              variant="outline"
              title="Post comment"
              disabled={!commentBody.trim()}
              onPress={async () => {
                try {
                  await api.post('/comments', {
                    target_type: 'community',
                    target_id: listing.id,
                    body: commentBody.trim(),
                  });
                  setCommentBody('');
                  void loadComments();
                } catch (e) {
                  notify('Comment not posted', errorText(e));
                }
              }}
            />
          </Card>
        </Section>
      )}
    </Screen>
  );
}
