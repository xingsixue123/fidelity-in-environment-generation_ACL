module RefModule #(parameter WIDTH=8, DEPTH=16)(input wclk, input rclk, input wrstn, input rrstn, input winc, input rinc, input [WIDTH-1:0] wdata, output wire wfull, output wire rempty, output reg [WIDTH-1:0] rdata);


localparam AW=$clog2(DEPTH);
reg [WIDTH-1:0] mem[0:DEPTH-1];
reg [AW:0] wp,rp,ws1,ws2,rs1,rs2;

assign wfull=(wp=={~rs2[AW],rs2[AW-1:0]});
assign rempty=(rp==ws2);
always @(posedge wclk or negedge wrstn) begin
 if(!wrstn) begin wp<=0;rs1<=0;rs2<=0;end
 else begin
  rs1<=rp;rs2<=rs1;
  if(winc&&!wfull) begin mem[wp[AW-1:0]]<=wdata;wp<=wp+1;end
 end
end
always @(posedge rclk or negedge rrstn) begin
 if(!rrstn) begin rp<=0;ws1<=0;ws2<=0;rdata<=0;end
 else begin
  ws1<=wp;ws2<=ws1;
  if(rinc&&!rempty) begin rdata<=mem[rp[AW-1:0]];rp<=rp+1;end
 end
end
endmodule
