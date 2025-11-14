"""Equipment enricher for extracting kitchen equipment from recipe instructions."""

from typing import List, Dict, Any, Set
import re

from src.enrichers.base import BaseEnricher
from src.config import get_settings
from src.logging_config import get_logger
from src.metrics import track_enrichment_operation, get_metrics_client

logger = get_logger(__name__)


class EquipmentEnricher(BaseEnricher):
    """Enricher that extracts kitchen equipment and utensils from recipe instructions."""

    # Comprehensive list of common kitchen equipment and utensils
    EQUIPMENT_KEYWORDS = {
        # Cookware
        "pan", "skillet", "frying pan", "saucepan", "pot", "stockpot", "dutch oven",
        "wok", "griddle", "grill", "roasting pan", "baking dish", "casserole dish",
        
        # Bakeware
        "baking sheet", "cookie sheet", "sheet pan", "baking pan", "cake pan",
        "muffin tin", "loaf pan", "pie dish", "pie pan", "tart pan", "springform pan",
        "bundt pan", "ramekin", "ramekins",
        
        # Bowls and Containers
        "bowl", "mixing bowl", "large bowl", "medium bowl", "small bowl",
        
        # Utensils
        "spoon", "wooden spoon", "slotted spoon", "ladle", "spatula", "turner",
        "whisk", "fork", "knife", "tongs", "peeler", "grater", "zester",
        "can opener", "bottle opener", "corkscrew",
        
        # Cutting Tools
        "chef's knife", "paring knife", "bread knife", "cleaver", "kitchen shears",
        "scissors", "cutting board", "chopping board",
        
        # Measuring Tools
        "measuring cup", "measuring spoon", "measuring spoons", "kitchen scale",
        "thermometer", "meat thermometer", "candy thermometer", "timer",
        
        # Appliances
        "oven", "stove", "stovetop", "microwave", "toaster", "toaster oven",
        "blender", "food processor", "mixer", "stand mixer", "hand mixer",
        "immersion blender", "slow cooker", "pressure cooker", "instant pot",
        "rice cooker", "air fryer", "deep fryer",
        
        # Strainers and Sieves
        "colander", "strainer", "sieve", "fine-mesh strainer", "cheesecloth",
        "salad spinner",
        
        # Specialty Tools
        "rolling pin", "pastry brush", "basting brush", "meat mallet", "tenderizer",
        "mortar and pestle", "garlic press", "potato masher", "ricer",
        "mandoline", "spiralizer", "pizza cutter", "pizza stone",
        
        # Prep and Storage
        "plastic wrap", "aluminum foil", "foil", "parchment paper", "wax paper",
        "kitchen towel", "paper towels", "storage container",
        
        # Other Common Items
        "oven mitts", "pot holders", "apron", "cooling rack", "wire rack",
        "skewers", "kitchen twine", "piping bag", "pastry bag"
    }

    def __init__(self):
        """Initialize the equipment enricher."""
        settings = get_settings()
        super().__init__(enabled=settings.enable_equipment_enricher)
        
        self.metrics = get_metrics_client()
        
        # Create regex pattern for efficient matching
        self._compile_patterns()
        
        logger.info(
            "EquipmentEnricher initialized",
            extra={"equipment_count": len(self.EQUIPMENT_KEYWORDS)}
        )

    def _compile_patterns(self):
        """Compile regex patterns for equipment detection."""
        # Sort by length (longest first) to match "frying pan" before "pan"
        sorted_equipment = sorted(self.EQUIPMENT_KEYWORDS, key=len, reverse=True)
        
        # Create regex pattern with word boundaries
        # Match whole words only to avoid false positives
        pattern = r'\b(' + '|'.join(re.escape(eq) for eq in sorted_equipment) + r')s?\b'
        self.equipment_pattern = re.compile(pattern, re.IGNORECASE)
        
        logger.debug(
            "Equipment detection patterns compiled",
            extra={"pattern_count": len(sorted_equipment)}
        )

    def _extract_equipment_from_text(self, text: str) -> Set[str]:
        """Extract equipment mentions from text.
        
        Args:
            text: Recipe instructions or other text
            
        Returns:
            Set of detected equipment items (normalized)
        """
        if not text:
            return set()
        
        # Find all matches
        matches = self.equipment_pattern.findall(text)
        
        # Normalize: lowercase, remove trailing 's' if present
        equipment_set = set()
        for match in matches:
            normalized = match.lower().strip()
            # Remove plural 's' for consistency (e.g., "pans" -> "pan")
            if normalized.endswith('s') and len(normalized) > 2:
                # Check if the singular form is in our keywords
                singular = normalized[:-1]
                if singular in self.EQUIPMENT_KEYWORDS:
                    normalized = singular
            equipment_set.add(normalized)
        
        return equipment_set

    def _categorize_equipment(self, equipment: Set[str]) -> Dict[str, List[str]]:
        """Categorize equipment into types.
        
        Args:
            equipment: Set of equipment items
            
        Returns:
            Dictionary of categories with equipment lists
        """
        categories = {
            "cookware": [],
            "bakeware": [],
            "utensils": [],
            "appliances": [],
            "measuring_tools": [],
            "cutting_tools": [],
            "specialty_tools": [],
            "other": []
        }
        
        # Simple categorization based on keywords
        cookware_items = {"pan", "skillet", "pot", "wok", "griddle", "grill", "dutch oven"}
        bakeware_items = {"baking sheet", "cookie sheet", "cake pan", "muffin tin", "pie dish", "ramekin"}
        utensils_items = {"spoon", "spatula", "whisk", "fork", "tongs", "ladle"}
        appliances_items = {"oven", "stove", "microwave", "blender", "mixer", "processor", "cooker", "fryer"}
        measuring_items = {"measuring cup", "measuring spoon", "scale", "thermometer"}
        cutting_items = {"knife", "scissors", "shears", "cutting board", "peeler", "grater"}
        
        for item in equipment:
            categorized = False
            
            # Check each category
            if any(keyword in item for keyword in cookware_items):
                categories["cookware"].append(item)
                categorized = True
            elif any(keyword in item for keyword in bakeware_items):
                categories["bakeware"].append(item)
                categorized = True
            elif any(keyword in item for keyword in utensils_items):
                categories["utensils"].append(item)
                categorized = True
            elif any(keyword in item for keyword in appliances_items):
                categories["appliances"].append(item)
                categorized = True
            elif any(keyword in item for keyword in measuring_items):
                categories["measuring_tools"].append(item)
                categorized = True
            elif any(keyword in item for keyword in cutting_items):
                categories["cutting_tools"].append(item)
                categorized = True
            
            if not categorized:
                # Check for specialty tools
                specialty_items = {"rolling pin", "mortar", "pestle", "garlic press", 
                                  "pizza cutter", "mandoline", "spiralizer"}
                if any(keyword in item for keyword in specialty_items):
                    categories["specialty_tools"].append(item)
                else:
                    categories["other"].append(item)
        
        # Remove empty categories
        return {k: v for k, v in categories.items() if v}

    @track_enrichment_operation
    async def enrich(self, documents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enrich documents with extracted equipment information.
        
        Args:
            documents: List of recipe documents
            
        Returns:
            Documents with equipment fields added
        """
        enriched_documents = []
        
        for doc in documents:
            try:
                instructions = doc.get("instructions", "")
                
                if not instructions:
                    logger.warning(
                        f"No instructions found in document",
                        extra={"document_id": doc.get("id", "unknown")}
                    )
                    enriched_documents.append(doc)
                    continue
                
                # Extract equipment from instructions
                equipment_set = self._extract_equipment_from_text(instructions)
                
                # Also check title and description if available
                if "title" in doc:
                    equipment_set.update(self._extract_equipment_from_text(doc["title"]))
                if "description" in doc:
                    equipment_set.update(self._extract_equipment_from_text(doc["description"]))
                
                # Convert to sorted list for consistency
                equipment_list = sorted(list(equipment_set))
                
                # Categorize equipment
                equipment_categories = self._categorize_equipment(equipment_set)
                
                # Add enrichment data to document
                doc["equipment"] = equipment_list
                doc["equipment_count"] = len(equipment_list)
                doc["equipment_categories"] = equipment_categories
                
                enriched_documents.append(doc)
                
                logger.debug(
                    f"Extracted equipment for document",
                    extra={
                        "document_id": doc.get("id", "unknown"),
                        "equipment_count": len(equipment_list),
                        "equipment": equipment_list
                    }
                )
                
            except Exception as e:
                logger.error(
                    f"Failed to extract equipment from document: {str(e)}",
                    extra={
                        "document_id": doc.get("id", "unknown"),
                        "error": str(e)
                    }
                )
                # Keep the document without equipment enrichment
                enriched_documents.append(doc)
        
        self.metrics.track_count(
            "equipment_extracted",
            len(enriched_documents),
            {"enricher": "EquipmentEnricher"}
        )
        
        logger.info(
            f"Equipment extraction completed for {len(enriched_documents)} documents",
            extra={"document_count": len(enriched_documents)}
        )
        
        return enriched_documents

