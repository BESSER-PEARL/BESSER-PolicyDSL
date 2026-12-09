import { DeepPartial } from 'redux';

export const assign = <T extends { [key: string]: any }>(target: T, source?: DeepPartial<T>): T => {
  for (const key in source) {
    // Ensure `target` is an object before indexing into it. Without this, a
    // nested object/array property on `source` whose corresponding `target`
    // slot is still undefined (e.g. a newly-added `policies.rules[role].fields`
    // array) would throw when accessing `target[key]`.
    if (target === undefined || target === null) {
      target = {} as T;
    }
    if (Array.isArray(source[key])) {
      if (target[key] === undefined) {
        target[key] = [] as any;
      }
      target[key] = [...assign(target[key], source[key])] as any;
    } else if (typeof source[key] === 'object') {
      if (source[key] == null) {
        target[key] = null as any;
      } else {
        target[key] = { ...target[key], ...assign(target[key], source[key]) };
      }
    } else if (source[key] !== undefined) {
      if (target === undefined) {
        target = {} as T;
      }
      target[key] = source[key] as T[Extract<keyof T, string>];
    }
  }

  return target;
};
