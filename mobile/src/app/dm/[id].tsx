import Ionicons from '@expo/vector-icons/Ionicons';
import { router, Stack, useLocalSearchParams } from 'expo-router';
import { type ComponentRef, useCallback, useEffect, useRef, useState } from 'react';
import { Modal, Platform, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { Avatar, Button, Card, ErrorNote, Field, Loading, Row, Txt } from '@/components/ui';
import { api } from '@/lib/api';
import { useMe } from '@/lib/auth';
import { realtime } from '@/lib/realtime';
import { colors, radius, spacing } from '@/lib/theme';
import type { CallSession, DirectConversation, DirectMessage, IceConfig } from '@/lib/types';

const REACTIONS = ['👍', '❤️', '🙏', '🎉'];

export default function DirectMessageScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const me = useMe();

  const [conv, setConv] = useState<DirectConversation | null>(null);
  const [messages, setMessages] = useState<DirectMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [replyTo, setReplyTo] = useState<DirectMessage | null>(null);
  const [otherTyping, setOtherTyping] = useState(false);

  // Real WebRTC call state (Web RTCPeerConnection + authenticated /ws signaling)
  const [activeCall, setActiveCall] = useState<CallSession | null>(null);
  const [callStatusText, setCallStatusText] = useState('');
  const [callSeconds, setCallSeconds] = useState(0);
  const [mutedMic, setMutedMic] = useState(false);
  const [cameraOff, setCameraOff] = useState(false);
  const [callError, setCallError] = useState<string | null>(null);

  // Schedule call modal
  const [schedOpen, setSchedOpen] = useState(false);
  const [schedType, setSchedType] = useState<'voice' | 'video'>('video');
  const [schedHoursAhead, setSchedHoursAhead] = useState('24');
  const [schedNote, setSchedNote] = useState('');
  const [schedBusy, setSchedBusy] = useState(false);

  const pcRef = useRef<RTCPeerConnection | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const remoteAudioRef = useRef<HTMLAudioElement | null>(null);
  const typingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const scrollRef = useRef<ComponentRef<typeof ScrollView> | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    Promise.all([
      api.get<DirectConversation[]>('/dm/conversations'),
      api.get<DirectMessage[]>(`/dm/conversations/${id}/messages`),
    ])
      .then(([allConvs, msgs]) => {
        if (!active) return;
        setConv(allConvs.find((c) => c.id === id) ?? null);
        setMessages(msgs);
        setError(null);
      })
      .catch((e) => {
        if (!active) return;
        setError(e instanceof Error ? e.message : 'Unable to load conversation');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  // Call duration timer when active
  useEffect(() => {
    if (!activeCall || activeCall.status !== 'active') return;
    const t = setInterval(() => setCallSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [activeCall]);

  const cleanupPeer = useCallback(() => {
    try {
      localStreamRef.current?.getTracks().forEach((tr) => tr.stop());
    } catch {
      // noop
    }
    localStreamRef.current = null;
    try {
      pcRef.current?.close();
    } catch {
      // noop
    }
    pcRef.current = null;
  }, []);

  useEffect(() => cleanupPeer, [cleanupPeer]);

  const handleIncomingOffer = useCallback(
    async (sdp: RTCSessionDescriptionInit, callId: string) => {
      if (!conv || Platform.OS !== 'web' || typeof RTCPeerConnection === 'undefined') return;
      try {
        const ice = await api.get<IceConfig>('/calls/ice-config');
        const pc = new RTCPeerConnection({ iceServers: ice.iceServers });
        pcRef.current = pc;
        pc.onicecandidate = (e) => {
          if (e.candidate) {
            realtime.send({
              type: 'call:ice',
              conversation_id: conv.id,
              to_user_id: conv.other.id,
              call_id: callId,
              candidate: e.candidate.toJSON(),
            });
          }
        };
        pc.ontrack = (e) => {
          if (typeof Audio !== 'undefined' && e.streams[0]) {
            const audio = new Audio();
            audio.srcObject = e.streams[0];
            audio.play().catch(() => undefined);
            remoteAudioRef.current = audio;
          }
        };
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: activeCall?.call_type === 'video' });
        localStreamRef.current = stream;
        stream.getTracks().forEach((tr) => pc.addTrack(tr, stream));
        await pc.setRemoteDescription(new RTCSessionDescription(sdp));
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        realtime.send({
          type: 'call:answer',
          conversation_id: conv.id,
          to_user_id: conv.other.id,
          call_id: callId,
          sdp: answer,
        });
        setActiveCall((prev) => (prev ? { ...prev, status: 'active' } : prev));
        setCallStatusText('Connected');
      } catch (e) {
        setCallError(e instanceof Error ? e.message : 'Unable to answer WebRTC call');
      }
    },
    [conv, activeCall],
  );

  // Subscribe to real-time WebSocket events for this conversation
  useEffect(() => {
    if (!id) return;
    return realtime.subscribe((evt) => {
      if (evt.conversation_id && evt.conversation_id !== id) return;
      if (evt.type === 'chat:message' && evt.message) {
        const msg = evt.message as DirectMessage;
        setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
        setOtherTyping(false);
        setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 60);
      } else if (evt.type === 'chat:typing' && evt.from_user_id !== me.id) {
        setOtherTyping(Boolean(evt.is_typing));
        if (typingTimerRef.current) clearTimeout(typingTimerRef.current);
        typingTimerRef.current = setTimeout(() => setOtherTyping(false), 3000);
      } else if (evt.type === 'chat:reaction') {
        const mid = String(evt.message_id);
        const reactions = (evt.reactions ?? {}) as Record<string, number[]>;
        setMessages((prev) => prev.map((m) => (m.id === mid ? { ...m, reactions } : m)));
      } else if (evt.type === 'chat:read') {
        setMessages((prev) =>
          prev.map((m) => (m.sender_id === me.id && !m.read_at ? { ...m, read_at: new Date().toISOString() } : m)),
        );
      } else if (evt.type === 'call:incoming' && evt.session) {
        setActiveCall(evt.session as CallSession);
        setCallStatusText('Incoming call...');
      } else if (evt.type === 'call:offer' && evt.sdp && Platform.OS === 'web' && typeof RTCPeerConnection !== 'undefined') {
        void handleIncomingOffer(evt.sdp as RTCSessionDescriptionInit, String(evt.call_id ?? ''));
      } else if (evt.type === 'call:answer' && evt.sdp && pcRef.current) {
        void pcRef.current.setRemoteDescription(new RTCSessionDescription(evt.sdp as RTCSessionDescriptionInit));
        setActiveCall((prev) => (prev ? { ...prev, status: 'active' } : prev));
        setCallStatusText('Connected');
      } else if (evt.type === 'call:ice' && evt.candidate && pcRef.current) {
        void pcRef.current.addIceCandidate(new RTCIceCandidate(evt.candidate as RTCIceCandidateInit));
      } else if (evt.type === 'call:hangup' || evt.type === 'call:decline') {
        cleanupPeer();
        setActiveCall(null);
        setCallSeconds(0);
        setCallStatusText('');
      }
    });
  }, [id, me.id, cleanupPeer, handleIncomingOffer]);

  async function startCall(callType: 'voice' | 'video') {
    if (!conv || conv.status !== 'accepted') return;
    setCallError(null);
    if (Platform.OS !== 'web' || typeof RTCPeerConnection === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setCallError(
        'Real WebRTC calling requires browser WebRTC media permissions on Web or a native development build with react-native-webrtc on iOS/Android.',
      );
      return;
    }
    try {
      const ice = await api.get<IceConfig>('/calls/ice-config');
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: callType === 'video' });
      localStreamRef.current = stream;

      const session = await api.post<CallSession>('/calls/sessions', {
        conversation_id: conv.id,
        call_type: callType,
      });
      setActiveCall(session);
      setCallSeconds(0);
      setCallStatusText(`Calling ${conv.other.name}...`);

      const pc = new RTCPeerConnection({ iceServers: ice.iceServers });
      pcRef.current = pc;
      stream.getTracks().forEach((tr) => pc.addTrack(tr, stream));
      pc.onicecandidate = (e) => {
        if (e.candidate) {
          realtime.send({
            type: 'call:ice',
            conversation_id: conv.id,
            to_user_id: conv.other.id,
            call_id: session.id,
            candidate: e.candidate.toJSON(),
          });
        }
      };
      pc.ontrack = (e) => {
        if (typeof Audio !== 'undefined' && e.streams[0]) {
          const audio = new Audio();
          audio.srcObject = e.streams[0];
          audio.play().catch(() => undefined);
          remoteAudioRef.current = audio;
        }
      };
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      realtime.send({
        type: 'call:offer',
        conversation_id: conv.id,
        to_user_id: conv.other.id,
        call_id: session.id,
        sdp: offer,
      });
    } catch (e) {
      cleanupPeer();
      setActiveCall(null);
      setCallError(e instanceof Error ? e.message : 'Microphone/camera access denied or unavailable');
    }
  }

  async function endCall() {
    if (activeCall && conv) {
      realtime.send({
        type: 'call:hangup',
        conversation_id: conv.id,
        to_user_id: conv.other.id,
        call_id: activeCall.id,
      });
      await api
        .post(`/calls/sessions/${activeCall.id}/status`, { status: 'ended', duration_sec: callSeconds })
        .catch(() => undefined);
    }
    cleanupPeer();
    setActiveCall(null);
    setCallSeconds(0);
    setCallStatusText('');
  }

  function toggleMute() {
    const next = !mutedMic;
    setMutedMic(next);
    localStreamRef.current?.getAudioTracks().forEach((t) => {
      t.enabled = !next;
    });
  }

  function toggleCamera() {
    const next = !cameraOff;
    setCameraOff(next);
    localStreamRef.current?.getVideoTracks().forEach((t) => {
      t.enabled = !next;
    });
  }

  async function sendMessage() {
    if (!conv || !draft.trim() || sending) return;
    setSending(true);
    try {
      const msg = await api.post<DirectMessage>(`/dm/conversations/${conv.id}/messages`, {
        body: draft.trim(),
        reply_to_id: replyTo?.id ?? null,
      });
      setMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]));
      setDraft('');
      setReplyTo(null);
      setTimeout(() => scrollRef.current?.scrollToEnd({ animated: true }), 60);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not send message');
    } finally {
      setSending(false);
    }
  }

  async function reactTo(mid: string, emoji: string) {
    try {
      const res = await api.post<{ message_id: string; reactions: Record<string, number[]> }>(`/dm/messages/${mid}/react`, { emoji });
      setMessages((prev) => prev.map((m) => (m.id === mid ? { ...m, reactions: res.reactions } : m)));
    } catch {
      // ignore
    }
  }

  async function submitScheduleCall() {
    if (!conv) return;
    setSchedBusy(true);
    try {
      const hours = Math.max(1, Number(schedHoursAhead) || 24);
      const when = new Date(Date.now() + hours * 3600 * 1000).toISOString();
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
      await api.post('/calls/scheduled', {
        conversation_id: conv.id,
        call_type: schedType,
        scheduled_for_utc: when,
        proposer_tz: tz,
        note: schedNote.trim(),
      });
      setSchedOpen(false);
      setSchedNote('');
      router.push('/messages');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not schedule call');
    } finally {
      setSchedBusy(false);
    }
  }

  async function toggleMuteConv() {
    if (!conv) return;
    const next = !conv.muted;
    await api.patch(`/dm/conversations/${conv.id}/settings`, { muted: next });
    setConv({ ...conv, muted: next });
  }

  return (
    <View style={styles.page}>
      <Stack.Screen options={{ title: conv?.other.name ?? 'Direct Chat' }} />
      {loading ? (
        <View style={{ padding: spacing.xl }}><Loading /></View>
      ) : !conv ? (
        <View style={{ padding: spacing.xl }}>
          <ErrorNote text={error ?? 'Conversation not found'} />
          <Button title="Back to Messages" onPress={() => router.back()} />
        </View>
      ) : (
        <>
          <View style={styles.header}>
            <Row gap={10} style={{ flex: 1 }}>
              <Avatar uri={conv.other.avatar_url} size={40} />
              <View style={{ flex: 1 }}>
                <Row gap={5}>
                  <Txt v="h3">{conv.other.name}</Txt>
                  {conv.other.verified && <Ionicons name="checkmark-circle" size={14} color={colors.emerald} />}
                </Row>
                <Txt v="caption" color={conv.other.online ? colors.emerald : colors.muted}>
                  {otherTyping ? 'Typing...' : conv.other.online ? 'Online' : conv.other.city || 'SwapNest Member'}
                </Txt>
              </View>
            </Row>
            {conv.status === 'accepted' && (
              <Row gap={6}>
                <Pressable onPress={() => void startCall('voice')} style={styles.headerIcon} accessibilityLabel="Start voice call">
                  <Ionicons name="call-outline" size={18} color={colors.violet} />
                </Pressable>
                <Pressable onPress={() => void startCall('video')} style={styles.headerIcon} accessibilityLabel="Start video call">
                  <Ionicons name="videocam-outline" size={18} color={colors.violet} />
                </Pressable>
                <Pressable onPress={() => setSchedOpen(true)} style={styles.headerIcon} accessibilityLabel="Schedule call">
                  <Ionicons name="calendar-outline" size={18} color={colors.violet} />
                </Pressable>
                <Pressable onPress={() => void toggleMuteConv()} style={styles.headerIcon} accessibilityLabel="Mute conversation">
                  <Ionicons name={conv.muted ? 'notifications-off-outline' : 'notifications-outline'} size={18} color={colors.muted} />
                </Pressable>
              </Row>
            )}
          </View>

          {activeCall && (
            <View style={styles.callBanner}>
              <Row style={{ justifyContent: 'space-between' }}>
                <View>
                  <Txt v="label" color={colors.white}>
                    {activeCall.call_type === 'video' ? 'Video Call' : 'Voice Call'} · {callStatusText || activeCall.status}
                  </Txt>
                  <Txt v="caption" color="#E8DDFF">
                    {Math.floor(callSeconds / 60)}:{String(callSeconds % 60).padStart(2, '0')} · Encrypted WebRTC
                  </Txt>
                </View>
                <Row gap={8}>
                  <Pressable onPress={toggleMute} style={styles.callCtrl} accessibilityLabel="Mute microphone">
                    <Ionicons name={mutedMic ? 'mic-off' : 'mic'} size={18} color={colors.white} />
                  </Pressable>
                  {activeCall.call_type === 'video' && (
                    <Pressable onPress={toggleCamera} style={styles.callCtrl} accessibilityLabel="Toggle camera">
                      <Ionicons name={cameraOff ? 'videocam-off' : 'videocam'} size={18} color={colors.white} />
                    </Pressable>
                  )}
                  <Pressable onPress={() => void endCall()} style={[styles.callCtrl, { backgroundColor: colors.danger }]} accessibilityLabel="End call">
                    <Ionicons name="call" size={18} color={colors.white} />
                  </Pressable>
                </Row>
              </Row>
            </View>
          )}

          {callError && (
            <View style={{ paddingHorizontal: spacing.lg, paddingTop: 8 }}>
              <ErrorNote text={callError} />
            </View>
          )}
          {error && (
            <View style={{ paddingHorizontal: spacing.lg, paddingTop: 8 }}>
              <ErrorNote text={error} />
            </View>
          )}

          <ScrollView
            ref={scrollRef}
            style={{ flex: 1 }}
            contentContainerStyle={styles.msgList}
            onContentSizeChange={() => scrollRef.current?.scrollToEnd({ animated: false })}>
            {messages.map((m) => {
              const mine = m.sender_id === me.id;
              const reactionEntries = Object.entries(m.reactions || {}).filter(([, uids]) => uids.length > 0);
              return (
                <View key={m.id} style={[styles.bubbleWrap, mine ? styles.bubbleMine : styles.bubbleTheirs]}>
                  <View style={[styles.bubble, mine ? styles.bubbleBgMine : styles.bubbleBgTheirs]}>
                    <Txt color={mine ? colors.white : colors.ink}>{m.body}</Txt>
                    <Row gap={6} style={{ justifyContent: 'flex-end', marginTop: 4 }}>
                      <Txt v="caption" color={mine ? '#E2D4FF' : colors.faint} style={{ fontSize: 10 }}>
                        {new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </Txt>
                      {mine && (
                        <Txt v="caption" color={m.read_at ? '#A7F3D0' : '#E2D4FF'} style={{ fontSize: 10 }}>
                          {m.read_at ? '✓✓' : '✓'}
                        </Txt>
                      )}
                    </Row>
                  </View>
                  <Row gap={4} style={{ marginTop: 4 }}>
                    {reactionEntries.map(([emoji, uids]) => (
                      <Pressable key={emoji} onPress={() => void reactTo(m.id, emoji)} style={styles.reactChip}>
                        <Txt v="caption">{emoji} {uids.length}</Txt>
                      </Pressable>
                    ))}
                    {REACTIONS.map((emoji) => (
                      <Pressable key={`add-${emoji}`} onPress={() => void reactTo(m.id, emoji)} style={styles.reactAdd}>
                        <Txt v="caption" style={{ fontSize: 11 }}>{emoji}</Txt>
                      </Pressable>
                    ))}
                    <Pressable onPress={() => setReplyTo(m)} style={styles.reactAdd}>
                      <Txt v="caption" color={colors.muted} style={{ fontSize: 10 }}>Reply</Txt>
                    </Pressable>
                  </Row>
                </View>
              );
            })}
          </ScrollView>

          {conv.status !== 'accepted' ? (
            <Card style={{ margin: spacing.md }}>
              <Txt color={colors.muted}>Contact request must be accepted before messaging or calling.</Txt>
            </Card>
          ) : (
            <View style={styles.composerWrap}>
              {replyTo && (
                <Row style={styles.replyBar}>
                  <Txt v="caption" color={colors.violet} numberOfLines={1} style={{ flex: 1 }}>
                    Replying to: {replyTo.body}
                  </Txt>
                  <Pressable onPress={() => setReplyTo(null)}>
                    <Ionicons name="close" size={16} color={colors.muted} />
                  </Pressable>
                </Row>
              )}
              <Row gap={8}>
                <TextInput
                  value={draft}
                  onChangeText={(txt) => {
                    setDraft(txt);
                    realtime.send({
                      type: 'chat:typing',
                      conversation_id: conv.id,
                      to_user_id: conv.other.id,
                      is_typing: txt.trim().length > 0,
                    });
                  }}
                  placeholder="Write a message..."
                  placeholderTextColor={colors.faint}
                  style={styles.input}
                  onSubmitEditing={() => void sendMessage()}
                />
                <Button small title="Send" loading={sending} disabled={!draft.trim()} onPress={() => void sendMessage()} />
              </Row>
            </View>
          )}

          <Modal visible={schedOpen} transparent animationType="fade" onRequestClose={() => setSchedOpen(false)}>
            <View style={styles.modalBackdrop}>
              <Card style={{ width: '100%', maxWidth: 420, gap: 12 }}>
                <Row style={{ justifyContent: 'space-between' }}>
                  <Txt v="h2">Schedule Call</Txt>
                  <Pressable onPress={() => setSchedOpen(false)}>
                    <Ionicons name="close" size={22} color={colors.muted} />
                  </Pressable>
                </Row>
                <Txt v="small" color={colors.muted}>
                  Times are stored in UTC and automatically displayed in each person’s local timezone.
                </Txt>
                <Row gap={8}>
                  <Button
                    small
                    variant={schedType === 'video' ? 'primary' : 'outline'}
                    title="Video Call"
                    onPress={() => setSchedType('video')}
                    style={{ flex: 1 }}
                  />
                  <Button
                    small
                    variant={schedType === 'voice' ? 'primary' : 'outline'}
                    title="Voice Call"
                    onPress={() => setSchedType('voice')}
                    style={{ flex: 1 }}
                  />
                </Row>
                <Field label="Hours from now" value={schedHoursAhead} onChangeText={setSchedHoursAhead} keyboardType="number-pad" />
                <Field label="Topic / note (optional)" value={schedNote} onChangeText={setSchedNote} placeholder="Live home walkthrough or weekend swap chat" />
                <Button title="Send Call Invite" loading={schedBusy} onPress={() => void submitScheduleCall()} />
              </Card>
            </View>
          </Modal>
        </>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  page: { flex: 1, backgroundColor: colors.bg, maxWidth: 860, width: '100%', alignSelf: 'center' },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: spacing.lg,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: colors.line,
    backgroundColor: colors.white,
  },
  headerIcon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: colors.violetSoft,
    alignItems: 'center',
    justifyContent: 'center',
  },
  callBanner: {
    backgroundColor: colors.violet,
    paddingHorizontal: spacing.lg,
    paddingVertical: 12,
  },
  callCtrl: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: 'rgba(255,255,255,0.2)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  msgList: { padding: spacing.lg, gap: 12 },
  bubbleWrap: { maxWidth: '82%' },
  bubbleMine: { alignSelf: 'flex-end', alignItems: 'flex-end' },
  bubbleTheirs: { alignSelf: 'flex-start', alignItems: 'flex-start' },
  bubble: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: radius.lg },
  bubbleBgMine: { backgroundColor: colors.violet },
  bubbleBgTheirs: { backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.line },
  reactChip: {
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: radius.pill,
    backgroundColor: colors.violetSoft,
  },
  reactAdd: { paddingHorizontal: 4, paddingVertical: 2, opacity: 0.7 },
  composerWrap: {
    padding: spacing.md,
    borderTopWidth: 1,
    borderTopColor: colors.line,
    backgroundColor: colors.white,
    gap: 8,
  },
  replyBar: {
    backgroundColor: colors.violetSoft,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: radius.md,
    justifyContent: 'space-between',
  },
  input: {
    flex: 1,
    height: 44,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    paddingHorizontal: 16,
    color: colors.ink,
    backgroundColor: colors.surface,
  },
  modalBackdrop: {
    flex: 1,
    backgroundColor: 'rgba(20,16,35,0.45)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.lg,
  },
});
