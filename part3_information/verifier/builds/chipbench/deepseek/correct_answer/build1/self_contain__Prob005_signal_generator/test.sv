`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [1:0] wave_choice;
  wire [4:0] wave_ref;
  wire [4:0] wave_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (wave_ref !== wave_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
  initial begin
    rst_n = 1'b0;
    wave_choice = 2'd0;
    wave_choice=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      if (i%13==0) wave_choice = $urandom_range(0,2);
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; wave_choice=0; #1 check;
    repeat(40) begin @(negedge clk); if (i%7==0) wave_choice=$urandom_range(0,2); #1 check; end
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
