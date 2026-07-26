# routes/papers.py
from fastapi import APIRouter, HTTPException, BackgroundTasks
from services.paper_downloader import PaperDownloadService
from services.doctags_converter import DocTagsConverter
from models.downloaded_paper import DownloadedPaperDB

router = APIRouter(prefix="/api/papers", tags=["papers"])
downloader = PaperDownloadService()
converter = DocTagsConverter()

@router.post("/download")
async def download_paper(
    paper_id: str,
    paper_url: str,
    paper_metadata: Dict,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Endpoint for download button click
    Triggers background task to download and convert
    """
    try:
        # Create pending record
        db_paper = DownloadedPaperDB(
            id=paper_id,
            title=paper_metadata.get('title'),
            authors=paper_metadata.get('authors', []),
            source_url=paper_url,
            status="downloading",
            download_date=datetime.utcnow()
        )
        db.add(db_paper)
        db.commit()
        
        # Add background task
        background_tasks.add_task(
            process_paper,
            paper_id=paper_id,
            paper_url=paper_url,
            paper_metadata=paper_metadata
        )
        
        return {
            "status": "processing",
            "paper_id": paper_id,
            "message": "Paper download started"
        }
    
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

async def process_paper(
    paper_id: str,
    paper_url: str,
    paper_metadata: Dict,
    db: Session = Depends(get_db)
):
    """Background task: Download → Convert → Save"""
    try:
        # 1. Download
        pdf_path = downloader.download_paper(paper_url, paper_id)
        
        # 2. Convert to DocTags
        doctags = converter.convert_to_doctags(pdf_path, paper_metadata)
        
        # 3. Save to database
        db_paper = db.query(DownloadedPaperDB).filter(
            DownloadedPaperDB.id == paper_id
        ).first()
        
        db_paper.content = doctags.content
        db_paper.abstract = doctags.abstract
        db_paper.tags = doctags.tags
        db_paper.doctags_data = doctags.dict()
        db_paper.file_path = pdf_path
        db_paper.status = "completed"
        db_paper.updated_at = datetime.utcnow()
        
        db.commit()
        
    except Exception as e:
        db_paper.status = "error"
        db_paper.error_message = str(e)
        db.commit()