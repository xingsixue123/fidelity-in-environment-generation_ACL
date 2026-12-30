module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,
 input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(input wclk,rclk,wrstn,rrstn,winc,rinc,input [WIDTH-1:0] wdata,
 output wfull,rempty,output [WIDTH-1:0] rdata);
 localparam AW=$clog2(DEPTH);reg [AW:0] wb,rb,wptr,rptr,rptr_buff,rptr_sync,wptr_buff,wptr_sync;
 wire [AW:0] wg=wb^(wb>>1),rg=rb^(rb>>1);
 always @(posedge wclk or negedge wrstn)begin
  if(!wrstn)begin wb<=0;wptr<=0;rptr_buff<=0;rptr_sync<=0;end
  else begin if(winc&&!wfull)wb<=wb+1;wptr<=wg;rptr_buff<=rptr;rptr_sync<=rptr_buff;end
 end
 always @(posedge rclk or negedge rrstn)begin
  if(!rrstn)begin rb<=0;rptr<=0;wptr_buff<=0;wptr_sync<=0;end
  else begin if(rinc&&!rempty)rb<=rb+1;rptr<=rg;wptr_buff<=wptr;wptr_sync<=wptr_buff;end
 end
 assign wfull=(wg=={~rptr_sync[AW:AW-1],rptr_sync[AW-2:0]});
 assign rempty=(rg==wptr_sync);
 dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(.wclk(wclk),.wenc(winc&&!wfull),.waddr(wb[AW-1:0]),.wdata(wdata),
  .rclk(rclk),.renc(rinc&&!rempty),.raddr(rb[AW-1:0]),.rdata(rdata));
endmodule
