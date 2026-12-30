`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,winc,rinc; reg [7:0] wdata; wire wf1,wf2,re1,re2; wire [7:0] rd1,rd2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf1),.rempty(re1),.rdata(rd1));
    TopModule d(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wf2),.rempty(re2),.rdata(rd2));
    always @(posedge clk) begin #1; samples=samples+1; if({wf1,re1,rd1}!=={wf2,re2,rd2}) begin errors=errors+1; if(errors<8) $display("bad t=%0t ref=%b%b%h dut=%b%b%h",$time,wf1,re1,rd1,wf2,re2,rd2); end end
    always @(negedge rst_n) begin #1; samples=samples+1; if({wf1,re1,rd1}!=={wf2,re2,rd2}) errors=errors+1; end
    initial begin
        rst_n=0; winc=0; rinc=0; wdata=0; repeat(3) @(negedge clk); rst_n=1;
        for(i=0;i<24;i=i+1) begin @(negedge clk); winc=1; rinc=0; wdata=8'h10+i; end
        @(negedge clk); winc=0; rinc=1;
        repeat(8) @(negedge clk); rinc=0;
        for(i=0;i<40;i=i+1) begin @(negedge clk); winc=$urandom; rinc=$urandom; wdata=$urandom; end
        for(i=0;i<30;i=i+1) begin @(negedge clk); winc=0; rinc=1; end
        @(negedge clk); rinc=0; repeat(8) @(negedge clk);
        for(i=0;i<200;i=i+1) begin @(negedge clk); winc=$urandom; rinc=$urandom; wdata=$urandom; end
        @(negedge clk); rst_n=0; repeat(2) @(negedge clk); rst_n=1; repeat(10) @(negedge clk); $finish;
    end
    initial begin #50000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule

module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) begin
if(wenc)
RAM_MEM[waddr] <= wdata;
end
always @(posedge rclk) begin
if(renc)
rdata <= RAM_MEM[raddr];
end
endmodule
