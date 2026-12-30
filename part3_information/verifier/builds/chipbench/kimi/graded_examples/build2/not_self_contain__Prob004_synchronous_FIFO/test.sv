`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,
 input[WIDTH-1:0]wdata,input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];endmodule
module tb;reg clk=0,rst_n,winc,rinc;reg[7:0]wdata;wire wfull,rempty;wire[7:0]rdata,rrdata;wire rwfull,rrempty;
integer errors=0,samples=0,i;reg seen=0;always #5 clk=~clk;
TopModule dut(clk,rst_n,winc,rinc,wdata,wfull,rempty,rdata);RefModule refm(clk,rst_n,winc,rinc,wdata,rwfull,rrempty,rrdata);
initial begin rst_n=0;winc=0;rinc=0;wdata=0;@(negedge clk);#1;samples=1;if({wfull,rempty}!=={rwfull,rrempty})errors=1;rst_n=1;
 for(i=0;i<800;i=i+1)begin winc=($urandom%3!=0);rinc=($urandom%3!=0);wdata=$urandom;if(i%211==0)rst_n=0;else rst_n=1;
  if(rinc&&!rempty)seen=1;@(posedge clk);#1;samples=samples+1;if({wfull,rempty}!=={rwfull,rrempty})errors=errors+1;
  if(seen&&rdata!==rrdata)errors=errors+1;@(negedge clk);end $finish;end
initial begin #25000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
