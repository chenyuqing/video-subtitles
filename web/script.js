// 全局变量
let uploadedFile = null;
let analysisResult = null;
let currentConfig = {};

// API 基础 URL
const API_BASE = '/api';

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM loaded, initializing application');
    initializeEventListeners();
    loadDefaultConfig();

    // 添加全局错误处理
    window.addEventListener('error', function(e) {
        console.error('Global JavaScript error:', e.error);
        alert('JavaScript错误: ' + e.message);
        return false;
    });

    // 阻止表单提交导致的页面刷新
    document.addEventListener('submit', function(e) {
        e.preventDefault();
        console.log('Form submission prevented');
        return false;
    });
});

// 初始化事件监听器
function initializeEventListeners() {
    // 文件上传
    const uploadArea = document.getElementById('uploadArea');
    const fileInput = document.getElementById('fileInput');

    uploadArea.addEventListener('click', () => fileInput.click());
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
    fileInput.addEventListener('change', handleFileSelect);

    // 生成按钮
    document.getElementById('generateBtn').addEventListener('click', generateVideo);

    // 配置变化监听
    setupConfigListeners();
}

// 设置配置监听器
function setupConfigListeners() {
    const configElements = [
        'aspectRatio', 'resolution', 'backgroundType',
        'fontName', 'palette', 'style', 'pixelWidth', 'fontSize'
    ];

    configElements.forEach(id => {
        const element = document.getElementById(id);
        if (element) {
            // 移除可能的旧事件监听器并添加新的
            element.removeEventListener('change', updateConfig);
            element.addEventListener('change', updateConfig);
            console.log(`Added event listener to ${id}`); // 调试用
        } else {
            console.warn(`Element with id ${id} not found`); // 调试用
        }
    });

    // 模式选择
    const modeInputs = document.querySelectorAll('input[name="mode"]');
    modeInputs.forEach(input => {
        input.addEventListener('change', updateConfig);
    });
}

// 加载默认配置
function loadDefaultConfig() {
    currentConfig = {
        aspectRatio: '9:16',
        resolution: '1080x1920',
        backgroundType: 'transparent',
        fontName: '7px',
        palette: 'grad-blue',
        style: 'block',
        pixelWidth: 'h',
        mode: 'smart'
    };
}

// 更新配置
function updateConfig() {
    console.log('updateConfig called'); // 调试用
    const aspectRatio = document.getElementById('aspectRatio').value;
    const resolution = document.getElementById('resolution').value;
    const backgroundType = document.getElementById('backgroundType').value;
    const fontName = document.getElementById('fontName').value;
    const palette = document.getElementById('palette').value;
    const style = document.getElementById('style').value;
    const pixelWidth = document.getElementById('pixelWidth').value;
    const fontSize = document.getElementById('fontSize').value;
    const mode = document.querySelector('input[name="mode"]:checked').value;

    console.log('Config updated:', { fontName, palette, fontSize }); // 调试用

    currentConfig = {
        aspectRatio,
        resolution,
        backgroundType,
        fontName,
        palette,
        style,
        pixelWidth,
        fontSize,
        mode
    };

    // 如果有文件已上传，更新预览
    if (uploadedFile) {
        updatePreview();
    }
}

// 拖拽处理
function handleDragOver(e) {
    e.preventDefault();
    e.currentTarget.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('dragover');

    const files = e.dataTransfer.files;
    if (files.length > 0) {
        return handleFile(files[0]);
    }
    return false;
}

function handleFileSelect(e) {
    e.preventDefault();
    const files = e.target.files;
    if (files.length > 0) {
        return handleFile(files[0]);
    }
    return false;
}

// 处理文件
async function handleFile(file) {
    try {
        console.log('=== 开始处理文件 ===');
        console.log('处理文件:', file.name);

        if (!file.name.toLowerCase().endsWith('.srt')) {
            showError('请选择 SRT 文件');
            return false;
        }

        uploadedFile = file;
        console.log('文件已保存到uploadedFile变量');

        // 显示文件信息
        console.log('显示文件信息...');
        showFileInfo(file);

        // 分析 SRT 文件
        console.log('开始分析SRT文件...');
        await analyzeSRT(file);
        console.log('SRT分析完成');

        // 显示配置区域
        console.log('显示配置区域...');
        showSection('configSection');
        console.log('显示预览区域...');
        showSection('previewSection');
        console.log('显示生成区域...');
        showSection('generateSection');

        console.log('=== 文件处理完成 ===');

        // 隐藏上传区域
        console.log('隐藏上传区域...');
        hideSection('uploadSection');

        // 清除文件输入框的值，为下次上传做准备
        const fileInput = document.getElementById('fileInput');
        if (fileInput) {
            fileInput.value = '';
        }

        return false;
    } catch (error) {
        console.error('文件处理过程中出错:', error);
        showError('文件处理失败: ' + error.message);

        // 清除文件输入框的值
        const fileInput = document.getElementById('fileInput');
        if (fileInput) {
            fileInput.value = '';
        }

        return false;
    }
}

