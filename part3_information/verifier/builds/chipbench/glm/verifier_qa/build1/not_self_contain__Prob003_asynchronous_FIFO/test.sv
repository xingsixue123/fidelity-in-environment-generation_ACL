`timescale 1ps/1ps
module tb;
  reg wclk=0,rclk=0,wrstn,rrstn,winc,rinc; reg [7:0] wdata;
  logic wf_ref,wf_dut,re_ref,re_dut; logic [7:0] rd_ref,rd_dut;
  integer errors=0,samples=0,i;
  always #3 wclk=~wclk; always #10 rclk=~rclk;
  RefModule u_ref(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(wf_ref),.rempty(re_ref),.rdata(rd_ref));
  TopModule dut(.wclk,.rclk,.wrstn,.rrstn,.winc,.rinc,.wdata,.wfull(wf_dut),.rempty(re_dut),.rdata(rd_dut));
  always @(posedge wclk) begin #1; samples++; if(wf_dut!==wf_ref) errors++; end
  always @(posedge rclk) begin #1; samples++; if(re_dut!==re_ref||rd_dut!==rd_ref) errors++; end
  initial begin
    wrstn=0;rrstn=0;winc=0;rinc=0;wdata=0;#3;samples++;if(wf_dut!==wf_ref||re_dut!==re_ref||rd_dut!==rd_ref)errors++;
    @(negedge wclk); wrstn=1; @(negedge rclk); rrstn=1;
    @(negedge wclk);winc=1;wdata=1;@(negedge wclk);wdata=2;@(negedge wclk);wdata=3;@(negedge wclk);wdata=4;@(negedge wclk);wdata=5;@(negedge wclk);wdata=6;@(negedge wclk);wdata=7;@(negedge wclk);wdata=8;@(negedge wclk);wdata=9;@(negedge wclk);wdata=10;
    @(negedge wclk);winc=0;@(negedge rclk);rinc=1;@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);@(negedge rclk);
    @(negedge wclk);winc=1;rinc=1;wdata=100;
    for(i=0;i<1500;i++) begin @(negedge wclk); winc=($urandom%3)!=0; wdata=$urandom&255; @(negedge rclk); rinc=($urandom%3)!=0; end
    #10 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
