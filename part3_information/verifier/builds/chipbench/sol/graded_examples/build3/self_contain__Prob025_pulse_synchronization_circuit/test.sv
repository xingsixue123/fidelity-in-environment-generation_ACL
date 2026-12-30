`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk_fast;
  reg  clk_slow;
  reg  rst_n;
  reg  data_in;
  wire  ref_data_out, dut_data_out;
  RefModule ref_inst (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(ref_data_out));
  TopModule dut_inst (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(dut_data_out));
  initial begin clk_fast=0; forever #3 clk_fast=~clk_fast; end
  initial begin clk_slow=0; forever #11 clk_slow=~clk_slow; end
  task check;
    begin
      samples=samples+1;
      if ({ref_data_out} !== {dut_data_out}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial data_in=0;
  initial begin
    #2;
    repeat (3) @(negedge clk_fast);
    #1; check;
    rst_n=1;
    #1; check;
    repeat (800) begin
      @(negedge clk_fast);
      data_in=($urandom%4==0);
      #1; check;
      @(posedge clk_fast); #2; check;
    end
    @(negedge clk_fast); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk_fast); #2; check; end
    @(negedge clk_fast); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk_fast); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
