import { useState } from 'react'
import { getSimilarSample, uploadSupportHistory, type SupportImportResult } from '../../api/navigator'
import { useAuth } from '../../auth/AuthContext'
import { useToast } from '../../components/Toast'
import { Card, useAction, useAsync } from '../../components/ui'

const TEMPLATE = '사업자번호,사업명,연도,결과,기관,지원금액\n123-45-67890,방산 중소기업 컨설팅 지원,2024,수행완료,국방기술진흥연구소,30000000\n'

function downloadTemplate() {
  const blob = new Blob(['﻿' + TEMPLATE], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = '지원이력_양식.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** 유사 기업 성장 이력 표본: 현재 표본 상태, 지원사업 이력 CSV 올리기 */
export function SupportHistoryCard() {
  const { role } = useAuth()
  const canEdit = role === 'PROGRAM_OWNER' || role === 'AX_ADMIN'
  const sample = useAsync(() => getSimilarSample(), [])
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<SupportImportResult | null>(null)
  const { busy, run } = useAction()
  const toast = useToast()
  const s = result?.sample ?? sample.data
  const upload = () => run(async () => {
    const r = await uploadSupportHistory(file!)
    setResult(r)
    void sample.reload()
    toast.show({ kind: r.inserted ? 'success' : 'info', title: `이력 ${r.inserted}건 반영`,
      message: '다음 성장경로 실행부터 유사 기업 계산에 쓰임' })
  })
  return (
    <Card title="유사 기업 이력 자료" actions={s && (
      <span className={`badge badge-${s.virtual ? 'warn' : 'ok'}`}>{s.label}</span>)}>
      {!s ? <div className="page-loading">{sample.loading ? '불러오는 중…' : '불러오지 못함'}</div> : (
        <p className="small" style={{ marginTop: 0 }}>
          표본 기업 {s.companies}곳 (가상 {s.virtual}곳) · 지원 이력 {s.history_rows}건 (실제 기업 {s.real_history_rows}건)
        </p>
      )}
      <p className="small muted">
        성장경로의 유사 기업 참여 비율은 DB 에 있는 기업 중 D-STATE 점수가 가까운 기업의 지원 이력으로 계산함.
        표본이 가상 기업이면 화면과 결과서에 ‘가상 표본 기준 참고값’으로 표시됨.
      </p>
      {canEdit ? (
        <>
          <div className="form-row" style={{ alignItems: 'center', gap: 8 }}>
            <input type="file" accept=".csv" aria-label="지원 이력 파일" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null) }} />
            <button className="btn btn-primary btn-sm" disabled={busy || !file} onClick={() => void upload()}>{busy ? '처리 중…' : '올리기'}</button>
            <button className="btn btn-sm btn-ghost" type="button" onClick={downloadTemplate}>양식 내려받기</button>
          </div>
          <p className="small muted">CSV 열: 사업자번호, 사업명, 연도, 결과(신청·선정·수행완료·성공·탈락), 기관·지원금액(선택). 엑셀에서 ‘CSV로 저장’한 파일 가능. 등록된 기업만 반영, 같은 기업·사업명·연도는 한 번만 반영</p>
        </>
      ) : <p className="small muted">올리기는 지원사업 소관부서와 AX 주관부서가 함</p>}
      {result && (
        <div className="notice small" style={{ marginTop: 10 }}>
          <div>전체 {result.rows}줄 · 반영 {result.inserted}건 · 이미 있음 {result.duplicates}건 · 미등록 기업 {result.unmatched.length}건 · 형식 오류 {result.errors.length}건</div>
          {result.unmatched.length > 0 && <div>미등록 사업자번호: {result.unmatched.slice(0, 10).map((u) => `${u.line}행 ${u.bizno}`).join(', ')}{result.unmatched.length > 10 ? ' 외' : ''}</div>}
          {result.errors.length > 0 && <div>형식 오류: {result.errors.slice(0, 10).map((e) => `${e.line}행 ${e.reason}`).join(', ')}{result.errors.length > 10 ? ' 외' : ''}</div>}
        </div>
      )}
    </Card>
  )
}
