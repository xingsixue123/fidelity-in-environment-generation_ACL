`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg mode;
  wire [3:0] number_ref;
  wire [3:0] number_dut;
  wire zero_ref;
  wire zero_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({number_ref,zero_ref} !== {number_dut,zero_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));
  initial begin
    rst_n = 1'b0;
    mode = 1'b0;
    mode=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<400;i=i+1) begin
      @(negedge clk);
      if (i%131==0) rst_n=0; else begin rst_n=1; mode=$urandom; end
      #1 check;
    end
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