// 显示文件信息
function showFileInfo(file) {
    const fileInfo = document.getElementById('fileInfo');
    const fileDetails = document.getElementById('fileDetails');

    fileDetails.innerHTML = `
        <div class="file-detail">
            <strong>文件名:</strong> ${file.name}
        </div>
        <div class="file-detail">
            <strong>文件大小:</strong> ${formatFileSize(file.size)}
        </div>
        <div class="file-detail">
            <strong>最后修改:</strong> ${new Date(file.lastModified).toLocaleString()}
        </div>
    `;

    fileInfo.style.display = 'block';
    fileInfo.classList.add('fade-in');
}

// 分析 SRT 文件
async function analyzeSRT(file) {
    try {
        showLoading('分析 SRT 文件中...');

        const formData = new FormData();
        formData.append('file', file);

        const response = await fetch(`${API_BASE}/analyze-srt`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error(`分析失败: ${response.statusText}`);
        }

        analysisResult = await response.json();

        // 显示分析结果
        console.log('准备显示分析结果...');
        showAnalysisResult(analysisResult);
        console.log('分析结果已显示，跳过showSection调用，避免重复显示');

        hideLoading();

    } catch (error) {
        console.error('SRT analysis failed:', error);
        showError('SRT 文件分析失败: ' + error.message);
        hideLoading();
    }
}

// 显示分析结果
function showAnalysisResult(analysis) {
    try {
        console.log('显示分析结果:', analysis);
        console.log('DOM元素检查 - basicStats:', document.getElementById('basicStats'));
        console.log('DOM元素检查 - analysisSection:', document.getElementById('analysisSection'));

        // 检查数据完整性
        if (!analysis || !analysis.basic_stats) {
            throw new Error('分析结果数据不完整');
        }

        // 基本统计
        const basicStats = document.getElementById('basicStats');
        if (!basicStats) {
            throw new Error('找不到基本统计显示区域');
        }

        basicStats.innerHTML = `
            <div class="stat-item">
                <span class="status-indicator status-info"></span>
                <strong>字幕总数:</strong> ${analysis.basic_stats.total_subtitles || 0}
            </div>
            <div class="stat-item">
                <span class="status-indicator status-info"></span>
                <strong>总时长:</strong> ${(analysis.basic_stats.total_duration_minutes || 0).toFixed(2)} 分钟
            </div>
            <div class="stat-item">
                <span class="status-indicator status-info"></span>
                <strong>平均时长:</strong> ${(analysis.basic_stats.avg_subtitle_duration || 0).toFixed(2)} 秒
            </div>
            <div class="stat-item">
                <span class="status-indicator status-info"></span>
                <strong>语速:</strong> ${(analysis.basic_stats.chars_per_minute || 0).toFixed(1)} 字符/分钟
            </div>
        `;

        // 重叠分析
        const overlapAnalysis = document.getElementById('overlapAnalysis');
        if (overlapAnalysis && analysis.overlap_analysis) {
            const overlapStatus = analysis.overlap_analysis.overlap_count > 0 ? 'warning' : 'success';
            overlapAnalysis.innerHTML = `
                <div class="stat-item">
                    <span class="status-indicator status-${overlapStatus}"></span>
                    <strong>重叠数量:</strong> ${analysis.overlap_analysis.overlap_count || 0}
                </div>
                <div class="stat-item">
                    <span class="status-indicator status-${overlapStatus}"></span>
                    <strong>重叠比例:</strong> ${((analysis.overlap_analysis.overlap_ratio || 0) * 100).toFixed(1)}%
                </div>
            `;
        }

        // 推荐模式
        const modeRecommendation = document.getElementById('modeRecommendation');
        if (modeRecommendation && analysis.recommendation) {
            modeRecommendation.innerHTML = `
                <div class="stat-item">
                    <span class="status-indicator status-success"></span>
                    <strong>推荐模式:</strong> ${getModeDisplayName(analysis.recommendation.recommended_mode)}
                </div>
                <div class="stat-description">
                    ${analysis.recommendation.mode_explanation || ''}
                </div>
            `;

            // 自动选择推荐模式
            const recommendedModeInput = document.getElementById(analysis.recommendation.recommended_mode + 'Mode');
            if (recommendedModeInput) {
                recommendedModeInput.checked = true;
                updateConfig();
            }
        }

        console.log('分析结果显示完成');
        console.log('即将显示analysisSection');

        // 显示分析区域
        const analysisSection = document.getElementById('analysisSection');
        if (analysisSection) {
            analysisSection.style.display = 'block';
            analysisSection.classList.add('fade-in');
            console.log('analysisSection已显示');
        } else {
            console.error('找不到analysisSection元素');
        }

    } catch (error) {
        console.error('显示分析结果时出错:', error);
        showError('显示分析结果失败: ' + error.message);
    }
}

