// Reads only a verified window in memory. Outputs the selected data-free test area as a PNG.
// Arguments are crop x,y,width,height then optional cover rectangles in original pixels.
import Foundation
import ImageIO
import CoreGraphics
let ar = CommandLine.arguments.dropFirst().compactMap { Int($0) }
guard ar.count >= 4, ar.count % 4 == 0 else {exit(1)}
let data=FileHandle.standardInput.readDataToEndOfFile()
guard let src=CGImageSourceCreateWithData(data as CFData,nil),
      let im=CGImageSourceCreateImageAtIndex(src,0,nil),
      ar[0] >= 0, ar[1] >= 0, ar[2] > 0, ar[3] > 0, ar[0]+ar[2] <= im.width, ar[1]+ar[3] <= im.height,
      let cut=im.cropping(to:CGRect(x:ar[0],y:ar[1],width:ar[2],height:ar[3])),
      let ctx=CGContext(data:nil,width:ar[2],height:ar[3],bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)
else {exit(2)}
ctx.draw(cut,in:CGRect(x:0,y:0,width:ar[2],height:ar[3]))
ctx.setFillColor(red:0.32,green:0.34,blue:0.38,alpha:1)
for i in stride(from:4,to:ar.count,by:4) {
    ctx.fill(CGRect(x:ar[i]-ar[0],y:ar[1]+ar[3]-ar[i+1]-ar[i+3],width:ar[i+2],height:ar[i+3]))
}
let result=NSMutableData()
guard let img=ctx.makeImage(),let dest=CGImageDestinationCreateWithData(result as CFMutableData,"public.png" as CFString,1,nil) else {exit(3)}
CGImageDestinationAddImage(dest,img,nil)
guard CGImageDestinationFinalize(dest) else {exit(4)}
FileHandle.standardOutput.write(result as Data)
