interface NotifyAction {
  label: string;
  onClick: () => void;
}

export async function notify(message: string, action?: NotifyAction): Promise<void> {
  const { toast } = await import('sonner');
  toast(message, action ? { action } : undefined);
}

