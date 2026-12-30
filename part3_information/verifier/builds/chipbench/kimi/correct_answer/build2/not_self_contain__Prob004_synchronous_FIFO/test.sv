`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,input wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,input rclk,input renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
 reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always@(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;always@(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;
 reg clk=0;always #5 clk=~clk;reg rst_n=0,winc=0,rinc=0;reg[7:0]wdata=0;wire wfull,rempty,rwfull,rempty_r;wire[7:0]rdata,rrdata;integer errors=0,samples=0,i;
 RefModule #(.WIDTH(8),.DEPTH(4))refm(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rempty_r),.rdata(rrdata));TopModule #(.WIDTH(8),.DEPTH(4))dut(.clk(clk),.rst_n(rst_n),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull),.rempty(rempty),.rdata(rdata));
 always @(negedge clk)begin samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rempty_r,rrdata})errors=errors+1;end
 initial begin
  repeat(2)@(posedge clk);@(posedge clk);rst_n<=1;winc<=1;
  for(i=0;i<8;i=i+1)begin@(posedge clk);wdata<=i+8'h40;end
  @(posedge clk);winc<=0;rinc<=1;repeat(8)@(posedge clk);
  @(posedge clk);winc<=1;rinc<=1;
  for(i=0;i<500;i=i+1)begin@(posedge clk);winc<=$urandom_range(0,3)!=0;rinc<=$urandom_range(0,3)!=0;wdata<=$urandom;if(i==271)rst_n<=0;if(i==273)rst_n<=1;end
  repeat(3)@(posedge clk);$finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
