module RefModule #(parameter DEPTH=16, parameter WIDTH=8)(
input wire clk,
input wire rst_n,
input wire winc,
input wire rinc,
input wire  [WIDTH-1:0] wdata,
output wire wfull, output wire rempty, output reg [WIDTH-1:0] rdata);
integer wp,rp,count;
reg [WIDTH-1:0] mem[0:DEPTH-1];
assign wfull=(count==DEPTH);assign rempty=(count==0);
always @(posedge clk or negedge rst_n)
if(!rst_n) begin wp<=0;rp<=0;count<=0;end
else begin
if(winc && !wfull) begin mem[wp]<=wdata;wp<=wp==DEPTH-1?0:wp+1;end
if(rinc && !rempty) begin rdata<=mem[rp];rp<=rp==DEPTH-1?0:rp+1;end
case({winc && !wfull,rinc && !rempty})
2'b10:count<=count+1;
2'b01:count<=count-1;
endcase
end
endmodule
