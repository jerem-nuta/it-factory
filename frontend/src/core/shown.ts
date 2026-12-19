// What a view gets from its page. A page gives other things on each of its screens (a list, then a form): the view sees every key of every
// screen, each one maybe absent, as the templates of before did.
type Keys<U> = U extends unknown ? keyof U : never;
type At<U, K extends PropertyKey> = U extends unknown ? (K extends keyof U ? U[K] : never) : never;
type Sure<U> = { [K in keyof U]: U[K] }; // the keys that every screen has
export type Shown<U> = Sure<Pick<U, keyof U>> & { [K in Exclude<Keys<U>, keyof U>]?: At<U, K> };
