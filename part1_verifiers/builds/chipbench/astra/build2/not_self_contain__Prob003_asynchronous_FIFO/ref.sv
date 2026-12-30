`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule #(parameter WIDTH=8, DEPTH=16)(
    input wire wclk,
    input wire rclk,
    input wire wrstn,
    input wire rrstn,
    input wire winc,
    input wire rinc,
    input wire [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output reg [WIDTH-1:0] rdata
);
localparam AW=$clog2(DEPTH);
reg [WIDTH-1:0] mem[0:DEPTH-1];
reg [AW:0] wp,rp,wgray,rgray,rs1,rs2,ws1,ws2;
function [AW:0] ungray(input [AW:0] g);integer b;begin ungray[AW]=g[AW];for(b=AW-1;b>=0;b=b-1)ungray[b]=ungray[b+1]^g[b];end endfunction
wire [AW:0] sr=ungray(rs2),sw=ungray(ws2);
always @* begin wfull=(wp[AW]!=sr[AW] && wp[AW-1:0]==sr[AW-1:0]);rempty=(rp==sw);end
always @(posedge wclk or negedge wrstn)if(!wrstn)begin wp<=0;wgray<=0;rs1<=0;rs2<=0;end
else begin
rs1<=rgray;rs2<=rs1;wgray<=wp^(wp>>1);
if(winc && !wfull)begin mem[wp[AW-1:0]]<=wdata;wp<=wp+1'b1;end
end
always @(posedge rclk or negedge rrstn)if(!rrstn)begin rp<=0;rgray<=0;ws1<=0;ws2<=0;end
else begin
ws1<=wgray;ws2<=ws1;rgray<=rp^(rp>>1);
if(rinc && !rempty)begin rdata<=mem[rp[AW-1:0]];rp<=rp+1'b1;end
end
endmodule