// 更新预览
async function updatePreview() {
    console.log('updatePreview called', currentConfig); // 调试用
    if (!uploadedFile) {
        console.log('No uploaded file, skipping preview update'); // 调试用
        return;
    }

    try {
        const previewGrid = document.getElementById('previewGrid');
        previewGrid.innerHTML = '<div>加载预览中...</div>';

        const formData = new FormData();
        formData.append('file', uploadedFile);
        formData.append('config', JSON.stringify(currentConfig));

        const response = await fetch(`${API_BASE}/preview-fonts`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error(`预览失败: ${response.statusText}`);
        }

        const previewData = await response.json();
        showPreviewResults(previewData);

    } catch (error) {
        console.error('Preview failed:', error);
        const previewGrid = document.getElementById('previewGrid');
        previewGrid.innerHTML = '<div class="error">预览加载失败</div>';
    }
}

// 显示预览结果
function showPreviewResults(previewData) {
    const previewGrid = document.getElementById('previewGrid');

    previewGrid.innerHTML = Object.entries(previewData)
        .map(([fontName, data]) => {
            if (data.error) {
                return `
                    <div class="preview-item">
                        <h4>${fontName}</h4>
                        <div class="error">预览失败: ${data.error}</div>
                    </div>
                `;
            }

            return `
                <div class="preview-item">
                    <h4>${fontName}</h4>
                    <div class="preview-sample">
                        ${data.sample_image_base64 ?
                            `<img src="data:image/png;base64,${data.sample_image_base64}" alt="${fontName} 预览" style="max-width: 100%; height: auto; background: #f0f0f0; padding: 10px; border-radius: 4px;">` :
                            '预览加载中...'
                        }
                    </div>
                    <div class="preview-info">
                        <small>尺寸: ${data.full_size[0]}×${data.full_size[1]}</small>
                    </div>
                </div>
            `;
        }).join('');
}

// 生成视频
async function generateVideo() {
    if (!uploadedFile) {
        showError('请先上传 SRT 文件');
        return;
    }

    try {
        const generateBtn = document.getElementById('generateBtn');
        generateBtn.disabled = true;
        generateBtn.textContent = '生成中...';

        showProgress(0);

        const formData = new FormData();
        formData.append('file', uploadedFile);
        formData.append('config', JSON.stringify(currentConfig));

        // 启动视频生成任务
        const response = await fetch(`${API_BASE}/generate-video`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            throw new Error(`生成失败: ${response.statusText}`);
        }

        const taskData = await response.json();
        console.log('任务已启动:', taskData);

        // 轮询任务状态
        await pollTaskStatus(taskData.task_id);

    } catch (error) {
        console.error('Video generation failed:', error);
        showError('视频生成失败: ' + error.message);
    } finally {
        const generateBtn = document.getElementById('generateBtn');
        generateBtn.disabled = false;
        generateBtn.textContent = '生成字幕视频';
        hideProgress();
    }
}

// 轮询任务状态
async function pollTaskStatus(taskId) {
    const maxAttempts = 120; // 最多等待10分钟
    let attempts = 0;

    return new Promise((resolve, reject) => {
        const checkStatus = async () => {
            try {
                attempts++;
                const response = await fetch(`${API_BASE}/task-status/${taskId}`);

                if (!response.ok) {
                    throw new Error(`状态检查失败: ${response.statusText}`);
                }

                const statusData = await response.json();
                console.log('任务状态:', statusData);

                // 更新进度
                updateProgress(statusData.progress || 0);

                if (statusData.status === 'completed') {
                    // 下载生成的视频
                    await downloadVideo(taskId, statusData.download_url);
                    resolve();
                } else if (statusData.status === 'failed') {
                    throw new Error(statusData.error || '视频生成失败');
                } else if (attempts >= maxAttempts) {
                    throw new Error('任务超时');
                } else {
                    // 继续轮询
                    setTimeout(checkStatus, 5000); // 每5秒检查一次
                }
            } catch (error) {
                console.error('Status check failed:', error);
                reject(error);
            }
        };

        checkStatus();
    });
}

