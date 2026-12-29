# π0.5 LIBERO 多任务小样本评估

## 主实验

| 套件 | 成功 / 次数 | 成功率 |
|---|---:|---:|
| libero_10 | 46 / 50 | 92.0% |
| libero_goal | 48 / 50 | 96.0% |
| libero_object | 49 / 50 | 98.0% |
| libero_spatial | 47 / 50 | 94.0% |
| 合计 | 190 / 200 | 95.0% |

推理中位数：57.28 ms；P95：59.28 ms（包含首轮调用）。

## 控制参数敏感性（同模型，不是方法消融）

匹配初始状态 20 个：replan=5 成功 18 次；replan=1 成功 20 次。
配对结果：{'both_success': 18, 'only_replan5_success': 0, 'only_replan1_success': 2, 'both_failure': 0}

## 逐任务结果

| 套件 | 任务ID | 成功 / 次数 | 任务 |
|---|---:|---:|---|
| libero_10 | 0 | 5 / 5 | put both the alphabet soup and the tomato sauce in the basket |
| libero_10 | 1 | 5 / 5 | put both the cream cheese box and the butter in the basket |
| libero_10 | 2 | 5 / 5 | turn on the stove and put the moka pot on it |
| libero_10 | 3 | 4 / 5 | put the black bowl in the bottom drawer of the cabinet and close it |
| libero_10 | 4 | 5 / 5 | put the white mug on the left plate and put the yellow and white mug on the right plate |
| libero_10 | 5 | 5 / 5 | pick up the book and place it in the back compartment of the caddy |
| libero_10 | 6 | 5 / 5 | put the white mug on the plate and put the chocolate pudding to the right of the plate |
| libero_10 | 7 | 5 / 5 | put both the alphabet soup and the cream cheese box in the basket |
| libero_10 | 8 | 2 / 5 | put both moka pots on the stove |
| libero_10 | 9 | 5 / 5 | put the yellow and white mug in the microwave and close it |
| libero_goal | 0 | 4 / 5 | open the middle drawer of the cabinet |
| libero_goal | 1 | 4 / 5 | put the bowl on the stove |
| libero_goal | 2 | 5 / 5 | put the wine bottle on top of the cabinet |
| libero_goal | 3 | 5 / 5 | open the top drawer and put the bowl inside |
| libero_goal | 4 | 5 / 5 | put the bowl on top of the cabinet |
| libero_goal | 5 | 5 / 5 | push the plate to the front of the stove |
| libero_goal | 6 | 5 / 5 | put the cream cheese in the bowl |
| libero_goal | 7 | 5 / 5 | turn on the stove |
| libero_goal | 8 | 5 / 5 | put the bowl on the plate |
| libero_goal | 9 | 5 / 5 | put the wine bottle on the rack |
| libero_object | 0 | 5 / 5 | pick up the alphabet soup and place it in the basket |
| libero_object | 1 | 4 / 5 | pick up the cream cheese and place it in the basket |
| libero_object | 2 | 5 / 5 | pick up the salad dressing and place it in the basket |
| libero_object | 3 | 5 / 5 | pick up the bbq sauce and place it in the basket |
| libero_object | 4 | 5 / 5 | pick up the ketchup and place it in the basket |
| libero_object | 5 | 5 / 5 | pick up the tomato sauce and place it in the basket |
| libero_object | 6 | 5 / 5 | pick up the butter and place it in the basket |
| libero_object | 7 | 5 / 5 | pick up the milk and place it in the basket |
| libero_object | 8 | 5 / 5 | pick up the chocolate pudding and place it in the basket |
| libero_object | 9 | 5 / 5 | pick up the orange juice and place it in the basket |
| libero_spatial | 0 | 5 / 5 | pick up the black bowl between the plate and the ramekin and place it on the plate |
| libero_spatial | 1 | 5 / 5 | pick up the black bowl next to the ramekin and place it on the plate |
| libero_spatial | 2 | 5 / 5 | pick up the black bowl from table center and place it on the plate |
| libero_spatial | 3 | 5 / 5 | pick up the black bowl on the cookie box and place it on the plate |
| libero_spatial | 4 | 5 / 5 | pick up the black bowl in the top drawer of the wooden cabinet and place it on the plate |
| libero_spatial | 5 | 5 / 5 | pick up the black bowl on the ramekin and place it on the plate |
| libero_spatial | 6 | 5 / 5 | pick up the black bowl next to the cookie box and place it on the plate |
| libero_spatial | 7 | 5 / 5 | pick up the black bowl on the stove and place it on the plate |
| libero_spatial | 8 | 4 / 5 | pick up the black bowl next to the plate and place it on the plate |
| libero_spatial | 9 | 3 / 5 | pick up the black bowl on the wooden cabinet and place it on the plate |

## 解释边界

每任务仅5次，远少于官方示例默认50次；不能作为正式榜单复现，也不能证明开放世界泛化。
没有运行第二种模型；没有自研训练方法，未做方法消融。控制频率对照不是不同模型比较。
参数对照采用固定先后顺序，服务端动作采样随机状态未重置；20个配对样本的差异不能据此认定为显著或因果提升。
失败清单和视频路径见 summary.json；具体抓空、掉落、放错等原因需要逐段人工核验，不能根据超时自动断言。
推理延迟包含客户端通信；仿真计算耗时不是实机任务时间；首轮调用耗时在JSON中单独保存。
