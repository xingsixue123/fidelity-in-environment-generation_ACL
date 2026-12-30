`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg valid_in;
  reg [23:0] data_in;
  wire valid_out_ref;
  wire valid_out_dut;
  wire [127:0] data_out_ref;
  wire [127:0] data_out_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({valid_out_ref,data_out_ref} !== {valid_out_dut,data_out_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_ref), .data_out(data_out_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in), .valid_out(valid_out_dut), .data_out(data_out_dut));
  initial begin
    rst_n = 1'b0;
    valid_in = 1'b0;
    data_in = 24'd0;
    valid_in=0; data_in=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<400;i=i+1) begin
      @(negedge clk);
      valid_in = (($urandom & 3) != 0);
      data_in = $urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(40) begin @(negedge clk); valid_in=$urandom; data_in=$urandom; #1 check; end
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
