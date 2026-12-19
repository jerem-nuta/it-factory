// What a refusal says: the words of the server, its status, and what it adds (409: a confirmation to ask for)
export class Refused extends Error {
  status: number;
  data: Record<string, any>;
  constructor(text: string, status: number, data: Record<string, any>) {
    super(text);
    this.status = status;
    this.data = data;
  }
}
export const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));
