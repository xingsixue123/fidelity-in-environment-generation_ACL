// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input clk,
    input rst_n,
    input winc,
    input rinc,
    input  [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output reg  [WIDTH-1:0] rdata
);
integer wp,rp,count;reg [WIDTH-1:0] mem[0:DEPTH-1];
 always @* begin wfull=(count==DEPTH);rempty=(count==0);end
 always @(posedge clk or negedge rst_n)if(!rst_n)begin wp<=0;rp<=0;count<=0;end else begin
 if(winc&&!wfull)begin mem[wp]<=wdata;wp<=(wp+1)%DEPTH;end
 if(rinc&&!rempty)begin rdata<=mem[rp];rp<=(rp+1)%DEPTH;end
 case({(winc&&!wfull),(rinc&&!rempty)})2'b10:count<=count+1;2'b01:count<=count-1;endcase end
endmodule
