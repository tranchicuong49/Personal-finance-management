import type { ComponentType } from "react";
import {
  Apple,
  Armchair,
  Award,
  Baby,
  Banknote,
  Bike,
  BookOpen,
  Briefcase,
  Bus,
  Cake,
  Camera,
  Car,
  ChefHat,
  Coffee,
  Coins,
  Compass,
  CreditCard,
  Droplets,
  Dumbbell,
  Film,
  Flame,
  Footprints,
  Fuel,
  Gamepad2,
  Gift,
  Glasses,
  GraduationCap,
  HandHeart,
  HeartPulse,
  Home,
  Hotel,
  IceCreamCone,
  Landmark,
  Languages,
  Laptop,
  Layers,
  Luggage,
  Music,
  Package,
  PawPrint,
  PenTool,
  PiggyBank,
  Pill,
  Pizza,
  Plane,
  Scissors,
  ShieldCheck,
  Shirt,
  ShoppingBag,
  ShoppingCart,
  Smartphone,
  Soup,
  Sparkles,
  Stethoscope,
  Tag,
  TrendingUp,
  Trophy,
  Users,
  Utensils,
  Wallet,
  Watch,
  Wifi,
  Wine,
  Wrench,
  Zap,
} from "lucide-react";

export interface IconSvgProps {
  className?: string;
}

/** Quả bóng thể thao (Bóng đá / Bóng rổ) nét mảnh chuẩn Lucide */
function BallIcon({ className }: IconSvgProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <circle cx="12" cy="12" r="9" />
      <polygon points="12 8.2 15.3 10.6 14 14.5 10 14.5 8.7 10.6" />
      <line x1="12" y1="8.2" x2="12" y2="3" />
      <line x1="15.3" y1="10.6" x2="20.4" y2="9.2" />
      <line x1="14" y1="14.5" x2="17.3" y2="19.2" />
      <line x1="10" y1="14.5" x2="6.7" y2="19.2" />
      <line x1="8.7" y1="10.6" x2="3.6" y2="9.2" />
    </svg>
  );
}

/** Vợt cầu lông / Tennis kèm quả cầu nét mảnh chuẩn Lucide */
function RacketIcon({ className }: IconSvgProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <ellipse
        cx="14.5"
        cy="9.5"
        rx="5.5"
        ry="6.5"
        transform="rotate(45 14.5 9.5)"
      />
      <line x1="9.8" y1="14.2" x2="3.5" y2="20.5" />
      <line x1="11.5" y1="6.5" x2="17.5" y2="12.5" />
      <line x1="17.5" y1="6.5" x2="11.5" y2="12.5" />
      <circle cx="6" cy="6.5" r="2" />
    </svg>
  );
}

/** Bơi lội / Hồ bơi nét mảnh chuẩn Lucide */
function SwimIcon({ className }: IconSvgProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <circle cx="16.5" cy="6.5" r="2" />
      <path d="M5 13l4.5-3.5 3.5 2 3-2.5" />
      <path d="M2 17c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0" />
      <path d="M2 20.5c1.5 1 3 1 4.5 0s3-1 4.5 0 3 1 4.5 0 3-1 4.5 0" />
    </svg>
  );
}

/** Xe máy / Xe tay ga nét mảnh chuẩn Lucide */
function ScooterIcon({ className }: IconSvgProps) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <circle cx="6" cy="17" r="3" />
      <circle cx="18" cy="17" r="3" />
      <path d="M9 17h5l2-7h-3" />
      <path d="M14 6h3l2 8" />
      <path d="M5 14h5l1-3H7z" />
    </svg>
  );
}

export interface CategoryIconOption {
  key: string;
  label: string;
  Icon: ComponentType<IconSvgProps>;
}

export interface CategoryIconGroup {
  id: string;
  label: string;
  shortLabel: string;
  icons: CategoryIconOption[];
}

