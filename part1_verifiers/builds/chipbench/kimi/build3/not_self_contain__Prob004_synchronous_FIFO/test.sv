`timescale 1ps/1ps
module tb;
  localparam WIDTH=8,DEPTH=16;logic clk=0,rst_n,winc,rinc;logic[WIDTH-1:0]wdata;
  wire wfull,rempty,rwfull,rrempty;wire[WIDTH-1:0]rdata,rrdata;integer errors=0,samples=0,k;
  always #5 clk=~clk;RefModule refm(clk,rst_n,winc,rinc,wdata,wfull,rempty,rdata);
  TopModule dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));
  always@(posedge clk or negedge rst_n)begin#1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end
  initial begin rst_n=0;winc=0;rinc=0;wdata=0;@(negedge clk);rst_n=1;
    winc=1;rinc=0;repeat(20)begin wdata=$urandom;@(negedge clk);end
    rinc=1;repeat(20)@(negedge clk);
    for(k=0;k<1500;k=k+1)begin winc=$urandom;rinc=$urandom;wdata=$urandom;if(k%251==0)rst_n=0;else rst_n=1;@(negedge clk);end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
