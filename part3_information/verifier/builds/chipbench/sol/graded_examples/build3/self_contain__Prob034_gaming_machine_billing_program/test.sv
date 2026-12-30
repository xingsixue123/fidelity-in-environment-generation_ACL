`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg [9:0] money;
  reg  set;
  reg  boost;
  wire [9:0] ref_remain, dut_remain;
  wire  ref_yellow, dut_yellow;
  wire  ref_red, dut_red;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(ref_remain), .yellow(ref_yellow), .red(ref_red));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(dut_remain), .yellow(dut_yellow), .red(dut_red));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_remain, ref_yellow, ref_red} !== {dut_remain, dut_yellow, dut_red}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial money=0;
  initial set=0;
  initial boost=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      money=$urandom;
      set=($urandom%4==0);
      boost=($urandom%4==0);
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
