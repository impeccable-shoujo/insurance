import { Button } from 'antd';
import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <div className="page-shell not-found">
      <main>
        <h1>页面不存在</h1>
        <p>你访问的地址可能已经变更，或者链接输入有误。</p>
        <div className="not-found__actions">
          <Link to="/">
            <Button type="primary">返回商城首页</Button>
          </Link>
          <Link to="/advisor">
            <Button>去问智能顾问</Button>
          </Link>
        </div>
      </main>
    </div>
  );
}