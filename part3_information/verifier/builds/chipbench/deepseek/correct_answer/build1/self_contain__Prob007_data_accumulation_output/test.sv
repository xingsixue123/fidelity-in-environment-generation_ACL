`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [7:0] data_in;
  reg valid_a;
  reg ready_b;
  wire ready_a_ref;
  wire ready_a_dut;
  wire valid_b_ref;
  wire valid_b_dut;
  wire [9:0] data_out_ref;
  wire [9:0] data_out_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({ready_a_ref,valid_b_ref,data_out_ref} !== {ready_a_dut,valid_b_dut,data_out_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_ref), .valid_b(valid_b_ref), .data_out(data_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_dut), .valid_b(valid_b_dut), .data_out(data_out_dut));
  initial begin
    rst_n = 1'b0;
    data_in = 8'd0;
    valid_a = 1'b0;
    ready_b = 1'b0;
    data_in=0; valid_a=0; ready_b=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      data_in = $urandom;
      valid_a = (($urandom & 3) != 0);
      ready_b = (($urandom & 3) != 0);
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(40) begin @(negedge clk); data_in=$urandom; valid_a=$urandom; ready_b=$urandom; #1 check; end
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
