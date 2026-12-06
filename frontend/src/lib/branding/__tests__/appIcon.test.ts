import {
  DEFAULT_APP_ICON_PATH,
  DEFAULT_SOURCE_REPOSITORY_URL,
} from '../appIcon';

describe('app branding constants', () => {
  it('points the source footer at the public AGPL repository', () => {
    expect(DEFAULT_APP_ICON_PATH).toBe('/d20.svg');
    expect(DEFAULT_SOURCE_REPOSITORY_URL).toBe(
      'https://github.com/Woutarr/rpg-nights-public'
    );
  });
});
