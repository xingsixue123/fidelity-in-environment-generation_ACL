`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,wenc,input[$clog2(DEPTH)-1:0]waddr,
 input[WIDTH-1:0]wdata,input rclk,renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always @(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;
always @(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];endmodule
module tb;reg wclk=0,rclk=0,wrstn,rrstn,winc,rinc;reg[7:0]wdata;wire wfull,rempty;wire[7:0]rdata,rrdata;
wire rwfull,rrempty;integer errors=0,samples=0,i;reg seen=0;always #5 wclk=~wclk;always #7 rclk=~rclk;
TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull),.rempty(rempty),.rdata(rdata));
RefModule refm(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));
initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#23;wrstn=1;rrstn=1;
 fork
  begin repeat(350)begin @(negedge wclk);winc=($urandom%4!=0);wdata=$urandom;end end
  begin repeat(250)begin @(negedge rclk);rinc=($urandom%3!=0);end end
 join #100;$finish;end
always @(posedge wclk or posedge rclk)begin if(rinc&&!rempty)seen=1;#1;samples=samples+1;
 if({wfull,rempty}!=={rwfull,rrempty})errors=errors+1;if(seen&&rdata!==rrdata)errors=errors+1;end
initial begin #20000;$display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);endmodule
