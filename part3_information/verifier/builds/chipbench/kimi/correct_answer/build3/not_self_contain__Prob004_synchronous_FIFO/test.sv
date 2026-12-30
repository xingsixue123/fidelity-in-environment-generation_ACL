`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,input wenc,input [$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,input rclk,input renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
  reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always@(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;always@(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;
  reg clk=0;always #5 clk=~clk;reg rst_n,winc,rinc;reg[7:0]wdata;wire wfull,rempty,rwfull,rrempty;wire[7:0]rdata,rrdata;integer errors=0,samples=0,i;
  RefModule #(.WIDTH(8),.DEPTH(4))refdut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));TopModule #(.WIDTH(8),.DEPTH(4))dut(.*);
  task tick;begin @(posedge clk);#1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end endtask
  initial begin rst_n=0;winc=0;rinc=0;wdata=0;tick;tick;rst_n=1;
    winc=1;for(i=0;i<6;i=i+1)begin wdata=8'h40+i;tick;end
    rinc=1;for(i=0;i<4;i=i+1)begin wdata=8'h80+i;tick;end
    winc=0;for(i=0;i<7;i=i+1)tick;
    for(i=0;i<600;i=i+1)begin winc=$urandom;rinc=$urandom;wdata=$urandom;if(i%137==0)rst_n=0;else if(i%137==2)rst_n=1;tick;end $finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
