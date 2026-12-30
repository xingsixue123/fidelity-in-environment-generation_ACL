module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,
 input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
 always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
 always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module RefModule #(parameter WIDTH=8,DEPTH=16)(input clk,rst_n,winc,rinc,input [WIDTH-1:0] wdata,
 output wfull,rempty,output [WIDTH-1:0] rdata);
 localparam AW=$clog2(DEPTH);reg [AW:0] waddr,raddr;
 wire [AW-1:0] next_wlow=(waddr[AW-1:0]==DEPTH-1)?0:waddr[AW-1:0]+1;
 wire [AW-1:0] next_rlow=(raddr[AW-1:0]==DEPTH-1)?0:raddr[AW-1:0]+1;
 always @(posedge clk or negedge rst_n)begin
  if(!rst_n)begin waddr<=0;raddr<=0;end
  else begin
   if(winc&&!wfull)waddr<={(waddr[AW-1:0]==DEPTH-1)?~waddr[AW]:waddr[AW],next_wlow};
   if(rinc&&!rempty)raddr<={(raddr[AW-1:0]==DEPTH-1)?~raddr[AW]:raddr[AW],next_rlow};
  end
 end
 wire [AW:0] used=(waddr[AW]==raddr[AW])?waddr[AW-1:0]-raddr[AW-1:0]:waddr[AW-1:0]+DEPTH-raddr[AW-1:0];
 assign rempty=(used==0);assign wfull=(used==DEPTH);
 dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(.wclk(clk),.wenc(winc&&!wfull),.waddr(waddr[AW-1:0]),.wdata(wdata),
  .rclk(clk),.renc(rinc&&!rempty),.raddr(raddr[AW-1:0]),.rdata(rdata));
endmodule