export const CATEGORY_ICON_GROUPS: CategoryIconGroup[] = [
  {
    id: "finance",
    label: "Tài chính & Thu nhập",
    shortLabel: "Tài chính",
    icons: [
      { key: "banknote", label: "Tiền mặt / Lương", Icon: Banknote },
      { key: "coins", label: "Đồng xu / Thu khác", Icon: Coins },
      { key: "landmark", label: "Ngân hàng", Icon: Landmark },
      { key: "wallet", label: "Ví tiền", Icon: Wallet },
      { key: "credit-card", label: "Thẻ ngân hàng", Icon: CreditCard },
      { key: "piggy-bank", label: "Tiết kiệm", Icon: PiggyBank },
      { key: "trending-up", label: "Đầu tư & Tiền lãi", Icon: TrendingUp },
      { key: "briefcase", label: "Kinh doanh & Freelance", Icon: Briefcase },
      { key: "award", label: "Thưởng & Phụ cấp", Icon: Award },
    ],
  },
  {
    id: "food",
    label: "Ăn uống & Đồ uống",
    shortLabel: "Ăn uống",
    icons: [
      { key: "utensils", label: "Ăn uống / Bữa chính", Icon: Utensils },
      { key: "soup", label: "Bún phở / Nhà hàng", Icon: Soup },
      { key: "coffee", label: "Cà phê / Trà sữa", Icon: Coffee },
      { key: "pizza", label: "Đồ ăn nhanh", Icon: Pizza },
      { key: "chef-hat", label: "Đi chợ / Nấu ăn", Icon: ChefHat },
      { key: "apple", label: "Trái cây / Thực phẩm sạch", Icon: Apple },
      { key: "cake", label: "Bánh ngọt / Sinh nhật", Icon: Cake },
      { key: "ice-cream-cone", label: "Ăn vặt / Kem", Icon: IceCreamCone },
      { key: "wine", label: "Tiệc tùng / Liên hoan", Icon: Wine },
    ],
  },
  {
    id: "sports",
    label: "Thể thao & Vận động",
    shortLabel: "Thể thao",
    icons: [
      { key: "ball", label: "Bóng đá / Bóng rổ", Icon: BallIcon },
      { key: "racket", label: "Cầu lông / Tennis / Pickleball", Icon: RacketIcon },
      { key: "swim", label: "Bơi lội", Icon: SwimIcon },
      { key: "dumbbell", label: "Tập Gym / Thể hình", Icon: Dumbbell },
      { key: "footprints", label: "Chạy bộ", Icon: Footprints },
      { key: "bike", label: "Đạp xe", Icon: Bike },
      { key: "flame", label: "Yoga / Fitness", Icon: Flame },
      { key: "trophy", label: "Giải đấu / Sân tập", Icon: Trophy },
    ],
  },
  {
    id: "transport",
    label: "Di chuyển & Du lịch",
    shortLabel: "Di chuyển",
    icons: [
      { key: "scooter", label: "Xe máy", Icon: ScooterIcon },
      { key: "car", label: "Ô tô / Taxi", Icon: Car },
      { key: "fuel", label: "Đổ xăng / Sạc điện", Icon: Fuel },
      { key: "bus", label: "Xe buýt / Tàu điện", Icon: Bus },
      { key: "plane", label: "Máy bay / Chuyến bay", Icon: Plane },
      { key: "hotel", label: "Khách sạn / Homestay", Icon: Hotel },
      { key: "luggage", label: "Vali / Hành lý du lịch", Icon: Luggage },
      { key: "compass", label: "Dã ngoại / Khám phá", Icon: Compass },
    ],
  },
  {
    id: "home",
    label: "Nhà cửa & Hóa đơn",
    shortLabel: "Nhà cửa",
    icons: [
      { key: "home", label: "Nhà ở / Tiền trọ", Icon: Home },
      { key: "zap", label: "Hóa đơn Điện / Tiện ích", Icon: Zap },
      { key: "droplets", label: "Tiền Nước", Icon: Droplets },
      { key: "wifi", label: "Internet / Wifi", Icon: Wifi },
      { key: "smartphone", label: "Điện thoại / Viễn thông", Icon: Smartphone },
      { key: "armchair", label: "Nội thất / Gia dụng", Icon: Armchair },
      { key: "wrench", label: "Sửa chữa / Bảo trì", Icon: Wrench },
      { key: "shield-check", label: "Bảo hiểm / An ninh", Icon: ShieldCheck },
    ],
  },
  {
    id: "shopping",
    label: "Mua sắm & Làm đẹp",
    shortLabel: "Mua sắm",
    icons: [
      { key: "shopping-bag", label: "Mua sắm", Icon: ShoppingBag },
      { key: "shopping-cart", label: "Siêu thị / Tạp hóa", Icon: ShoppingCart },
      { key: "shirt", label: "Quần áo / Thời trang", Icon: Shirt },
      { key: "sparkles", label: "Mỹ phẩm / Làm đẹp", Icon: Sparkles },
      { key: "scissors", label: "Cắt tóc / Spa", Icon: Scissors },
      { key: "laptop", label: "Đồ công nghệ / Điện tử", Icon: Laptop },
      { key: "watch", label: "Đồng hồ / Trang sức", Icon: Watch },
      { key: "package", label: "Đặt hàng Online", Icon: Package },
    ],
  },
  {
    id: "health_edu",
    label: "Sức khỏe & Giáo dục",
    shortLabel: "Sức khỏe & Học",
    icons: [
      { key: "heart-pulse", label: "Sức khỏe / Khám bệnh", Icon: HeartPulse },
      { key: "pill", label: "Thuốc men", Icon: Pill },
      { key: "stethoscope", label: "Bệnh viện / Nha khoa", Icon: Stethoscope },
      { key: "graduation-cap", label: "Giáo dục / Học phí", Icon: GraduationCap },
      { key: "book-open", label: "Sách vở / Tài liệu", Icon: BookOpen },
      { key: "languages", label: "Ngoại ngữ / Khóa học", Icon: Languages },
      { key: "pen-tool", label: "Dụng cụ học tập", Icon: PenTool },
      { key: "glasses", label: "Kính mắt", Icon: Glasses },
    ],
  },
  {
    id: "family_fun",
    label: "Gia đình, Giải trí & Xã hội",
    shortLabel: "Giải trí & Khác",
    icons: [
      { key: "gift", label: "Quà tặng & Hiếu hỉ", Icon: Gift },
      { key: "users", label: "Gia đình / Bố mẹ", Icon: Users },
      { key: "baby", label: "Em bé / Con cái", Icon: Baby },
      { key: "paw-print", label: "Thú cưng", Icon: PawPrint },
      { key: "gamepad-2", label: "Giải trí & Chơi game", Icon: Gamepad2 },
      { key: "film", label: "Xem phim / Rạp chiếu", Icon: Film },
      { key: "music", label: "Âm nhạc / Sự kiện", Icon: Music },
      { key: "camera", label: "Nhiếp ảnh / Sở thích", Icon: Camera },
      { key: "hand-heart", label: "Từ thiện / Chia sẻ", Icon: HandHeart },
      { key: "layers", label: "Chi tiêu khác", Icon: Layers },
      { key: "tag", label: "Nhãn chung", Icon: Tag },
    ],
  },
];

const ICON_LOOKUP: Map<string, CategoryIconOption> = new Map(
  CATEGORY_ICON_GROUPS.flatMap((group) =>
    group.icons.map((opt) => [opt.key, opt] as const)
  )
);

export function getCategoryIconOption(iconKey?: string | null): CategoryIconOption {
  if (iconKey) {
    const found = ICON_LOOKUP.get(iconKey);
    if (found) return found;
  }
  return { key: "tag", label: "Nhãn chung", Icon: Tag };
}

export function CategoryIcon({
  icon,
  className = "h-4 w-4",
}: {
  icon?: string | null;
  className?: string;
}) {
  const { Icon } = getCategoryIconOption(icon);
  return <Icon className={className} />;
}
