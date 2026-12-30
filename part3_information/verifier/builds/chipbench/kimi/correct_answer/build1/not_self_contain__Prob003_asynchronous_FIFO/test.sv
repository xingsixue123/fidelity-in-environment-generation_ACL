`timescale 1ns/1ps
module tb;
 integer errors=0,samples=0,i;
 reg wclk=0,rclk=0,wrstn=0,rrstn=0,winc=0,rinc=0;
 reg [7:0] wdata=0;
 wire wfull_ref,rempty_ref,wfull_dut,rempty_dut;
 wire [7:0] rdata_ref,rdata_dut;
 always #5 wclk=~wclk;
 always #7 rclk=~rclk;
 RefModule #(.WIDTH(8),.DEPTH(4)) ref_i(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(wfull_ref),.rempty(rempty_ref),.rdata(rdata_ref));
 TopModule #(.WIDTH(8),.DEPTH(4)) dut_i(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(wfull_dut),.rempty(rempty_dut),.rdata(rdata_dut));
 task check;begin #1;samples=samples+1;if({wfull_ref,rempty_ref,rdata_ref}!=={wfull_dut,rempty_dut,rdata_dut})errors=errors+1;end endtask
 always @(posedge wclk or posedge rclk or negedge wrstn or negedge rrstn) check;
 initial begin
  #2;check;#10;wrstn=1;rrstn=1;
  // Fill beyond capacity, then drain beyond empty.
  winc=1;rinc=0;repeat(8)begin @(negedge wclk);wdata=wdata+1;end
  winc=0;rinc=1;repeat(10)@(negedge rclk);
  rinc=0;
  repeat(700)begin
   @(negedge wclk);winc=$urandom;wdata=$urandom;
   @(negedge rclk);rinc=$urandom;
   if($urandom%100==0)wrstn=0;else wrstn=1;
   if($urandom%100==0)rrstn=0;else rrstn=1;
  end
  #50;$finish;
 end
 initial begin #30000;$display("TIMEOUT");$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule

module dual_port_RAM #(parameter DEPTH=16, WIDTH=8)(
 input wclk,input wenc,input [$clog2(DEPTH)-1:0] waddr,input [WIDTH-1:0] wdata,
 input rclk,input renc,input [$clog2(DEPTH)-1:0] raddr,output reg [WIDTH-1:0] rdata);
 reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
 always @(posedge wclk) if(wenc) RAM_MEM[waddr] <= wdata;
 always @(posedge rclk) if(renc) rdata <= RAM_MEM[raddr];
endmodule
