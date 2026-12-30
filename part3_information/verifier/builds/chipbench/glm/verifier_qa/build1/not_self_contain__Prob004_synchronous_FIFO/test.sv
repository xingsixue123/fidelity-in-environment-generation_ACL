`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; reg winc,rinc; reg [7:0] wdata;
  logic wf_ref16,wf_dut16,re_ref16,re_dut16; logic [7:0] rd_ref16,rd_dut16;
  logic wf_ref4,wf_dut4,re_ref4,re_dut4; logic [7:0] rd_ref4,rd_dut4;
  logic wf_ref32,wf_dut32,re_ref32,re_dut32; logic [7:0] rd_ref32,rd_dut32;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref16(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_ref16),.rempty(re_ref16),.rdata(rd_ref16));
  TopModule dut16(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_dut16),.rempty(re_dut16),.rdata(rd_dut16));
  RefModule #(.WIDTH(8),.DEPTH(4)) u_ref4(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_ref4),.rempty(re_ref4),.rdata(rd_ref4));
  TopModule #(.WIDTH(8),.DEPTH(4)) dut4(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_dut4),.rempty(re_dut4),.rdata(rd_dut4));
  RefModule #(.WIDTH(8),.DEPTH(32)) u_ref32(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_ref32),.rempty(re_ref32),.rdata(rd_ref32));
  TopModule #(.WIDTH(8),.DEPTH(32)) dut32(.clk,.rst_n,.winc,.rinc,.wdata,.wfull(wf_dut32),.rempty(re_dut32),.rdata(rd_dut32));
  task compare;
    begin samples++;
      if(wf_dut16!==wf_ref16||re_dut16!==re_ref16||rd_dut16!==rd_ref16||
         wf_dut4!==wf_ref4||re_dut4!==re_ref4||rd_dut4!==rd_ref4||
         wf_dut32!==wf_ref32||re_dut32!==re_ref32||rd_dut32!==rd_ref32) errors++;
    end
  endtask
  always @(posedge clk) begin #1 compare; end
  initial begin
    rst_n=0;winc=0;rinc=0;wdata=0;#3;compare;@(negedge clk);rst_n=1;
    @(negedge clk); winc=1;wdata=1; @(negedge clk);wdata=2;@(negedge clk);wdata=3;@(negedge clk);wdata=4;
    @(negedge clk);wdata=5;@(negedge clk);wdata=6;@(negedge clk);wdata=7;@(negedge clk);wdata=8;
    @(negedge clk);wdata=9;@(negedge clk);winc=0;rinc=1;@(negedge clk);@(negedge clk);@(negedge clk);@(negedge clk);
    @(negedge clk);@(negedge clk);@(negedge clk);@(negedge clk);@(negedge clk);@(negedge clk);
    @(negedge clk);winc=1;rinc=1;wdata=100;@(negedge clk);wdata=101;@(negedge clk);wdata=102;
    for(i=0;i<1500;i++) begin @(negedge clk); winc=($urandom%3)!=0; rinc=($urandom%3)!=0; wdata=$urandom&255; end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
