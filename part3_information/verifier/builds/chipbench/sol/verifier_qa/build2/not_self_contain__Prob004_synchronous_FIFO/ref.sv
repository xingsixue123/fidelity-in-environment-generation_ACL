module RefModule(clk,rst_n,winc,rinc,wdata,wfull,rempty,rdata);
input clk;input rst_n;input winc;input rinc;input [WIDTH-1:0] wdata;
output wfull;output rempty;output [WIDTH-1:0] rdata;
parameter WIDTH=8,DEPTH=16; localparam AW=$clog2(DEPTH); reg [AW:0] wp,rp; wire wfull=(wp[AW]!=rp[AW]) && (wp[AW-1:0]==rp[AW-1:0]); wire rempty=wp==rp; wire wgo=winc&&!wfull&&rst_n, rgo=rinc&&!rempty&&rst_n; wire [WIDTH-1:0] rdata; dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) mem(.wclk(clk),.wenc(wgo),.waddr(wp[AW-1:0]),.wdata(wdata),.rclk(clk),.renc(rgo),.raddr(rp[AW-1:0]),.rdata(rdata)); always @(posedge clk or negedge rst_n) if(!rst_n) begin wp<=0; rp<=0; end else begin if(wgo) wp<=wp+1'b1; if(rgo) rp<=rp+1'b1; end
endmodule
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata); reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1]; always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata; always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr]; endmodule
