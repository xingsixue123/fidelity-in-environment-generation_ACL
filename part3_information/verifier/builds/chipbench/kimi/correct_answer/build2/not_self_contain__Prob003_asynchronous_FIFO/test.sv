`timescale 1ns/1ps
module dual_port_RAM #(parameter DEPTH=16,WIDTH=8)(input wclk,input wenc,input[$clog2(DEPTH)-1:0]waddr,input[WIDTH-1:0]wdata,input rclk,input renc,input[$clog2(DEPTH)-1:0]raddr,output reg[WIDTH-1:0]rdata);
 reg[WIDTH-1:0]RAM_MEM[0:DEPTH-1];always@(posedge wclk)if(wenc)RAM_MEM[waddr]<=wdata;always@(posedge rclk)if(renc)rdata<=RAM_MEM[raddr];
endmodule
module tb;
 reg wclk=0;always #5 wclk=~wclk;reg rclk=0;always #7 rclk=~rclk;
 reg wrstn=0,rrstn=0,winc=0,rinc=0;reg[7:0]wdata=0;wire wfull,rempty,rwfull,rempty_r;wire[7:0]rdata,rrdata;integer errors=0,samples=0,i;
 RefModule #(.WIDTH(8),.DEPTH(4))refm(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rempty_r),.rdata(rrdata));TopModule #(.WIDTH(8),.DEPTH(4))dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(wfull),.rempty(rempty),.rdata(rdata));
 always @(negedge wclk,negedge rclk)begin samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rempty_r,rrdata})errors=errors+1;end
 initial begin
  #12;wrstn=1;rrstn=1;
  fork
   begin
    @(negedge wclk);winc=1;
    for(i=0;i<10;i=i+1)begin@(negedge wclk);wdata=8'h60+i;end
    @(negedge wclk);winc=0;
    repeat(20)begin@(negedge wclk);winc=$urandom_range(0,2)!=0;wdata=$urandom;end
   end
   begin
    repeat(8)@(negedge rclk);rinc=1;repeat(12)@(negedge rclk);rinc=0;
    repeat(20)begin@(negedge rclk);rinc=$urandom_range(0,2)!=0;end
   end
  join
  #3 wrstn=0;#3 rrstn=0;#17 wrstn=1;#5 rrstn=1;
  fork
   repeat(100)begin@(negedge wclk);winc=$urandom_range(0,2)!=0;wdata=$urandom;end
   repeat(100)begin@(negedge rclk);rinc=$urandom_range(0,2)!=0;end
  join
  #20 $finish;
 end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
 initial begin#100000;$display("TIMEOUT");$finish;end
endmodule
