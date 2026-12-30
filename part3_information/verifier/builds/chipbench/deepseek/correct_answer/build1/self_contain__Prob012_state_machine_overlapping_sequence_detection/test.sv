`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst;
  reg data;
  wire flag_ref;
  wire flag_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (flag_ref !== flag_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));
  initial begin
    rst = 1'b0;
    data = 1'b0;
    data=0; #1 check;
    @(negedge clk); rst=1;
    @(negedge clk); #1 check;
    for (i=0;i<600;i=i+1) begin
      @(negedge clk);
      if (i>=200 && i<207) data = ((i==200)||(i==202)||(i==203)||(i==205)||(i==206))?1:0;
      else data=$urandom;
      #1 check;
    end
    @(negedge clk); rst=0; #1 check;
    @(negedge clk); #1 check;
    @(negedge clk); rst=1; #1 check;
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
