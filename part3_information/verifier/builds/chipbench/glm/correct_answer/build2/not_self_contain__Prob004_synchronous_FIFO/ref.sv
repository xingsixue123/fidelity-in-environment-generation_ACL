module RefModule #(parameter WIDTH=8,DEPTH=16)(input clk,rst_n,winc,rinc,input [WIDTH-1:0] wdata,output wfull,rempty,output [WIDTH-1:0] rdata);
localparam AW=$clog2(DEPTH);reg [AW-1:0] wp,rp;reg [AW:0] count;wire we=winc&&!wfull, re=rinc&&!rempty;assign wfull=count==DEPTH;assign rempty=count==0;Ref_dual_port_RAM #(.DEPTH(DEPTH),.WIDTH(WIDTH)) ram(clk,we,wp,wdata,clk,re,rp,rdata);
always @(posedge clk or negedge rst_n)if(!rst_n)begin wp<=0;rp<=0;count<=0;end else begin if(we)wp<=wp==DEPTH-1?0:wp+1; if(re)rp<=rp==DEPTH-1?0:rp+1;case({we,re})2'b10:count<=count+1;2'b01:count<=count-1;endcase end endmodule


module Ref_dual_port_RAM #(
    parameter DEPTH = 16,
    parameter WIDTH = 8
) (
    input wclk,
    input wenc,
    input [$clog2(DEPTH)-1:0] waddr,
    input [WIDTH-1:0] wdata,
    input rclk,
    input renc,
    input [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] Ref_memory [0:DEPTH-1];
    always @(posedge wclk) begin
        if (wenc) Ref_memory[waddr] <= wdata;
    end
    always @(posedge rclk) begin
        if (renc) rdata <= Ref_memory[raddr];
    end
endmodule
