export type StartResponse = {
  id: number;
  status: string;
  phoneNumber: string;
  accessCode: string;
};

export type SessionResponse = {
  id: number;
  status: string;
  substatus: string;
  phoneNumber: string;
  accessCode: string;
  expirationUTCTimestamp: string;
  metadata: Record<string, string>[];
  callback: { url: string };
  requestingSystem: string;
};

export type VoiceStatusComponent = {
  name: string;
  description: string;
  status: string;
};

export type VoiceStatusResponse = {
  name: string;
  description: string;
  status: string;
  components: VoiceStatusComponent[];
};
