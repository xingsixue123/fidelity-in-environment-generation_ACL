`timescale 1ns/1ps

module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
reg [WIDTH-1:0] RAM_MEM[0:DEPTH-1];
always @(posedge wclk) if(wenc) RAM_MEM[waddr]<=wdata;
always @(posedge rclk) if(renc) rdata<=RAM_MEM[raddr];
endmodule
module tb;
reg rst_n,winc,rinc; reg [7:0] wdata;
wire wfull_ref,wfull_dut;
wire rempty_ref,rempty_dut;
wire [7:0] rdata_ref,rdata_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.clk(clk),.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
TopModule dut(.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.clk(clk),.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
task sample;begin #1;samples=samples+1;if({wfull_ref,rempty_ref,rdata_ref} !== {wfull_dut,rempty_dut,rdata_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst_n=0; winc=0;rinc=0;wdata=0;
  #2 sample; repeat(2) tick; @(negedge clk);rst_n=1;
  for(i=0;i<1500;i=i+1) begin
    winc=$urandom;rinc=$urandom;wdata=$urandom;tick;@(negedge clk);
  end
  rst_n=0;#1 sample;$finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
