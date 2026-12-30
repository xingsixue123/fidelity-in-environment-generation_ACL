`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input wire clk,
    input wire rst_n,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] mem[0:DEPTH-1];integer wp,rp,used;
always @* begin wfull=(used==DEPTH);rempty=(used==0);end
always @(posedge clk or negedge rst_n)if(!rst_n)begin wp<=0;rp<=0;used<=0;end
else begin
if(winc && !wfull)begin mem[wp]<=wdata;wp<=(wp==DEPTH-1)?0:wp+1;end
if(rinc && !rempty)begin rdata<=mem[rp];rp<=(rp==DEPTH-1)?0:rp+1;end
case({(winc && !wfull),(rinc && !rempty)})2'b10:used<=used+1;2'b01:used<=used-1;endcase
end
endmodule