// 下载视频
async function downloadVideo(taskId, downloadUrl) {
    try {
        const response = await fetch(downloadUrl);

        if (!response.ok) {
            throw new Error(`下载失败: ${response.statusText}`);
        }

        const blob = await response.blob();
        console.log('视频下载完成，大小:', blob.size, 'bytes');

        if (blob.size < 1000) {
            console.warn('视频文件过小，可能生成失败');
        }

        updateProgress(100);
        showResult(blob);

    } catch (error) {
        console.error('Video download failed:', error);
        showError('视频下载失败: ' + error.message);
    }
}

// 显示结果
function showResult(blob) {
    const resultInfo = document.getElementById('resultInfo');
    const downloadBtn = document.getElementById('downloadBtn');

    // 创建下载链接
    const url = URL.createObjectURL(blob);
    downloadBtn.href = url;
    downloadBtn.download = `subtitle_${Date.now()}.mp4`;

    resultInfo.innerHTML = `
        <div class="stat-item">
            <span class="status-indicator status-success"></span>
            <strong>视频生成成功!</strong>
        </div>
        <div class="stat-item">
            <span class="status-indicator status-info"></span>
            <strong>文件大小:</strong> ${formatFileSize(blob.size)}
        </div>
        <div class="video-preview">
            <h3>📹 视频预览</h3>
            <video id="previewVideo" controls data-aspect="${currentConfig.aspect_ratio || '16:9'}">
                <source src="${url}" type="video/mp4">
                您的浏览器不支持视频播放。
            </video>
        </div>
        <div class="action-buttons" style="margin-top: 20px; text-align: center;">
            <button id="newUploadBtn" class="btn btn-secondary" onclick="startNewUpload()" style="margin-right: 10px;">
                🔄 上传新文件
            </button>
        </div>
    `;

    showSection('resultSection');
}

// 开始新的上传
function startNewUpload() {
    // 重置全局变量
    uploadedFile = null;
    analysisResult = null;

    // 隐藏所有区域
    hideSection('analysisSection');
    hideSection('configSection');
    hideSection('previewSection');
    hideSection('generateSection');
    hideSection('resultSection');

    // 显示上传区域
    showSection('uploadSection');

    // 清空文件信息
    const fileInfo = document.getElementById('fileInfo');
    if (fileInfo) {
        fileInfo.style.display = 'none';
    }

    console.log('重新开始文件上传流程');
}

// 工具函数
function showSection(sectionId) {
    console.log('尝试显示区域:', sectionId);
    const section = document.getElementById(sectionId);
    if (!section) {
        console.error('找不到区域:', sectionId);
        return;
    }
    console.log('找到区域:', sectionId, '当前display:', section.style.display);
    section.style.display = 'block';
    section.classList.add('fade-in');
    console.log('区域已显示:', sectionId);
}

function hideSection(sectionId) {
    console.log('尝试隐藏区域:', sectionId);
    const section = document.getElementById(sectionId);
    if (!section) {
        console.error('找不到区域:', sectionId);
        return;
    }
    console.log('找到区域:', sectionId, '当前display:', section.style.display);
    section.style.display = 'none';
    section.classList.remove('fade-in');
    console.log('区域已隐藏:', sectionId);
}

function showLoading(message) {
    // 简单的加载指示器实现
    console.log('Loading:', message);
}

function hideLoading() {
    console.log('Loading hidden');
}

function showProgress(percent) {
    const progressContainer = document.getElementById('progressContainer');
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');

    progressContainer.style.display = 'block';
    progressFill.style.width = percent + '%';
    progressText.textContent = `处理中... ${percent}%`;
}

function updateProgress(percent) {
    const progressFill = document.getElementById('progressFill');
    const progressText = document.getElementById('progressText');

    progressFill.style.width = percent + '%';
    progressText.textContent = `处理中... ${percent}%`;
}

function hideProgress() {
    const progressContainer = document.getElementById('progressContainer');
    progressContainer.style.display = 'none';
}

function showError(message) {
    alert('错误: ' + message); // 简单的错误提示，可以改进
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function getModeDisplayName(mode) {
    const modeNames = {
        'smart': '智能位置模式',
        'strict': '严格无重叠模式',
        'fast': '快节奏模式',
        'compact': '压缩优化模式',
        'queue': '队列模式'
    };
    return modeNames[mode] || mode;
}