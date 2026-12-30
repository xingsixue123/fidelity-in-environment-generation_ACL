`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg  a;
  wire  ref_match, dut_match;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .a(a), .match(ref_match));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .a(a), .match(dut_match));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_match} !== {dut_match}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial a=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    for (integer j=8; j>=0; j=j-1) begin
      @(negedge clk); a=((9'd198 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    for (integer j=8; j>=0; j=j-1) begin
      @(negedge clk); a=((9'd254 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    for (integer j=8; j>=0; j=j-1) begin
      @(negedge clk); a=((9'd238 >> j) & 1'b1);
      @(posedge clk); #2; check;
    end
    repeat (800) begin
      @(negedge clk);
      a=$urandom;
      #1; check;
      @(posedge clk); #2; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
