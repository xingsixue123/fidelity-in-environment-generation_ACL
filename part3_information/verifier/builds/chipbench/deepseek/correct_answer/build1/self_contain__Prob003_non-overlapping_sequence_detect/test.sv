`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg data;
  wire match_ref;
  wire match_dut;
  wire not_match_ref;
  wire not_match_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({match_ref,not_match_ref} !== {match_dut,not_match_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));
  initial begin
    rst_n = 1'b0;
    data = 1'b0;
    data=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      if ((i/6)%3==0) data = ((i%6)==0)?0:((i%6)==1)?1:((i%6)==2)?1:((i%6)==3)?1:((i%6)==4)?0:0;
      else data=$urandom;
      #1 check;
    end
    @(negedge clk); rst_n=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst_n=1; #1 check;
    repeat(30) begin @(negedge clk); data=$urandom; #1 check; end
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
