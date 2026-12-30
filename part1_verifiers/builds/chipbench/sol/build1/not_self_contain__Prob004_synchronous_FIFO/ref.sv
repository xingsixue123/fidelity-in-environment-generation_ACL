module RefModule #(parameter WIDTH=8, DEPTH=16)(input clk, input rst_n, input winc, input rinc, input [WIDTH-1:0] wdata, output wire wfull, output wire rempty, output reg [WIDTH-1:0] rdata);


localparam AW=$clog2(DEPTH);
reg [WIDTH-1:0] mem[0:DEPTH-1];

reg [AW-1:0] wp,rp;
integer count;
wire take_r=rinc&&count>0;
wire take_w=winc&&(count<DEPTH||take_r);
assign wfull=count==DEPTH;
assign rempty=count==0;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin wp<=0;rp<=0;count<=0;rdata<=0;end
 else begin
  if(take_w) begin mem[wp]<=wdata;wp<=wp==DEPTH-1?0:wp+1'b1;end
  if(take_r) begin rdata<=mem[rp];rp<=rp==DEPTH-1?0:rp+1'b1;end
  case({take_w,take_r}) 2'b10:count<=count+1;2'b01:count<=count-1;endcase
 end
end
endmodule
