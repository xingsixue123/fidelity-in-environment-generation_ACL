module RefModule #(parameter DEPTH=16, parameter WIDTH=8)(
input wire wclk,
input wire rclk,
input wire wrstn,
input wire rrstn,
input wire winc,
input wire rinc,
input wire  [WIDTH-1:0] wdata,
output wire wfull, output wire rempty, output reg [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);
reg [AW:0] wp,rp,wpub,rpub,rs1,rs2,ws1,ws2;
reg [WIDTH-1:0] mem[0:DEPTH-1];
assign wfull=(wp == (rs2 ^ DEPTH));
assign rempty=(rp==ws2);
always @(posedge wclk or negedge wrstn)
if(!wrstn) begin wp<=0;wpub<=0;rs1<=0;rs2<=0;end
else begin
wpub<=wp;rs1<=rpub;rs2<=rs1;
if(winc && !wfull) begin mem[wp[AW-1:0]]<=wdata;wp<=wp+1'b1;end
end
always @(posedge rclk or negedge rrstn)
if(!rrstn) begin rp<=0;rpub<=0;ws1<=0;ws2<=0;end
else begin
rpub<=rp;ws1<=wpub;ws2<=ws1;
if(rinc && !rempty) begin rdata<=mem[rp[AW-1:0]];rp<=rp+1'b1;end
end
endmodule
