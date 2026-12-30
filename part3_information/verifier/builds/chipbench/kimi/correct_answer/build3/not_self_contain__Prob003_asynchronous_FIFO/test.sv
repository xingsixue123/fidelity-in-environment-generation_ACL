`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,input wenc,input [$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,input rclk,input renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
  reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always@(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;always@(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;
  reg wclk=0,rclk=0;always #5 wclk=~wclk;always #7 rclk=~rclk;
  reg wrstn,rrstn,winc,rinc;reg[7:0]wdata;wire wfull,rempty,rwfull,rrempty;wire[7:0]rdata,rrdata;integer errors=0,samples=0,i;reg checking=0,random_reads=0;
  RefModule #(.WIDTH(8),.DEPTH(4))refdut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));TopModule #(.WIDTH(8),.DEPTH(4))dut(.*);
  always@(posedge wclk or posedge rclk)if(checking)begin #1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end
  always@(negedge rclk)if(random_reads)rinc=$urandom;
  initial begin
    wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#3;checking=1;#20;wrstn=1;#17;rrstn=1;
    @(negedge wclk);winc=1;for(i=0;i<8;i=i+1)begin wdata=8'h20+i;@(negedge wclk);end winc=0;
    random_reads=1;
    for(i=0;i<300;i=i+1)begin winc=$urandom;wdata=$urandom;@(negedge wclk);if(i==121)begin wrstn=0;#3;wrstn=1;end if(i==207)begin rrstn=0;#3;rrstn=1;end end
    winc=0;repeat(20)@(negedge wclk);random_reads=0;rinc=0;#20;$finish;
  end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
  initial begin #200000;$display("TIMEOUT");$finish;end
endmodule
