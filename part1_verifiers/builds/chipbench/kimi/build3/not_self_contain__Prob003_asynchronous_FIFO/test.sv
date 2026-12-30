`timescale 1ps/1ps
module tb;
  localparam WIDTH=8,DEPTH=16;logic wclk=0,rclk=0,wrstn,rrstn,winc,rinc;logic[WIDTH-1:0]wdata;
  wire wfull,rempty,rwfull,rrempty;wire[WIDTH-1:0]rdata,rrdata;integer errors=0,samples=0,k;
  always #5 wclk=~wclk;always #7 rclk=~rclk;
  RefModule refm(wclk,rclk,wrstn,rrstn,winc,rinc,wdata,wfull,rempty,rdata);
  TopModule dut(.wclk(wclk),.rclk(rclk),.wrstn(wrstn),.rrstn(rrstn),.winc(winc),.rinc(rinc),.wdata(wdata),.wfull(rwfull),.rempty(rrempty),.rdata(rrdata));
  always@(posedge wclk or posedge rclk or negedge wrstn or negedge rrstn)begin#1;samples=samples+1;if({wfull,rempty,rdata}!=={rwfull,rrempty,rrdata})errors=errors+1;end
  initial begin wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#23;wrstn=1;rrstn=1;
    for(k=0;k<1800;k=k+1)begin
      @(negedge wclk);winc=$urandom_range(0,3)!=0;wdata=$urandom;
      if(k%401==0)begin wrstn=0;#2;wrstn=1;end
    end
  end
  initial begin wait(rrstn===0);#31;
    for(k=0;k<1400;k=k+1)begin@(negedge rclk);rinc=$urandom_range(0,3)!=0;if(k%337==0)begin rrstn=0;#2;rrstn=1;end end
    #20;$finish;
  end
  initial begin#200000;$display("TIMEOUT");$finish;end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
