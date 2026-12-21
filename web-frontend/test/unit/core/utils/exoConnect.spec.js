import {
  EXO_CONNECT_DEFAULT_NEXT,
  exoConnectErrorKey,
  parseExoConnectHash,
  safeExoConnectNext,
} from '@baserow/modules/core/utils/exoConnect'

describe('exoConnect utils', () => {
  test('parseExoConnectHash reads the token and next', () => {
    expect(parseExoConnectHash('#token=abc.def.ghi')).toEqual({
      token: 'abc.def.ghi',
      next: '',
    })
    expect(parseExoConnectHash('#token=a%2Bb&next=%2Fworkspace%2F1')).toEqual({
      token: 'a+b',
      next: '/workspace/1',
    })
    expect(parseExoConnectHash('')).toEqual({ token: '', next: '' })
    expect(parseExoConnectHash(undefined)).toEqual({ token: '', next: '' })
  })

  test.each([
    ['/workspace/1', '/workspace/1'],
    ['/database/1/table/2?x=1#y', '/database/1/table/2?x=1#y'],
    ['', EXO_CONNECT_DEFAULT_NEXT],
    [null, EXO_CONNECT_DEFAULT_NEXT],
    ['workspace/1', EXO_CONNECT_DEFAULT_NEXT],
    ['//evil.example/x', EXO_CONNECT_DEFAULT_NEXT],
    ['/\\evil.example', EXO_CONNECT_DEFAULT_NEXT],
    ['https://evil.example/', EXO_CONNECT_DEFAULT_NEXT],
    ['javascript:alert(1)', EXO_CONNECT_DEFAULT_NEXT],
    ['/\tevil', EXO_CONNECT_DEFAULT_NEXT],
    ['/exo/connect', EXO_CONNECT_DEFAULT_NEXT],
    ['/exo/connect/?a=1', EXO_CONNECT_DEFAULT_NEXT],
  ])('safeExoConnectNext(%j) is %j', (raw, expected) => {
    expect(safeExoConnectNext(raw)).toBe(expected)
  })

  test('exoConnectErrorKey maps the backend errors', () => {
    const fail = (error) => ({ response: { data: { error } } })
    expect(exoConnectErrorKey(fail('ERROR_EXO_CONNECT_INVALID_TOKEN'))).toBe(
      'exoConnect.invalidToken'
    )
    expect(exoConnectErrorKey(fail('ERROR_EXO_CONNECT_USER_NOT_ALLOWED'))).toBe(
      'exoConnect.notAllowed'
    )
    expect(exoConnectErrorKey(fail('ERROR_EXO_CONNECT_NO_ACTIVE_USER'))).toBe(
      'exoConnect.noActiveUser'
    )
    expect(exoConnectErrorKey(fail('ERROR_EXO_CONNECT_DISABLED'))).toBe(
      'exoConnect.disabled'
    )
    expect(exoConnectErrorKey(fail('ERROR_SOMETHING_ELSE'))).toBe(
      'exoConnect.failed'
    )
    expect(exoConnectErrorKey(new Error('network'))).toBe('exoConnect.failed')
  })
})
