`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg  data;
  reg  data_valid;
  wire  ref_match, dut_match;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(ref_match));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(dut_match));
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
  initial data=0;
  initial data_valid=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    data_valid=1;
    repeat (6) begin
      for (integer j=3;j>=0;j=j-1) begin
        @(negedge clk); data=((4'b0110 >> j)&1'b1);
        @(posedge clk); #2; check;
      end
      @(negedge clk); data_valid=0; data=$urandom;
      @(posedge clk); #2; check;
      @(negedge clk); data_valid=1;
    end
    repeat (800) begin
      @(negedge clk);
      data=$urandom;
      data_valid=($urandom%4==0);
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
