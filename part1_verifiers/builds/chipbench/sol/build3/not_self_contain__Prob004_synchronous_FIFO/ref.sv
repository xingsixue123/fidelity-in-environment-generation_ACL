module RefModule #(parameter WIDTH=8, parameter DEPTH=16)(clk,rst_n,winc,rinc,wdata,wfull,rempty,rdata);
input wire clk;
input wire rst_n;
input wire winc;
input wire rinc;
input wire [WIDTH-1:0] wdata;
output wire wfull;
output wire rempty;
output reg [WIDTH-1:0] rdata;
localparam AW=$clog2(DEPTH);reg [WIDTH-1:0] mem[0:DEPTH-1];reg [AW-1:0] wp,rp;reg [AW:0] count;assign wfull=count==DEPTH;assign rempty=count==0;wire rd=rinc&&!rempty;wire wr=winc&&(!wfull||rd);always @(posedge clk or negedge rst_n)if(!rst_n)begin wp<=0;rp<=0;count<=0;rdata<=0;end else begin if(wr)begin mem[wp]<=wdata;wp<=wp==DEPTH-1?0:wp+1'b1;end if(rd)begin rdata<=mem[rp];rp<=rp==DEPTH-1?0:rp+1'b1;end case({wr,rd})2'b10:count<=count+1'b1;2'b01:count<=count-1'b1;endcase end
endmodule
