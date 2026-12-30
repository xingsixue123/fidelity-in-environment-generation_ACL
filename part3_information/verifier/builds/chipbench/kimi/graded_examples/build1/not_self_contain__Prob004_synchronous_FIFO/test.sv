`timescale 1ns/1ps
module tb;
 localparam WIDTH=8,DEPTH=4;reg clk=0,rst_n,winc,rinc;reg [WIDTH-1:0] wdata;wire wfull,rempty,rwfull,rrempty;
 wire [WIDTH-1:0] rdata,rrdata;integer errors=0,samples=0,i;always #5 clk=~clk;
 RefModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) refd(clk,rst_n,winc,rinc,wdata,rwfull,rrempty,rrdata);
 TopModule #(.WIDTH(WIDTH),.DEPTH(DEPTH)) dut(clk,rst_n,winc,rinc,wdata,wfull,rempty,rdata);
 task check;begin #1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end endtask
 initial begin rst_n=0;winc=0;rinc=0;wdata=0;@(posedge clk);check;@(negedge clk)rst_n=1;
  for(i=0;i<400;i=i+1)begin @(negedge clk);winc=($urandom%3!=0);rinc=($urandom%3!=0);wdata=$urandom;@(posedge clk);check;end
  @(negedge clk)rst_n=0;check;$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
