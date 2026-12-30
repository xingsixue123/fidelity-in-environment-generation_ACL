`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg valid_a;
  reg data_a;
  wire ready_a_ref;
  wire ready_a_dut;
  wire valid_b_ref;
  wire valid_b_dut;
  wire [5:0] data_b_ref;
  wire [5:0] data_b_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({ready_a_ref,valid_b_ref,data_b_ref} !== {ready_a_dut,valid_b_dut,data_b_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_b(data_b_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_b(data_b_dut));
  initial begin
    rst_n = 1'b0;
    valid_a = 1'b0;
    data_a = 1'b0;
    valid_a=0; data_a=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<500;i=i+1) begin
      @(negedge clk);
      valid_a = (($urandom & 1) == 1);
      data_a = $urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(30) begin @(negedge clk); valid_a=$urandom; data_a=$urandom; #1 check; end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
